from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.accounts.models import AccessPermission
from apps.accounts.permissions import filter_projects_for_permission, user_has_permission
from apps.audit.models import AuditAction, AuditLog
from apps.audit.services import record_model_change, record_audit_event
from apps.projects.models import Project
from config.api.pagination import StandardResultsSetPagination
from config.api.responses import api_response
from .models import (ApprovalDefinition, BudgetCategory, BudgetLine, BudgetRevision,
                     ApprovalDecision, ApprovalRequest, ContractorPayment, Expense,
                     PaymentRequest, ProjectBudget)
from .serializers import (ApprovalDefinitionSerializer, BudgetCategorySerializer,
                          ApprovalDecisionInputSerializer, ApprovalDecisionSerializer,
                          ApprovalRequestSerializer, BudgetLineSerializer, BudgetRevisionSerializer,
                          BudgetRevisionCreateSerializer, ContractorPaymentSerializer,
                          ExpenseSerializer, FinancialAuditEventSerializer,
                          PaymentRequestSerializer, ProjectBudgetSerializer,
                          ProjectFinancialSummarySerializer)
from .approval_workflow import (
    active_request_for,
    cancel_approval_request,
    create_approval_request,
    decide_approval_request,
    decide_source_record,
    user_can_decide,
    visible_approval_requests,
)


class FinancePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action_name = getattr(view, "action", "list")
        basename = getattr(view, "basename", "")
        if basename in {"project-budget", "budget-revision", "expense", "payment-request"} and action_name in {"approve", "reject", "return_for_revision"}:
            obj = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
            approval_request = active_request_for(obj) if obj is not None else None
            return bool(approval_request and user_can_decide(request.user, approval_request))
        if basename == "approval-definition":
            codes = ("approvals-configure",)
        elif basename == "payment-request":
            codes = (("payments-submit", "finance-manage") if action_name in {"create", "update", "partial_update", "submit"}
                     else ("payments-approve",) if action_name in {"approve", "reject", "return"}
                     else ("finance-view", "finance-manage", "payments-submit", "payments-approve"))
        elif basename == "contractor-payment":
            codes = (("payments-approve", "finance-manage") if action_name == "create"
                     else ("finance-view", "finance-manage", "payments-approve"))
        else:
            codes = None
        if codes:
            org = request.data.get("organization") or request.query_params.get("organization")
            project = request.data.get("project") or request.query_params.get("project")
            if basename == "payment-request" and action_name == "create":
                project = request.data.get("project")
                project_obj = Project.objects.filter(pk=project).first() if project else None
                org = project_obj.organization_id if project_obj else org
            if basename == "contractor-payment" and action_name == "create":
                pr = PaymentRequest.objects.filter(pk=request.data.get("payment_request")).select_related("project").first()
                project = pr.project_id if pr else None
                org = pr.project.organization_id if pr else None
            if action_name in {"retrieve", "update", "partial_update", "destroy", "approve", "reject", "submit"}:
                obj = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
                if obj:
                    if hasattr(obj, "project_id"):
                        project = obj.project_id
                        org = obj.project.organization_id
                    elif hasattr(obj, "payment_request_id"):
                        project = obj.payment_request.project_id
                        org = obj.payment_request.project.organization_id
                    elif hasattr(obj, "organization_id"):
                        org = obj.organization_id
            if action_name == "list" and not org and not project:
                return RoleAssignment.objects.filter(user=request.user, organization__is_active=True, role__is_active=True, role__permissions__code__in=codes).exists()
            return any(user_has_permission(request.user, permission, org, project) for permission in codes)
        if action_name in {"approve", "reject"}:
            code = "payments-approve" if getattr(view, "basename", "") == "expense" else "budgets-approve"
        else:
            code = "finance-manage" if action_name in {"create", "update", "partial_update", "destroy", "request_revision", "submit"} else "finance-view"
            if code == "finance-view" and action_name != "list":
                codes = (
                    "finance-view",
                    "finance-manage",
                    "budgets-approve",
                    "payments-submit",
                    "payments-approve",
                )
                return RoleAssignment.objects.filter(user=request.user, organization__is_active=True, role__is_active=True, role__permissions__code__in=codes).exists()
        org_id = request.data.get("organization") or request.query_params.get("organization")
        project_id = request.data.get("project") or request.query_params.get("project")
        if project_id and not org_id:
            org_id = Project.objects.filter(pk=project_id).values_list(
                "organization_id",
                flat=True,
            ).first()
        if action_name == "list":
            if basename == "budget-category":
                list_codes = (
                    "finance-view",
                    "finance-manage",
                    "budgets-approve",
                    "payments-submit",
                    "payments-approve",
                )
                grants = RoleAssignment.objects.filter(
                    user=request.user,
                    organization__is_active=True,
                    role__is_active=True,
                    role__permissions__code__in=list_codes,
                )
                if org_id:
                    grants = grants.filter(organization_id=org_id)
                return grants.exists()

            list_codes = ("finance-view", "finance-manage")
            if basename in {"project-budget", "budget-revision"}:
                list_codes += ("budgets-approve",)
            elif basename == "expense":
                list_codes += ("payments-approve",)
            if not org_id and not project_id:
                return RoleAssignment.objects.filter(
                    user=request.user,
                    organization__is_active=True,
                    role__is_active=True,
                    role__permissions__code__in=list_codes,
                ).exists()
            return any(
                user_has_permission(request.user, permission, org_id, project_id)
                for permission in list_codes
            )
        if action_name == "create" and getattr(view, "basename", "") in {"project-budget", "budget-line", "budget-revision", "expense"}:
            budget_id = request.data.get("budget")
            if budget_id:
                budget = ProjectBudget.objects.filter(pk=budget_id).select_related("project").first()
                project_id = budget.project_id if budget else None
            project = Project.objects.filter(pk=project_id).first() if project_id else None
            org_id = project.organization_id if project else org_id
        if action_name in {"retrieve", "update", "partial_update", "destroy", "approve", "reject", "request_revision", "submit"}:
            obj = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
            if obj is not None:
                if hasattr(obj, "project_id"):
                    project_id = obj.project_id
                    org_id = obj.project.organization_id
                elif hasattr(obj, "budget_id"):
                    project_id = obj.budget.project_id
                    org_id = obj.budget.project.organization_id
                elif hasattr(obj, "organization_id"):
                    org_id = obj.organization_id
        if getattr(view, "basename", "") == "budget-category":
            codes = ("finance-manage",) if action_name in {"create", "update", "partial_update", "destroy"} else ("finance-view", "finance-manage", "budgets-approve")
            grants = RoleAssignment.objects.filter(user=request.user, organization__is_active=True, role__is_active=True, role__permissions__code__in=codes)
            if org_id:
                grants = grants.filter(organization_id=org_id)
            return grants.exists()
        return user_has_permission(request.user, code, org_id, project_id)


