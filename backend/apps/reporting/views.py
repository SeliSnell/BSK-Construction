from decimal import Decimal

from datetime import date, timedelta

from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone as tz
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import RoleAssignment
from apps.accounts.permissions import filter_projects_for_permission
from apps.finance.models import (
    ApprovalRequest,
    ContractorPayment,
    Expense,
    PaymentRequest,
    ProjectBudget,
)
from apps.issues.models import Issue, Risk
from apps.procurement.models import PurchaseOrder, PurchaseRequest
from apps.projects.models import Project, Milestone, Task
from apps.site_operations.models import SiteReport
from config.api.responses import api_response
from .demo_labels import demo_data_label
from .exports import export_response


def _projects_for_user(user, permission_code):
    return filter_projects_for_permission(Project.objects.all(), user, permission_code)


def _project_ids_for_permissions(user, permission_codes, *, within=None, organization_id=None):
    if user.is_superuser:
        queryset = Project.objects.all()
        if within is not None:
            queryset = queryset.filter(pk__in=within)
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        return set(queryset.values_list("pk", flat=True))
    project_ids = set()
    for code in permission_codes:
        queryset = _projects_for_user(user, code)
        if within is not None:
            queryset = queryset.filter(pk__in=within)
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        project_ids.update(queryset.values_list("pk", flat=True))
    return project_ids


def _has_permission(user, *codes, organization_id=None):
    if user.is_superuser:
        return True
    assignments = RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code__in=codes,
    )
    if organization_id:
        assignments = assignments.filter(organization_id=organization_id)
    return assignments.exists()


