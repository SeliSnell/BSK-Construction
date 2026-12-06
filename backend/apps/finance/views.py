from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.accounts.models import AccessPermission
from apps.accounts.permissions import filter_projects_for_permission, user_has_permission
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change, record_audit_event
from apps.projects.models import Project
from config.api.responses import api_response
from .models import (ApprovalDefinition, BudgetCategory, BudgetLine, BudgetRevision,
                     ContractorPayment, Expense, PaymentRequest, ProjectBudget)
from .serializers import (ApprovalDefinitionSerializer, BudgetCategorySerializer,
                          BudgetLineSerializer, BudgetRevisionSerializer,
                          BudgetRevisionCreateSerializer, ContractorPaymentSerializer,
                          ExpenseSerializer, PaymentRequestSerializer, ProjectBudgetSerializer)


class FinancePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action_name = getattr(view, "action", "list")
        basename = getattr(view, "basename", "")
        if basename == "approval-definition":
            codes = ("approvals-configure",)
        elif basename == "payment-request":
            codes = (("payments-submit", "finance-manage") if action_name in {"create", "update", "partial_update", "submit"}
                     else ("payments-approve",) if action_name in {"approve", "reject"}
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
                codes = ("finance-view", "finance-manage", "budgets-approve")
                return RoleAssignment.objects.filter(user=request.user, organization__is_active=True, role__is_active=True, role__permissions__code__in=codes).exists()
        org_id = request.data.get("organization") or request.query_params.get("organization")
        project_id = request.data.get("project") or request.query_params.get("project")
        if action_name == "list" and not org_id and not project_id:
            return RoleAssignment.objects.filter(user=request.user, organization__is_active=True, role__is_active=True, role__permissions__code=code).exists()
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
        ids = RoleAssignment.objects.filter(user=self.request.user, organization__is_active=True, role__is_active=True, role__permissions__code__in=("finance-view", "finance-manage", "budgets-approve")).values("organization_id")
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
        if obj.status != ProjectBudget.Status.DRAFT:
            raise ValidationError("Only draft budgets can be edited.")
        s = self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial", False)); s.is_valid(raise_exception=True); obj=s.save(); self.log(obj, AuditAction.UPDATE)
        return self.response(s.data, "Project budget updated.")

    @action(detail=True, methods=("post",))
    def approve(self, request, pk=None):
        obj = self.get_object()
        if obj.status != ProjectBudget.Status.DRAFT:
            raise ValidationError("Only draft budgets can be approved.")
        lines_total = sum((line.amount for line in obj.lines.all()), start=0)
        if obj.lines.exists() and lines_total > obj.original_amount:
            raise ValidationError({"lines": "Budget category allocations cannot exceed the budget amount."})
        with transaction.atomic():
            obj.status = ProjectBudget.Status.APPROVED
            obj.current_amount = obj.original_amount
            obj.save(update_fields=("status", "current_amount", "updated_at"))
            obj.project.approved_budget = obj.original_amount
            obj.project.save(update_fields=("approved_budget", "updated_at"))
            record_audit_event(actor=request.user, action=AuditAction.APPROVAL, entity=obj, summary="Approved project budget.", organization_id=obj.project.organization_id, project_id=obj.project_id)
        return self.response(self.get_serializer(obj).data, "Project budget approved.")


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
        if budget.status != ProjectBudget.Status.DRAFT: raise ValidationError("Only draft budgets can be changed.")
        obj=s.save(); self.log(obj, AuditAction.CREATE); return self.response(s.data, "Budget allocation created.", status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        obj=self.get_object()
        if obj.budget.status != ProjectBudget.Status.DRAFT: raise ValidationError("Only draft budgets can be changed.")
        s=self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial",False)); s.is_valid(raise_exception=True); obj=s.save(); self.log(obj,AuditAction.UPDATE); return self.response(s.data,"Budget allocation updated.")

    def destroy(self, request, *args, **kwargs):
        obj=self.get_object()
        if obj.budget.status != ProjectBudget.Status.DRAFT: raise ValidationError("Only draft budgets can be changed.")
        self.log(obj,AuditAction.DELETE); obj.delete(); return self.response(None,"Budget allocation deleted.",status.HTTP_204_NO_CONTENT)


class BudgetRevisionViewSet(FinanceViewSet):
    serializer_class = BudgetRevisionSerializer
    queryset = BudgetRevision.objects.select_related("budget__project")

    def get_queryset(self):
        qs=super().get_queryset()
        if self.request.user.is_superuser: return qs
        allowed=filter_projects_for_permission(Project.objects.all(),self.request.user,"finance-view")
        manage=filter_projects_for_permission(Project.objects.all(),self.request.user,"finance-manage")
        return qs.filter(budget__project_id__in=allowed.union(manage).values("pk"))

    def create(self, request, *args, **kwargs):
        s=BudgetRevisionCreateSerializer(data=request.data); s.is_valid(raise_exception=True); budget=s.validated_data["budget"]
        if budget.status != ProjectBudget.Status.APPROVED: raise ValidationError("Only approved budgets can be revised.")
        if budget.revisions.filter(status="pending").exists(): raise ValidationError("A budget revision is already pending.")
        obj=s.save(previous_amount=budget.current_amount, requested_by=request.user); self.log(obj,AuditAction.CREATE)
        return self.response(self.get_serializer(obj).data,"Budget revision requested.",status.HTTP_201_CREATED)

    @action(detail=True, methods=("post",))
    def approve(self, request, pk=None):
        obj=self.get_object()
        if obj.status != "pending": raise ValidationError("Only pending revisions can be approved.")
        with transaction.atomic():
            obj.status="approved"; obj.decided_by=request.user; obj.decided_at=timezone.now(); obj.decision_note=request.data.get("decision_note", ""); obj.save()
            budget=obj.budget; budget.current_amount=obj.revised_amount; budget.save(update_fields=("current_amount","updated_at")); budget.project.approved_budget=obj.revised_amount; budget.project.save(update_fields=("approved_budget","updated_at"))
            record_audit_event(actor=request.user,action=AuditAction.APPROVAL,entity=obj,summary="Approved budget revision.",organization_id=budget.project.organization_id,project_id=budget.project_id)
        return self.response(self.get_serializer(obj).data,"Budget revision approved.")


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
        if obj.status not in {Expense.Status.DRAFT, Expense.Status.REJECTED}: raise ValidationError("Only draft or rejected expenses can be edited.")
        s=self.get_serializer(obj,data=request.data,partial=kwargs.pop("partial",False)); s.is_valid(raise_exception=True); obj=s.save(); self.log(obj,AuditAction.UPDATE); return self.response(s.data,"Expense updated.")

    @action(detail=True,methods=("post",))
    def submit(self,request,pk=None):
        obj=self.get_object()
        if obj.status not in {Expense.Status.DRAFT,Expense.Status.REJECTED}: raise ValidationError("Only draft or rejected expenses can be submitted.")
        obj.status=Expense.Status.SUBMITTED; obj.save(update_fields=("status","updated_at")); self.log(obj,AuditAction.STATUS_CHANGE)
        return self.response(self.get_serializer(obj).data,"Expense submitted.")

    @action(detail=True,methods=("post",))
    def approve(self,request,pk=None):
        obj=self.get_object()
        if obj.status != Expense.Status.SUBMITTED: raise ValidationError("Only submitted expenses can be approved.")
        budget = ProjectBudget.objects.filter(project=obj.project).first()
        cap = budget.current_amount if budget is not None else obj.project.approved_budget
        already_approved = Expense.objects.filter(project=obj.project, status=Expense.Status.APPROVED).exclude(pk=obj.pk).aggregate(total=Sum("amount"))["total"] or 0
        approved_requests = PaymentRequest.objects.filter(project=obj.project, status__in=(PaymentRequest.Status.APPROVED, PaymentRequest.Status.PAID)).aggregate(total=Sum("amount"))["total"] or 0
        if already_approved + approved_requests + obj.amount > cap: raise ValidationError({"amount": "Approving this expense would exceed the project's approved budget."})
        obj.status=Expense.Status.APPROVED; obj.reviewed_by=request.user; obj.save(update_fields=("status","reviewed_by","updated_at")); self.log(obj,AuditAction.APPROVAL)
        return self.response(self.get_serializer(obj).data,"Expense approved.")

    @action(detail=True,methods=("post",))
    def reject(self,request,pk=None):
        obj=self.get_object()
        if obj.status != Expense.Status.SUBMITTED: raise ValidationError("Only submitted expenses can be rejected.")
        note=request.data.get("decision_note", "").strip()
        if not note: raise ValidationError({"decision_note": "A reason is required."})
        obj.status=Expense.Status.REJECTED; obj.reviewed_by=request.user; obj.save(update_fields=("status","reviewed_by","updated_at"))
        record_audit_event(actor=request.user,action=AuditAction.APPROVAL,entity=obj,summary="Rejected expense.",organization_id=obj.project.organization_id,project_id=obj.project_id,metadata={"decision_note":note})
        return self.response(self.get_serializer(obj).data,"Expense rejected.")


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
        if obj.status not in (PaymentRequest.Status.DRAFT, PaymentRequest.Status.REJECTED):
            raise ValidationError("Only draft or rejected payment requests can be edited.")
        serializer = self.get_serializer(obj, data=request.data, partial=kwargs.pop("partial", False)); serializer.is_valid(raise_exception=True)
        obj = serializer.save(); self.log(obj, AuditAction.UPDATE)
        return self.response(serializer.data, "Payment request updated.")

    @action(detail=True, methods=("post",))
    def submit(self, request, pk=None):
        obj = self.get_object()
        if obj.status not in (PaymentRequest.Status.DRAFT, PaymentRequest.Status.REJECTED):
            raise ValidationError("Only draft or rejected payment requests can be submitted.")
        obj.status = PaymentRequest.Status.SUBMITTED; obj.save(update_fields=("status", "updated_at")); self.log(obj, AuditAction.STATUS_CHANGE)
        return self.response(self.get_serializer(obj).data, "Payment request submitted.")

    @action(detail=True, methods=("post",))
    def approve(self, request, pk=None):
        obj = self.get_object()
        if obj.status != PaymentRequest.Status.SUBMITTED:
            raise ValidationError("Only submitted payment requests can be approved.")
        paid_expenses = Expense.objects.filter(project=obj.project, status=Expense.Status.APPROVED).aggregate(total=Sum("amount"))["total"] or 0
        approved_requests = PaymentRequest.objects.filter(project=obj.project, status__in=(PaymentRequest.Status.APPROVED, PaymentRequest.Status.PAID)).exclude(pk=obj.pk).aggregate(total=Sum("amount"))["total"] or 0
        budget = ProjectBudget.objects.filter(project=obj.project).first()
        cap = budget.current_amount if budget else obj.project.approved_budget
        if paid_expenses + approved_requests + obj.amount > cap:
            raise ValidationError({"amount": "Approving this request would exceed the project's approved budget."})
        if obj.contract_id:
            paid = ContractorPayment.objects.filter(contract=obj.contract).aggregate(total=Sum("amount"))["total"] or 0
            pending = PaymentRequest.objects.filter(contract=obj.contract, status__in=(PaymentRequest.Status.APPROVED, PaymentRequest.Status.PAID)).exclude(pk=obj.pk).aggregate(total=Sum("amount"))["total"] or 0
            if paid + pending + obj.amount > obj.contract.value:
                raise ValidationError({"amount": "Approving this request would exceed the contract value."})
        obj.status = PaymentRequest.Status.APPROVED; obj.reviewed_by = request.user; obj.decision_note = request.data.get("decision_note", ""); obj.save(update_fields=("status", "reviewed_by", "decision_note", "updated_at"))
        record_audit_event(actor=request.user, action=AuditAction.APPROVAL, entity=obj, summary="Approved payment request.", organization_id=obj.project.organization_id, project_id=obj.project_id)
        return self.response(self.get_serializer(obj).data, "Payment request approved.")

    @action(detail=True, methods=("post",))
    def reject(self, request, pk=None):
        obj = self.get_object()
        if obj.status != PaymentRequest.Status.SUBMITTED:
            raise ValidationError("Only submitted payment requests can be rejected.")
        note = request.data.get("decision_note", "").strip()
        if not note: raise ValidationError({"decision_note": "A reason is required."})
        obj.status = PaymentRequest.Status.REJECTED; obj.reviewed_by = request.user; obj.decision_note = note; obj.save(update_fields=("status", "reviewed_by", "decision_note", "updated_at"))
        record_audit_event(actor=request.user, action=AuditAction.APPROVAL, entity=obj, summary="Rejected payment request.", organization_id=obj.project.organization_id, project_id=obj.project_id, metadata={"decision_note": note})
        return self.response(self.get_serializer(obj).data, "Payment request rejected.")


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
