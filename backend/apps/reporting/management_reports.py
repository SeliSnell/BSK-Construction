from decimal import Decimal
from uuid import UUID

from django.db.models import Avg, Count, Q, Sum
from django.utils.dateparse import parse_date
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.finance.models import ContractorPayment, Expense, PaymentRequest, ProjectBudget
from apps.issues.models import Issue, Risk
from apps.procurement.models import PurchaseOrder, PurchaseRequest
from apps.projects.models import DevelopmentPhase, Project, ProjectContractor, Task
from apps.workforce.models import Worker
from config.api.responses import api_response
from .demo_labels import demo_data_label
from .exports import export_response
from .views import _has_permission, _project_ids_for_permissions


REPORT_PERMISSIONS = {
    "project-status": ("projects-view", "projects-manage"),
    "procurement": ("procurement-view", "procurement-manage", "purchase-requests-submit", "purchase-requests-approve"),
    "finance": ("finance-view", "finance-manage", "payments-submit", "payments-approve", "budgets-approve"),
    "risk": ("issues-view", "issues-manage"),
    "delay": ("planning-view", "planning-manage"),
}


def _money(value):
    return str(value or Decimal("0.00"))


def _parse_filters(request):
    filters = {
        "project": request.query_params.get("project"),
        "phase": request.query_params.get("phase"),
        "department": request.query_params.get("department"),
        "contractor": request.query_params.get("contractor"),
        "status": request.query_params.get("status"),
        "date_from": request.query_params.get("date_from"),
        "date_to": request.query_params.get("date_to"),
    }
    for name in ("date_from", "date_to"):
        value = filters[name]
        parsed = None
        if value:
            try:
                parsed = parse_date(value)
            except (TypeError, ValueError):
                parsed = None
            if parsed is None:
                raise ValidationError({name: "Enter a valid date in YYYY-MM-DD format."})
        filters[name] = parsed
    for name in ("project", "phase", "department", "contractor"):
        value = filters[name]
        if value:
            try:
                filters[name] = str(UUID(value))
            except (TypeError, ValueError, AttributeError) as exc:
                raise ValidationError({name: "Enter a valid record ID."}) from exc
    if filters["date_from"] and filters["date_to"] and filters["date_from"] > filters["date_to"]:
        raise ValidationError({"date_to": "Must be on or after date_from."})
    return filters


def _filter_projects(queryset, filters):
    if filters["project"]:
        queryset = queryset.filter(pk=filters["project"])
    if filters["phase"]:
        queryset = queryset.filter(development_phase_id=filters["phase"])
    if filters["contractor"]:
        queryset = queryset.filter(contractor_assignments__contractor_id=filters["contractor"])
    if filters["department"]:
        queryset = queryset.filter(
            workforce_deployments__worker__department_id=filters["department"],
        )
    return queryset.distinct()


def _filter_dates(queryset, field, filters):
    if filters["date_from"]:
        queryset = queryset.filter(**{f"{field}__gte": filters["date_from"]})
    if filters["date_to"]:
        queryset = queryset.filter(**{f"{field}__lte": filters["date_to"]})
    return queryset


def _allowed_statuses(report_type):
    if report_type == "project-status":
        return {value for value, _ in Project.Status.choices}
    if report_type == "procurement":
        return ({value for value, _ in PurchaseOrder.Status.choices}
                | {value for value, _ in PurchaseRequest.Status.choices})
    if report_type == "finance":
        return ({value for value, _ in Expense.Status.choices}
                | {value for value, _ in PaymentRequest.Status.choices})
    if report_type == "risk":
        return ({value for value, _ in Risk.Status.choices}
                | {value for value, _ in Issue.Status.choices})
    return ({value for value, _ in Project.Status.choices}
            | {value for value, _ in Task.Status.choices})