class FinanceViewSet(viewsets.ModelViewSet):
    permission_classes = (FinancePermission,)

    def response(self, data, message, status_code=status.HTTP_200_OK):
        return api_response(data, message=message, status_code=status_code)

    def log(self, entity, action):
        record_model_change(actor=self.request.user, entity=entity, action=action,
                            organization_id=entity.project.organization_id if hasattr(entity, "project_id") else entity.budget.project.organization_id if hasattr(entity, "budget_id") else entity.organization_id,
                            project_id=entity.project_id if hasattr(entity, "project_id") else entity.budget.project_id if hasattr(entity, "budget_id") else None)


class BudgetCategoryViewSet(FinanceViewSet):
    serializer_class = BudgetCategorySerializer

    def get_queryset(self):
        qs = BudgetCategory.objects.select_related("organization")
        org = self.request.query_params.get("organization")
        if org:
            qs = qs.filter(organization_id=org)
        if self.request.user.is_superuser:
            return qs
        ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "finance-view",
                "finance-manage",
                "budgets-approve",
                "payments-submit",
                "payments-approve",
            ),
        ).values("organization_id")
        return qs.filter(organization_id__in=ids)

    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data); s.is_valid(raise_exception=True); obj = s.save(); self.log(obj, AuditAction.CREATE)
        return self.response(s.data, "Budget category created.", status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        obj = serializer.save(); self.log(obj, AuditAction.UPDATE)

    def update(self, request, *args, **kwargs):
        obj = self.get_object(); s = self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial", False)); s.is_valid(raise_exception=True); self.perform_update(s)
        return self.response(s.data, "Budget category updated.")

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object(); self.log(obj, AuditAction.DELETE); obj.delete(); return self.response(None, "Budget category deleted.", status.HTTP_204_NO_CONTENT)


class ProjectBudgetViewSet(FinanceViewSet):
    serializer_class = ProjectBudgetSerializer
    queryset = ProjectBudget.objects.select_related("project").prefetch_related("lines__category")

    def get_queryset(self):
        qs = super().get_queryset()
        project = self.request.query_params.get("project")
        if project:
            qs = qs.filter(project_id=project)
        if self.request.user.is_superuser:
            return qs
        allowed = filter_projects_for_permission(Project.objects.all(), self.request.user, "finance-view")
        manage = filter_projects_for_permission(Project.objects.all(), self.request.user, "finance-manage")
        approve = filter_projects_for_permission(Project.objects.all(), self.request.user, "budgets-approve")
        return qs.filter(project_id__in=allowed.union(manage, approve).values("pk"))

    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data); s.is_valid(raise_exception=True); obj = s.save(created_by=request.user, current_amount=s.validated_data["original_amount"])
        self.log(obj, AuditAction.CREATE)
        return self.response(self.get_serializer(obj).data, "Project budget created.", status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.status not in {
            ProjectBudget.Status.DRAFT,
            ProjectBudget.Status.RETURNED,
            ProjectBudget.Status.REJECTED,
        }:
            raise ValidationError("Only draft, rejected, or returned budgets can be edited.")
        s = self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial", False)); s.is_valid(raise_exception=True); obj=s.save(); self.log(obj, AuditAction.UPDATE)
        return self.response(s.data, "Project budget updated.")

    @action(detail=True, methods=("post",))
    def submit(self, request, pk=None):
        obj = self.get_object()
        if obj.status not in {
            ProjectBudget.Status.DRAFT,
            ProjectBudget.Status.RETURNED,
            ProjectBudget.Status.REJECTED,
        }:
            raise ValidationError("Only draft, rejected, or returned budgets can be submitted.")
        with transaction.atomic():
            create_approval_request(obj, request.user)
            obj.status = ProjectBudget.Status.SUBMITTED
            obj.save(update_fields=("status", "updated_at"))
            self.log(obj, AuditAction.STATUS_CHANGE)
        return self.response(self.get_serializer(obj).data, "Project budget submitted for approval.")

    @action(detail=True, methods=("post",))
    def approve(self, request, pk=None):
        obj = self.get_object()
        approval_request = decide_source_record(
            obj,
            request.user,
            ApprovalDecision.Decision.APPROVED,
            request.data.get("comment", request.data.get("decision_note", "")),
        )
        return self.response(
            self.get_serializer(obj).data,
            f"Project budget approval is {approval_request.status.replace('_', ' ')}.",
        )

    @action(detail=True, methods=("post",))
    def reject(self, request, pk=None):
        obj = self.get_object()
        approval_request = decide_source_record(
            obj,
            request.user,
            ApprovalDecision.Decision.REJECTED,
            request.data.get("comment", request.data.get("decision_note", "")),
        )
        return self.response(self.get_serializer(obj).data, f"Project budget approval is {approval_request.status}.")

    @action(detail=True, methods=("post",), url_path="return")
    def return_for_revision(self, request, pk=None):
        obj = self.get_object()
        approval_request = decide_source_record(
            obj,
            request.user,
            ApprovalDecision.Decision.RETURNED,
            request.data.get("comment", request.data.get("decision_note", "")),
        )
        return self.response(self.get_serializer(obj).data, f"Project budget approval is {approval_request.status}.")


class BudgetLineViewSet(FinanceViewSet):
    serializer_class = BudgetLineSerializer

    def get_queryset(self):
        qs = BudgetLine.objects.select_related("budget__project", "category")
        project = self.request.query_params.get("project")
        if project: qs = qs.filter(budget__project_id=project)
        if self.request.user.is_superuser: return qs
        allowed = filter_projects_for_permission(Project.objects.all(), self.request.user, "finance-view")
        manage = filter_projects_for_permission(Project.objects.all(), self.request.user, "finance-manage")
        return qs.filter(budget__project_id__in=allowed.union(manage).values("pk"))

    def create(self, request, *args, **kwargs):
        s=self.get_serializer(data=request.data); s.is_valid(raise_exception=True); budget=s.validated_data["budget"]
        if budget.status not in {ProjectBudget.Status.DRAFT, ProjectBudget.Status.RETURNED, ProjectBudget.Status.REJECTED}: raise ValidationError("Only draft, rejected, or returned budgets can be changed.")
        obj=s.save(); self.log(obj, AuditAction.CREATE); return self.response(s.data, "Budget allocation created.", status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        obj=self.get_object()
        if obj.budget.status not in {ProjectBudget.Status.DRAFT, ProjectBudget.Status.RETURNED, ProjectBudget.Status.REJECTED}: raise ValidationError("Only draft, rejected, or returned budgets can be changed.")
        s=self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial",False)); s.is_valid(raise_exception=True); obj=s.save(); self.log(obj,AuditAction.UPDATE); return self.response(s.data,"Budget allocation updated.")

    def destroy(self, request, *args, **kwargs):
        obj=self.get_object()
        if obj.budget.status not in {ProjectBudget.Status.DRAFT, ProjectBudget.Status.RETURNED, ProjectBudget.Status.REJECTED}: raise ValidationError("Only draft, rejected, or returned budgets can be changed.")
        self.log(obj,AuditAction.DELETE); obj.delete(); return self.response(None,"Budget allocation deleted.",status.HTTP_204_NO_CONTENT)


class BudgetRevisionViewSet(FinanceViewSet):
    serializer_class = BudgetRevisionSerializer
    queryset = BudgetRevision.objects.select_related("budget__project")

    def get_queryset(self):
        qs=super().get_queryset()
        if self.request.user.is_superuser: return qs
        allowed=filter_projects_for_permission(Project.objects.all(),self.request.user,"finance-view")
        manage=filter_projects_for_permission(Project.objects.all(),self.request.user,"finance-manage")
        approve=filter_projects_for_permission(Project.objects.all(),self.request.user,"budgets-approve")
        return qs.filter(budget__project_id__in=allowed.union(manage, approve).values("pk"))

    def create(self, request, *args, **kwargs):
        s=BudgetRevisionCreateSerializer(data=request.data); s.is_valid(raise_exception=True); budget=s.validated_data["budget"]
        if budget.status != ProjectBudget.Status.APPROVED: raise ValidationError("Only approved budgets can be revised.")
        if budget.revisions.filter(status="pending").exists(): raise ValidationError("A budget revision is already pending.")
        with transaction.atomic():
            obj=s.save(previous_amount=budget.current_amount, requested_by=request.user)
            create_approval_request(obj, request.user)
            self.log(obj,AuditAction.CREATE)
        return self.response(self.get_serializer(obj).data,"Budget revision requested.",status.HTTP_201_CREATED)

    @action(detail=True, methods=("post",))
    def approve(self, request, pk=None):
        obj=self.get_object()
        if obj.status != "pending": raise ValidationError("Only pending revisions can be approved.")
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.APPROVED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Budget revision approval is {approval_request.status.replace('_', ' ')}.")

    @action(detail=True, methods=("post",))
    def reject(self, request, pk=None):
        obj=self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.REJECTED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Budget revision approval is {approval_request.status}.")

    @action(detail=True, methods=("post",), url_path="return")
    def return_for_revision(self, request, pk=None):
        obj=self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.RETURNED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Budget revision approval is {approval_request.status}.")


class ExpenseViewSet(FinanceViewSet):
    serializer_class=ExpenseSerializer
    queryset=Expense.objects.select_related("project","category")

    def get_queryset(self):
        qs=super().get_queryset()
        project=self.request.query_params.get("project")
        if project: qs=qs.filter(project_id=project)
        if self.request.user.is_superuser: return qs
        allowed=filter_projects_for_permission(Project.objects.all(),self.request.user,"finance-view")
        manage=filter_projects_for_permission(Project.objects.all(),self.request.user,"finance-manage")
        approve=filter_projects_for_permission(Project.objects.all(),self.request.user,"payments-approve")
        return qs.filter(project_id__in=allowed.union(manage, approve).values("pk"))

    def create(self, request, *args, **kwargs):
        s=self.get_serializer(data=request.data); s.is_valid(raise_exception=True); obj=s.save(created_by=request.user); self.log(obj,AuditAction.CREATE); return self.response(s.data,"Expense recorded.",status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        obj=self.get_object()
        if obj.status not in {Expense.Status.DRAFT, Expense.Status.REJECTED, Expense.Status.RETURNED}: raise ValidationError("Only draft, rejected, or returned expenses can be edited.")
        s=self.get_serializer(obj,data=request.data,partial=kwargs.pop("partial",False)); s.is_valid(raise_exception=True); obj=s.save(); self.log(obj,AuditAction.UPDATE); return self.response(s.data,"Expense updated.")

    @action(detail=True,methods=("post",))
    def submit(self,request,pk=None):
        obj=self.get_object()
        if obj.status not in {Expense.Status.DRAFT,Expense.Status.REJECTED,Expense.Status.RETURNED}: raise ValidationError("Only draft, rejected, or returned expenses can be submitted.")
        with transaction.atomic():
            create_approval_request(obj, request.user)
            obj.status=Expense.Status.SUBMITTED
            obj.save(update_fields=("status","updated_at"))
            self.log(obj,AuditAction.STATUS_CHANGE)
        return self.response(self.get_serializer(obj).data,"Expense submitted.")

    @action(detail=True,methods=("post",))
    def approve(self,request,pk=None):
        obj=self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.APPROVED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Expense approval is {approval_request.status.replace('_', ' ')}.")

    @action(detail=True,methods=("post",))
    def reject(self,request,pk=None):
        obj=self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.REJECTED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Expense approval is {approval_request.status}.")

    @action(detail=True, methods=("post",), url_path="return")
    def return_for_revision(self, request, pk=None):
        obj=self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.RETURNED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Expense approval is {approval_request.status}.")


class PaymentRequestViewSet(FinanceViewSet):
    serializer_class = PaymentRequestSerializer
    queryset = PaymentRequest.objects.select_related("project", "category", "contract")

    def get_queryset(self):
        qs = super().get_queryset()
        project = self.request.query_params.get("project")
        if project: qs = qs.filter(project_id=project)
        if self.request.user.is_superuser: return qs
        scoped = [filter_projects_for_permission(Project.objects.all(), self.request.user, code) for code in ("finance-view", "finance-manage", "payments-submit", "payments-approve")]
        allowed = scoped[0].union(*scoped[1:])
        return qs.filter(project_id__in=allowed.values("pk"))

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data); serializer.is_valid(raise_exception=True)
        obj = serializer.save(requested_by=request.user); self.log(obj, AuditAction.CREATE)
        return self.response(serializer.data, "Payment request created.", status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.status not in (PaymentRequest.Status.DRAFT, PaymentRequest.Status.REJECTED, PaymentRequest.Status.RETURNED):
            raise ValidationError("Only draft, rejected, or returned payment requests can be edited.")
        serializer = self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial", False)); serializer.is_valid(raise_exception=True)
        obj = serializer.save(); self.log(obj, AuditAction.UPDATE)
        return self.response(serializer.data, "Payment request updated.")

    @action(detail=True, methods=("post",))
    def submit(self, request, pk=None):
        obj = self.get_object()
        if obj.status not in (PaymentRequest.Status.DRAFT, PaymentRequest.Status.REJECTED, PaymentRequest.Status.RETURNED):
            raise ValidationError("Only draft, rejected, or returned payment requests can be submitted.")
        with transaction.atomic():
            create_approval_request(obj, request.user)
            obj.status = PaymentRequest.Status.SUBMITTED
            obj.save(update_fields=("status", "updated_at"))
            self.log(obj, AuditAction.STATUS_CHANGE)
        return self.response(self.get_serializer(obj).data, "Payment request submitted.")

    @action(detail=True, methods=("post",))
    def approve(self, request, pk=None):
        obj = self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.APPROVED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Payment request approval is {approval_request.status.replace('_', ' ')}.")

    @action(detail=True, methods=("post",))
    def reject(self, request, pk=None):
        obj = self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.REJECTED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Payment request approval is {approval_request.status}.")

    @action(detail=True, methods=("post",), url_path="return")
    def return_for_revision(self, request, pk=None):
        obj = self.get_object()
        approval_request = decide_source_record(obj, request.user, ApprovalDecision.Decision.RETURNED, request.data.get("comment", request.data.get("decision_note", "")))
        return self.response(self.get_serializer(obj).data, f"Payment request approval is {approval_request.status}.")


class ContractorPaymentViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = ContractorPaymentSerializer
    permission_classes = (FinancePermission,)

    def response(self, data, message, status_code=status.HTTP_200_OK):
        return api_response(data, message=message, status_code=status_code)

    def get_queryset(self):
        qs = ContractorPayment.objects.select_related("payment_request__project", "contract")
        if self.request.user.is_superuser: return qs
        scoped = [filter_projects_for_permission(Project.objects.all(), self.request.user, code) for code in ("finance-view", "finance-manage", "payments-approve")]
        allowed = scoped[0].union(*scoped[1:])
        return qs.filter(payment_request__project_id__in=allowed.values("pk"))

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data); serializer.is_valid(raise_exception=True)
        payment_request = serializer.validated_data["payment_request"]
        contract = serializer.validated_data["contract"]
        already_paid = ContractorPayment.objects.filter(contract=contract).aggregate(total=Sum("amount"))["total"] or 0
        if already_paid + serializer.validated_data["amount"] > contract.value:
            raise ValidationError({"amount": "This payment would exceed the contract value."})
        with transaction.atomic():
            payment = serializer.save(recorded_by=request.user)
            payment_request.status = PaymentRequest.Status.PAID
            payment_request.save(update_fields=("status", "updated_at"))
            record_audit_event(actor=request.user, action=AuditAction.CREATE, entity=payment, summary="Recorded contractor payment.", organization_id=payment_request.project.organization_id, project_id=payment_request.project_id)
            record_audit_event(actor=request.user, action=AuditAction.STATUS_CHANGE, entity=payment_request, summary="Marked payment request paid.", organization_id=payment_request.project.organization_id, project_id=payment_request.project_id)
        return self.response(serializer.data, "Contractor payment recorded.", status.HTTP_201_CREATED)


class ApprovalDefinitionViewSet(FinanceViewSet):
    serializer_class = ApprovalDefinitionSerializer

    def get_queryset(self):
        qs = ApprovalDefinition.objects.select_related("organization")
        organization = self.request.query_params.get("organization")
        if organization: qs = qs.filter(organization_id=organization)
        if self.request.user.is_superuser: return qs
        org_ids = RoleAssignment.objects.filter(user=self.request.user, organization__is_active=True, role__is_active=True, role__permissions__code="approvals-configure").values("organization_id")
        return qs.filter(organization_id__in=org_ids)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data); serializer.is_valid(raise_exception=True)
        obj = serializer.save(created_by=request.user); self.log(obj, AuditAction.CREATE)
        return self.response(serializer.data, "Approval definition created.", status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        obj = self.get_object(); serializer = self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial", False)); serializer.is_valid(raise_exception=True)
        obj = serializer.save(); self.log(obj, AuditAction.UPDATE)
        return self.response(serializer.data, "Approval definition updated.")

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object(); self.log(obj, AuditAction.DELETE); obj.delete()
        return self.response(None, "Approval definition deleted.", status.HTTP_204_NO_CONTENT)


class ApprovalWorkflowPermission(BasePermission):
    permission_codes = (
        "finance-view",
        "finance-manage",
        "payments-approve",
        "payments-submit",
        "budgets-approve",
        "approvals-review",
    )

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        if getattr(view, "action", None) == "cancel_request":
            approval_request = ApprovalRequest.objects.filter(
                pk=view.kwargs.get("pk")
            ).first()
            return bool(
                approval_request
                and approval_request.requested_by_id == request.user.pk
                and not approval_request.steps.filter(decision__isnull=False).exists()
            )
        if getattr(view, "action", None) in {"approve", "reject", "return_request"}:
            approval_request = ApprovalRequest.objects.filter(
                pk=view.kwargs.get("pk")
            ).first()
            return bool(
                approval_request
                and user_can_decide(request.user, approval_request)
            )
        return (
            view.get_queryset().exists()
            or RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=self.permission_codes,
            ).exists()
        )


class ApprovalRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ApprovalRequestSerializer
    permission_classes = (ApprovalWorkflowPermission,)

    def get_queryset(self):
        queryset = visible_approval_requests(self.request.user)
        project = self.request.query_params.get("project")
        status_filter = self.request.query_params.get("status")
        record_type = self.request.query_params.get("record_type")
        if project:
            queryset = queryset.filter(project_id=project)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if record_type:
            queryset = queryset.filter(record_type=record_type)
        return queryset

    def response(self, data, message, status_code=status.HTTP_200_OK):
        return api_response(data, message=message, status_code=status_code)

    def retrieve(self, request, *args, **kwargs):
        approval_request = self.get_object()
        return self.response(self.get_serializer(approval_request).data, "Approval request.")

    def _decide(self, request, decision):
        serializer = ApprovalDecisionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        approval_request = decide_approval_request(
            self.get_object(),
            request.user,
            decision,
            serializer.validated_data["comment"],
        )
        approval_request = self.get_queryset().get(pk=approval_request.pk)
        return self.response(
            self.get_serializer(approval_request).data,
            f"Approval request is {approval_request.status.replace('_', ' ')}.",
        )

    @action(detail=True, methods=("post",), url_path="cancel")
    def cancel_request(self, request, pk=None):
        serializer = ApprovalDecisionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        approval_request = cancel_approval_request(
            self.get_object(),
            request.user,
            serializer.validated_data["comment"],
        )
        approval_request = self.get_queryset().get(pk=approval_request.pk)
        return self.response(
            self.get_serializer(approval_request).data,
            "Approval request cancelled.",
        )

    @action(detail=True, methods=("post",))
    def approve(self, request, pk=None):
        return self._decide(request, ApprovalDecision.Decision.APPROVED)

    @action(detail=True, methods=("post",))
    def reject(self, request, pk=None):
        return self._decide(request, ApprovalDecision.Decision.REJECTED)

    @action(detail=True, methods=("post",), url_path="return")
    def return_request(self, request, pk=None):
        return self._decide(request, ApprovalDecision.Decision.RETURNED)


class ApprovalDecisionViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = ApprovalDecisionSerializer
    permission_classes = (ApprovalWorkflowPermission,)

    def get_queryset(self):
        queryset = ApprovalDecision.objects.select_related(
            "reviewer", "step__approval_request"
        ).filter(step__approval_request__in=visible_approval_requests(self.request.user))
        approval_request = self.request.query_params.get("approval_request")
        if approval_request:
            queryset = queryset.filter(step__approval_request_id=approval_request)
        return queryset


FINANCE_READ_PERMISSIONS = ("finance-view", "finance-manage")


def financially_visible_projects(user):
    projects = Project.objects.all()
    if user.is_superuser:
        return projects
    scoped_projects = [
        filter_projects_for_permission(projects, user, permission)
        for permission in FINANCE_READ_PERMISSIONS
    ]
    allowed = scoped_projects[0].union(*scoped_projects[1:])
    return projects.filter(pk__in=allowed.values("pk"))


class FinanceAnalyticsPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return RoleAssignment.objects.filter(
            user=request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=FINANCE_READ_PERMISSIONS,
        ).exists()


class FinancialSummaryViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = ProjectFinancialSummarySerializer
    permission_classes = (FinanceAnalyticsPermission,)
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        queryset = financially_visible_projects(self.request.user).select_related(
            "organization"
        )
        project = self.request.query_params.get("project")
        organization = self.request.query_params.get("organization")
        if project:
            queryset = queryset.filter(pk=project)
        if organization:
            queryset = queryset.filter(organization_id=organization)
        return queryset.order_by("name", "pk")

    def list(self, request, *args, **kwargs):
        paginator = self.pagination_class()
        projects = paginator.paginate_queryset(self.get_queryset(), request, view=self)
        project_ids = [project.pk for project in projects]
        zero = Decimal("0.00")

        budgets = ProjectBudget.objects.filter(
            project_id__in=project_ids,
            status__in=(ProjectBudget.Status.APPROVED, ProjectBudget.Status.CLOSED),
        ).in_bulk(field_name="project_id")

        revision_totals = defaultdict(
            lambda: {"count": 0, "adjustment": zero}
        )
        for project_id, previous_amount, revised_amount in BudgetRevision.objects.filter(
            budget__project_id__in=project_ids,
            status=BudgetRevision.Status.APPROVED,
        ).values_list("budget__project_id", "previous_amount", "revised_amount"):
            totals = revision_totals[project_id]
            totals["count"] += 1
            totals["adjustment"] += revised_amount - previous_amount

        approved_expenses = dict(
            Expense.objects.filter(
                project_id__in=project_ids,
                status=Expense.Status.APPROVED,
            )
            .values("project_id")
            .annotate(total=Sum("amount"))
            .values_list("project_id", "total")
        )
        contractor_payments = dict(
            ContractorPayment.objects.filter(
                payment_request__project_id__in=project_ids,
            )
            .values("payment_request__project_id")
            .annotate(total=Sum("amount"))
            .values_list("payment_request__project_id", "total")
        )

        request_totals = defaultdict(
            lambda: {
                "pending_count": 0,
                "pending_amount": zero,
                "approved_unpaid_count": 0,
                "approved_unpaid_amount": zero,
                "approved_commitment": zero,
            }
        )
        for project_id, payment_status, amount in PaymentRequest.objects.filter(
            project_id__in=project_ids,
        ).values_list("project_id", "status", "amount"):
            totals = request_totals[project_id]
            if payment_status == PaymentRequest.Status.SUBMITTED:
                totals["pending_count"] += 1
                totals["pending_amount"] += amount
            elif payment_status == PaymentRequest.Status.APPROVED:
                totals["approved_unpaid_count"] += 1
                totals["approved_unpaid_amount"] += amount
                totals["approved_commitment"] += amount
            elif payment_status == PaymentRequest.Status.PAID:
                totals["approved_commitment"] += amount

        summaries = []
        for project in projects:
            budget = budgets.get(project.pk)
            original_budget = budget.original_amount if budget else zero
            current_budget = budget.current_amount if budget else zero
            expense_total = approved_expenses.get(project.pk, zero) or zero
            contractor_payment_total = contractor_payments.get(project.pk, zero) or zero
            request_data = request_totals[project.pk]
            recorded_expenditure = expense_total + contractor_payment_total
            committed_amount = expense_total + request_data["approved_commitment"]
            revision_data = revision_totals[project.pk]

            summaries.append({
                "project_id": project.pk,
                "project_code": project.code,
                "project_name": project.name,
                "currency": budget.currency if budget else "GHS",
                "original_approved_budget": original_budget,
                "approved_revision_count": revision_data["count"],
                "approved_revision_adjustment": revision_data["adjustment"],
                "current_approved_budget": current_budget,
                "approved_expenses": expense_total,
                "contractor_payments_recorded": contractor_payment_total,
                "total_recorded_expenditure": recorded_expenditure,
                "pending_payment_request_count": request_data["pending_count"],
                "pending_payment_request_amount": request_data["pending_amount"],
                "approved_unpaid_payment_request_count": request_data["approved_unpaid_count"],
                "approved_unpaid_payment_request_amount": request_data["approved_unpaid_amount"],
                "remaining_budget": current_budget - committed_amount,
                "budget_utilization_percentage": (
                    (committed_amount * Decimal("100") / current_budget).quantize(
                        Decimal("0.01")
                    )
                    if current_budget
                    else None
                ),
            })

        serializer = self.get_serializer(summaries, many=True)
        return paginator.get_paginated_response(serializer.data)


class FinancialAuditHistoryViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = FinancialAuditEventSerializer
    permission_classes = (FinanceAnalyticsPermission,)
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        queryset = AuditLog.objects.filter(
            entity_type__startswith="finance.",
        )
        if not self.request.user.is_superuser:
            project_ids = financially_visible_projects(
                self.request.user
            ).values("pk")
            organization_ids = RoleAssignment.objects.filter(
                user=self.request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=FINANCE_READ_PERMISSIONS,
                project_id__isnull=True,
            ).values("organization_id")
            queryset = queryset.filter(
                Q(project_id__in=project_ids)
                | Q(organization_id__in=organization_ids)
            )

        project = self.request.query_params.get("project")
        organization = self.request.query_params.get("organization")
        action_filter = self.request.query_params.get("action")
        entity_type = self.request.query_params.get("entity_type")
        if project:
            queryset = queryset.filter(project_id=project)
        if organization:
            queryset = queryset.filter(organization_id=organization)
        if action_filter:
            queryset = queryset.filter(action=action_filter)
        if entity_type:
            queryset = queryset.filter(entity_type__icontains=entity_type)
        return queryset.order_by("-created_at", "-pk")

    def list(self, request, *args, **kwargs):
        paginator = self.pagination_class()
        events = paginator.paginate_queryset(self.get_queryset(), request, view=self)
        serializer = self.get_serializer(events, many=True)
        return paginator.get_paginated_response(serializer.data)