class ExecutiveSummaryView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request: Request) -> None:
        user = request.user
        from apps.investor_relations.access import is_investor_account
        if is_investor_account(user):
            raise PermissionDenied(
                "Investor accounts cannot access internal management reports."
            )
        organization_id = request.query_params.get("organization")

        # --- Projects scope ---
        project_ids = _project_ids_for_permissions(
            user,
            ("projects-view", "projects-manage"),
            organization_id=organization_id,
        )
        project_ids = list(Project.objects.filter(pk__in=project_ids, is_active=True).values_list("pk", flat=True))

        # --- Project counts ---
        status_counts = dict(
            Project.objects.filter(pk__in=project_ids)
            .values("status")
            .annotate(n=Count("pk"))
            .values_list("status", "n")
        )
        total_projects = sum(status_counts.values())
        active_projects = status_counts.get("in_progress", 0) + status_counts.get("at_risk", 0)
        at_risk_projects = status_counts.get("at_risk", 0)
        completed_projects = status_counts.get("completed", 0)
        planning_projects = status_counts.get("planning", 0)
        on_hold_projects = status_counts.get("on_hold", 0)
        delayed_projects = Project.objects.filter(
            pk__in=project_ids,
            planned_completion_date__lt=tz.now().date(),
        ).exclude(status__in=(Project.Status.COMPLETED, Project.Status.CANCELLED)).count()

        # --- Task progress ---
        planning_project_ids = _project_ids_for_permissions(
            user, ("planning-view", "planning-manage"), within=project_ids, organization_id=organization_id,
        )
        can_planning = bool(planning_project_ids)
        task_agg = {"total": 0, "completed": 0, "overdue": 0, "overall_progress": None}
        if can_planning:
            task_agg = Task.objects.filter(
                project_id__in=planning_project_ids,
                is_active=True,
            ).aggregate(
                total=Count("pk"),
                completed=Count("pk", filter=Q(status="completed")),
                overdue=Count("pk", filter=Q(status__in=("not_started", "in_progress"), planned_completion_date__lt=tz.now().date())),
                overall_progress=Avg("progress_percent"),
            )
        total_tasks = task_agg["total"]
        completed_tasks = task_agg["completed"]
        overdue_tasks = task_agg["overdue"]
        # --- Upcoming milestones (next 30 days) ---
        today = tz.now().date()
        in_30 = today + timedelta(days=30)
        upcoming_milestones = None
        if can_planning:
            upcoming_milestones = Milestone.objects.filter(
                project_id__in=planning_project_ids,
                target_date__gte=today,
                target_date__lte=in_30,
                achieved_date__isnull=True,
            ).exclude(status__in=("achieved", "cancelled")).count()

        # --- Site reports ---
        site_review_ids = _project_ids_for_permissions(
            user, ("site-reports-review",), within=project_ids, organization_id=organization_id,
        )
        pending_reports = SiteReport.objects.filter(
            project_id__in=site_review_ids,
            status="submitted",
        ).count() if site_review_ids else None

        approval_projects = None
        if _has_permission(user, "approvals-review"):
            approval_ids = _project_ids_for_permissions(
                user, ("approvals-review",), within=project_ids, organization_id=organization_id,
            )
            approval_projects = ApprovalRequest.objects.filter(
                project_id__in=approval_ids,
                status__in=(ApprovalRequest.Status.PENDING, ApprovalRequest.Status.UNDER_REVIEW),
            ).values("project_id").distinct().count()

        # --- Finance ---
        finance_data = None
        can_finance = _has_permission(user, "finance-view", "finance-manage", "budgets-approve", "payments-approve")
        if can_finance:
            if user.is_superuser:
                finance_projects = Project.objects.filter(pk__in=project_ids)
            else:
                finance_ids = _project_ids_for_permissions(
                    user,
                    ("finance-view", "finance-manage", "budgets-approve", "payments-approve"),
                    within=project_ids,
                    organization_id=organization_id,
                )
                finance_projects = Project.objects.filter(pk__in=finance_ids)
            if organization_id and user.is_superuser:
                finance_projects = finance_projects.filter(organization_id=organization_id)
            finance_project_ids = list(finance_projects.values_list("pk", flat=True))

            zero = Decimal("0.00")
            approved_budget = ProjectBudget.objects.filter(
                project_id__in=finance_project_ids,
                status__in=(ProjectBudget.Status.APPROVED, ProjectBudget.Status.CLOSED),
            ).aggregate(total=Sum("current_amount"))["total"] or zero

            approved_expenses = Expense.objects.filter(
                project_id__in=finance_project_ids,
                status=Expense.Status.APPROVED,
            ).aggregate(total=Sum("amount"))["total"] or zero

            contractor_payments = ContractorPayment.objects.filter(
                payment_request__project_id__in=finance_project_ids,
            ).aggregate(total=Sum("amount"))["total"] or zero

            total_expenditure = approved_expenses + contractor_payments

            month_cursor = today.replace(day=1)
            first_month_index = month_cursor.year * 12 + month_cursor.month - 1 - 5
            first_month = date(first_month_index // 12, first_month_index % 12 + 1, 1)
            trend_totals = {}
            expense_months = Expense.objects.filter(
                project_id__in=finance_project_ids,
                status=Expense.Status.APPROVED,
                incurred_on__gte=first_month,
            ).annotate(month=TruncMonth("incurred_on")).values("month").annotate(total=Sum("amount"))
            for item in expense_months:
                trend_totals[item["month"].strftime("%Y-%m")] = item["total"] or zero
            payment_months = ContractorPayment.objects.filter(
                payment_request__project_id__in=finance_project_ids,
                paid_on__gte=first_month,
            ).annotate(month=TruncMonth("paid_on")).values("month").annotate(total=Sum("amount"))
            for item in payment_months:
                key = item["month"].strftime("%Y-%m")
                trend_totals[key] = trend_totals.get(key, zero) + (item["total"] or zero)
            expenditure_trend = []
            for offset in range(6):
                month_index = first_month_index + offset
                key = f"{month_index // 12:04d}-{month_index % 12 + 1:02d}"
                expenditure_trend.append({"month": key, "amount": str(trend_totals.get(key, zero))})

            pending_payments = PaymentRequest.objects.filter(
                project_id__in=finance_project_ids,
                status__in=(PaymentRequest.Status.SUBMITTED, PaymentRequest.Status.APPROVED),
            ).aggregate(total=Sum("amount"))["total"] or zero

            remaining_budget = approved_budget - total_expenditure - pending_payments
            utilization_pct = (
                round(float(total_expenditure / approved_budget * 100), 1)
                if approved_budget > zero else None
            )

            pending_approvals = ApprovalRequest.objects.filter(
                project_id__in=finance_project_ids,
                status__in=(ApprovalRequest.Status.PENDING, ApprovalRequest.Status.UNDER_REVIEW),
            ).count()

            finance_data = {
                "approved_budget": str(approved_budget),
                "total_expenditure": str(total_expenditure),
                "pending_payment_requests": str(pending_payments),
                "remaining_budget": str(remaining_budget),
                "utilization_percent": utilization_pct,
                "pending_approvals": pending_approvals,
                "expenditure_trend": expenditure_trend,
            }

        # --- Issues and risks ---
        issues_data = None
        can_issues = _has_permission(user, "issues-view", "issues-manage")
        if can_issues:
            if user.is_superuser:
                issue_projects = Project.objects.filter(pk__in=project_ids)
            else:
                issue_ids = _project_ids_for_permissions(
                    user, ("issues-view", "issues-manage"), within=project_ids, organization_id=organization_id,
                )
                issue_projects = Project.objects.filter(pk__in=issue_ids)
            if organization_id and user.is_superuser:
                issue_projects = issue_projects.filter(organization_id=organization_id)
            issue_project_ids = list(issue_projects.values_list("pk", flat=True))

            open_issues = Issue.objects.filter(
                project_id__in=issue_project_ids,
                status__in=(Issue.Status.OPEN, Issue.Status.IN_PROGRESS),
            ).count()
            critical_issues = Issue.objects.filter(
                project_id__in=issue_project_ids,
                status__in=(Issue.Status.OPEN, Issue.Status.IN_PROGRESS),
                severity="critical",
            ).count()
            escalated_issues = Issue.objects.filter(
                project_id__in=issue_project_ids,
                status__in=(Issue.Status.OPEN, Issue.Status.IN_PROGRESS),
                escalated_at__isnull=False,
            ).count()
            open_risks = Risk.objects.filter(
                project_id__in=issue_project_ids,
                status__in=(Risk.Status.IDENTIFIED, Risk.Status.MONITORING),
            ).count()
            high_risks = Risk.objects.filter(
                project_id__in=issue_project_ids,
                status__in=(Risk.Status.IDENTIFIED, Risk.Status.MONITORING),
                likelihood__gte=3,
                impact__gte=3,
            ).count()

            issues_data = {
                "open_issues": open_issues,
                "critical_issues": critical_issues,
                "escalated_issues": escalated_issues,
                "open_risks": open_risks,
                "high_risks": high_risks,
            }

        # --- Procurement ---
        procurement_data = None
        can_procurement = _has_permission(
            user, "procurement-view", "procurement-manage",
            "purchase-requests-submit", "purchase-requests-approve",
        )
        if can_procurement:
            procurement_scope = Project.objects.filter(pk__in=project_ids)
            if user.is_superuser:
                procurement_projects = procurement_scope
            else:
                procurement_ids = _project_ids_for_permissions(
                    user,
                    ("procurement-view", "procurement-manage", "purchase-requests-submit", "purchase-requests-approve"),
                    within=project_ids,
                    organization_id=organization_id,
                )
            if user.is_superuser:
                procurement_ids = set(procurement_projects.values_list("pk", flat=True))
            procurement_ids = list(procurement_ids)
            pending_purchase_requests = PurchaseRequest.objects.filter(
                material_request__project_id__in=procurement_ids,
                status__in=("submitted",),
            ).count()
            active_purchase_orders = PurchaseOrder.objects.filter(
                purchase_request__material_request__project_id__in=procurement_ids,
                status="issued",
            ).count()
            procurement_data = {
                "pending_purchase_requests": pending_purchase_requests,
                "active_purchase_orders": active_purchase_orders,
            }

        data_label = demo_data_label(project_ids)
        data = {
                **data_label,
                "projects": {
                    "total": total_projects,
                    "active": active_projects,
                    "delayed": delayed_projects,
                    "at_risk": at_risk_projects,
                    "completed": completed_projects,
                    "planning": planning_projects,
                    "on_hold": on_hold_projects,
                    "status_counts": status_counts,
                },
                "tasks": {
                    "total": total_tasks,
                    "completed": completed_tasks,
                    "overdue": overdue_tasks,
                    # Labelled explicitly so callers know what this number represents.
                    # Formula: unweighted arithmetic mean of Task.progress_percent
                    # across all active tasks in scope. This is a manually-entered
                    # claimed value, not independently verified construction progress.
                    "overall_progress_percent": round(float(task_agg["overall_progress"]), 1) if task_agg["overall_progress"] is not None else None,
                    "progress_metric_label": "Claimed task progress (unweighted average)",
                    "progress_metric_note": (
                        "Unweighted mean of manually entered task percentages. "
                        "Does not represent independently verified physical construction progress."
                    ),
                } if can_planning else None,
                "projects_awaiting_approval": approval_projects,
                "upcoming_milestones": upcoming_milestones,
                "pending_site_reports": pending_reports,
                "finance": finance_data,
                "issues": issues_data,
                "procurement": procurement_data,
            }
        file_format = request.query_params.get("format")
        if file_format:
            if file_format not in {"pdf", "xlsx"}:
                from rest_framework.exceptions import ValidationError

                raise ValidationError({"format": "Choose either pdf or xlsx."})
            return export_response({
                "report_type": "executive-summary",
                "as_of": today.isoformat(),
                **data_label,
                "filters": {"organization": organization_id},
                "rows": data,
            }, file_format)
        return api_response(data, message="Executive summary.")