class ReportFilterOptionsView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request: Request):
        report_type = request.query_params.get("report_type", "")
        if report_type not in REPORT_PERMISSIONS:
            raise ValidationError({"report_type": "Choose a supported report type."})
        organization_id = request.query_params.get("organization")
        if not _has_permission(request.user, "reports-view", organization_id=organization_id):
            raise PermissionDenied("You do not have access to reports in this organization.")
        project_ids = _project_ids_for_permissions(
            request.user, REPORT_PERMISSIONS[report_type], organization_id=organization_id,
        )
        project_ids = _project_ids_for_permissions(
            request.user, ("reports-view",), within=project_ids, organization_id=organization_id,
        )
        projects = Project.objects.filter(pk__in=project_ids, is_active=True).select_related("development_phase")
        phase_ids = projects.values_list("development_phase_id", flat=True).distinct()
        planning_ids = _project_ids_for_permissions(
            request.user, ("planning-view", "planning-manage"), within=project_ids,
            organization_id=organization_id,
        )
        workforce_ids = _project_ids_for_permissions(
            request.user, ("workforce-view", "workforce-manage"), within=project_ids,
            organization_id=organization_id,
        )
        contractor_ids = _project_ids_for_permissions(
            request.user, ("contractors-view", "contractors-manage", "contracts-view"),
            within=project_ids, organization_id=organization_id,
        )
        departments = Worker.objects.filter(
            deployments__project_id__in=workforce_ids,
            department__isnull=False,
        ).values("department_id", "department__name").distinct().order_by("department__name")
        contractors = ProjectContractor.objects.filter(
            project_id__in=contractor_ids,
        ).values("contractor_id", "contractor__name").distinct().order_by("contractor__name")
        return api_response({
            "projects": [{"id": str(project.pk), "code": project.code, "name": project.name}
                         for project in projects.order_by("name")],
            "phases": [{"id": str(phase.pk), "name": phase.name, "code": phase.code}
                       for phase in DevelopmentPhase.objects.filter(pk__in=phase_ids).order_by("name")],
            "departments": [{"id": str(row["department_id"]), "name": row["department__name"]}
                            for row in departments],
            "contractors": [{"id": str(row["contractor_id"]), "name": row["contractor__name"]}
                            for row in contractors],
            "statuses": sorted(_allowed_statuses(report_type)),
            "can_view_planning": bool(planning_ids),
        }, message="Report filter options.")


class ManagementReportView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request: Request, report_type: str):
        from apps.investor_relations.access import is_investor_account
        if is_investor_account(request.user):
            raise PermissionDenied(
                "Investor accounts cannot access internal management reports."
            )
        if report_type not in REPORT_PERMISSIONS:
            return api_response({"report_type": report_type}, message="Unknown report.", status_code=404)

        user = request.user
        organization_id = request.query_params.get("organization")
        if not _has_permission(user, "reports-view", organization_id=organization_id):
            raise PermissionDenied("You do not have access to reports in this organization.")
        filters = _parse_filters(request)
        if filters["status"] and filters["status"] not in _allowed_statuses(report_type):
            raise ValidationError({"status": "This status is not valid for the selected report."})
        permitted_ids = _project_ids_for_permissions(
            user, REPORT_PERMISSIONS[report_type], organization_id=organization_id,
        )
        permitted_ids = _project_ids_for_permissions(
            user, ("reports-view",), within=permitted_ids, organization_id=organization_id,
        )
        project_queryset = _filter_projects(
            Project.objects.filter(pk__in=permitted_ids, is_active=True), filters,
        )
        permitted_ids = set(project_queryset.values_list("pk", flat=True))
        today = timezone.localdate()
        rows = []

        if report_type == "project-status":
            planning_ids = _project_ids_for_permissions(
                user, ("planning-view", "planning-manage"), within=permitted_ids, organization_id=organization_id,
            )
            annotated = _filter_dates(
                project_queryset, "planned_completion_date", filters,
            ).filter(status=filters["status"]) if filters["status"] else _filter_dates(
                project_queryset, "planned_completion_date", filters,
            )
            annotated = annotated.annotate(
                task_count=Count("tasks", filter=Q(tasks__is_active=True)),
                task_progress=Avg("tasks__progress_percent", filter=Q(tasks__is_active=True)),
            )
            from apps.projects.progress import schedule_condition_for_project
            for project in annotated.order_by("name"):
                can_view_plan = project.pk in planning_ids
                rows.append({
                    "project_id": str(project.pk), "project_code": project.code, "project_name": project.name,
                    "status": project.status, "priority": project.priority,
                    "planned_completion_date": project.planned_completion_date.isoformat() if project.planned_completion_date else None,
                    # Physical progress metric — claimed/unweighted; label included so
                    # readers know what this number represents.
                    "claimed_progress_percent": round(float(project.task_progress), 1) if can_view_plan and project.task_progress is not None else None,
                    "progress_percent": round(float(project.task_progress), 1) if can_view_plan and project.task_progress is not None else None,  # compat alias
                    "progress_metric_label": "Claimed task progress (unweighted average)" if can_view_plan else None,
                    # Schedule metric — computed from dates, separate from physical progress.
                    "schedule_condition": schedule_condition_for_project(project, today) if can_view_plan else None,
                    "task_count": project.task_count if can_view_plan else None,
                })
        elif report_type == "procurement":
            orders = PurchaseOrder.objects.filter(
                purchase_request__material_request__project_id__in=permitted_ids,
            ).select_related("purchase_request__material_request__project", "supplier").prefetch_related("items")
            orders = _filter_dates(orders, "order_date", filters)
            if filters["status"]:
                orders = orders.filter(status=filters["status"])
            for order in orders.order_by("order_date", "order_number"):
                amount = sum((line.quantity * line.unit_price for line in order.items.all()), Decimal("0.00")).quantize(Decimal("0.01"))
                rows.append({
                    "order_number": order.order_number,
                    "project_code": order.purchase_request.project.code,
                    "project_name": order.purchase_request.project.name,
                    "supplier": order.supplier.name,
                    "status": order.status,
                    "order_date": order.order_date.isoformat(),
                    "expected_delivery_date": order.expected_delivery_date.isoformat() if order.expected_delivery_date else None,
                    "amount": _money(amount), "currency": "GHS",
                })
            requests = PurchaseRequest.objects.filter(material_request__project_id__in=permitted_ids).select_related("material_request__project")
            requests = _filter_dates(requests, "created_at__date", filters)
            if filters["status"]:
                requests = requests.filter(status=filters["status"])
            request_counts = {row["status"]: row["count"] for row in requests.values("status").annotate(count=Count("pk"))}
            rows = {"purchase_orders": rows, "purchase_request_status_counts": request_counts}
        elif report_type == "finance":
            for project in project_queryset.order_by("name"):
                budget = ProjectBudget.objects.filter(project=project).first()
                expense_query = Expense.objects.filter(project=project, status=Expense.Status.APPROVED)
                if filters["status"] and filters["status"] != Expense.Status.APPROVED:
                    expense_query = expense_query.none()
                expense_query = _filter_dates(expense_query, "incurred_on", filters)
                expenses = expense_query.aggregate(total=Sum("amount"))["total"]
                payment_query = ContractorPayment.objects.filter(payment_request__project=project)
                payment_query = _filter_dates(payment_query, "paid_on", filters)
                if filters["contractor"]:
                    payment_query = payment_query.filter(contract__assignment__contractor_id=filters["contractor"])
                if filters["status"]:
                    payment_query = payment_query.filter(payment_request__status=filters["status"])
                payments = payment_query.aggregate(total=Sum("amount"))["total"]
                request_query = PaymentRequest.objects.filter(project=project)
                request_query = _filter_dates(request_query, "requested_on", filters)
                if filters["status"]:
                    request_query = request_query.filter(status=filters["status"])
                else:
                    request_query = request_query.filter(status__in=(PaymentRequest.Status.SUBMITTED, PaymentRequest.Status.APPROVED))
                if filters["contractor"]:
                    request_query = request_query.filter(contract__assignment__contractor_id=filters["contractor"])
                pending = request_query.aggregate(total=Sum("amount"))["total"]
                expenditure = (expenses or Decimal("0.00")) + (payments or Decimal("0.00"))
                budget_amount = budget.current_amount if budget and budget.status in (ProjectBudget.Status.APPROVED, ProjectBudget.Status.CLOSED) else Decimal("0.00")
                rows.append({
                    "project_code": project.code, "project_name": project.name,
                    "budget_status": budget.status if budget else "not_set",
                    "approved_budget": _money(budget_amount), "approved_expenses": _money(expenses),
                    "recorded_contractor_payments": _money(payments), "total_expenditure": _money(expenditure),
                    "pending_payment_requests": _money(pending),
                    "remaining_budget": (
                        _money(budget_amount - expenditure - (pending or Decimal("0.00")))
                        if not filters["date_from"] and not filters["date_to"] else None
                    ),
                    "remaining_budget_is_period_limited": bool(filters["date_from"] or filters["date_to"]),
                    "currency": budget.currency if budget else "GHS",
                })
        elif report_type == "risk":
            risks = Risk.objects.filter(project_id__in=permitted_ids).select_related("project", "assigned_to")
            risks = _filter_dates(risks, "created_at__date", filters)
            if filters["status"]:
                risks = risks.filter(status=filters["status"])
            for risk in risks.order_by("project__name", "-likelihood", "-impact"):
                rows.append({
                    "record_type": "risk", "project_code": risk.project.code, "project_name": risk.project.name,
                    "title": risk.title, "category": risk.category, "status": risk.status,
                    "likelihood": risk.likelihood, "impact": risk.impact, "risk_score": risk.risk_score,
                    "risk_level": risk.risk_level, "due_date": risk.due_date.isoformat() if risk.due_date else None,
                    "assigned_to": risk.assigned_to.get_full_name() or risk.assigned_to.username if risk.assigned_to else None,
                })
            issues = Issue.objects.filter(project_id__in=permitted_ids).select_related("project", "assigned_to")
            issues = _filter_dates(issues, "created_at__date", filters)
            if filters["status"]:
                issues = issues.filter(status=filters["status"])
            for issue in issues.order_by("project__name", "due_date"):
                rows.append({
                    "record_type": "issue", "project_code": issue.project.code, "project_name": issue.project.name,
                    "title": issue.title, "category": issue.category, "status": issue.status,
                    "severity": issue.severity, "priority": issue.priority,
                    "due_date": issue.due_date.isoformat() if issue.due_date else None,
                    "assigned_to": issue.assigned_to.get_full_name() or issue.assigned_to.username if issue.assigned_to else None,
                })
        elif report_type == "delay":
            delayed_projects = _filter_dates(
                project_queryset.filter(planned_completion_date__lt=today), "planned_completion_date", filters,
            ).exclude(status__in=(Project.Status.COMPLETED, Project.Status.CANCELLED))
            if filters["status"]:
                delayed_projects = delayed_projects.filter(status=filters["status"])
            for project in delayed_projects.order_by("planned_completion_date", "name"):
                rows.append({
                    "record_type": "project", "project_code": project.code, "project_name": project.name,
                    "status": project.status, "planned_completion_date": project.planned_completion_date.isoformat(),
                    "days_overdue": (today - project.planned_completion_date).days,
                })
            overdue_tasks = Task.objects.filter(
                project_id__in=permitted_ids, is_active=True,
                status__in=(Task.Status.NOT_STARTED, Task.Status.IN_PROGRESS, Task.Status.BLOCKED),
                planned_completion_date__lt=today,
            ).select_related("project", "work_package")
            overdue_tasks = _filter_dates(overdue_tasks, "planned_completion_date", filters)
            if filters["status"]:
                overdue_tasks = overdue_tasks.filter(status=filters["status"])
            for task in overdue_tasks.order_by("planned_completion_date", "project__name"):
                rows.append({
                    "record_type": "task", "project_code": task.project.code, "project_name": task.project.name,
                    "work_package": task.work_package.name, "task_code": task.code, "task_name": task.name,
                    "status": task.status,
                    # Claimed/unweighted manual entry — labeled to avoid confusion with
                    # independently verified physical progress.
                    "claimed_progress_percent": task.progress_percent,
                    "progress_percent": task.progress_percent,  # compat alias
                    "progress_metric_label": "Claimed task progress (manually entered)",
                    "planned_completion_date": task.planned_completion_date.isoformat(),
                    "days_overdue": (today - task.planned_completion_date).days,
                })

        payload = {
            "report_type": report_type, "as_of": today.isoformat(),
            **demo_data_label(permitted_ids),
            "filters": {
                "organization": organization_id,
                "project": filters["project"], "phase": filters["phase"],
                "department": filters["department"], "contractor": filters["contractor"],
                "status": filters["status"],
                "date_from": filters["date_from"].isoformat() if filters["date_from"] else None,
                "date_to": filters["date_to"].isoformat() if filters["date_to"] else None,
            },
            "rows": rows,
        }
        file_format = request.query_params.get("format")
        if file_format:
            if file_format not in {"pdf", "xlsx"}:
                raise ValidationError({"format": "Choose either pdf or xlsx."})
            return export_response(payload, file_format)
        return api_response(payload, message=f"{report_type.replace('-', ' ').title()} report.")
