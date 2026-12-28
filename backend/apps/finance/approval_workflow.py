from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import RoleAssignment
from apps.accounts.permissions import user_has_permission
from apps.audit.models import AuditAction
from apps.audit.services import record_audit_event
from apps.projects.models import Project

from .models import (
    ApprovalDecision,
    ApprovalDefinition,
    ApprovalRequest,
    ApprovalStep,
    BudgetRevision,
    Expense,
    PaymentRequest,
    ProjectBudget,
)


READ_PERMISSIONS = {"finance-view", "finance-manage", "approvals-review"}
ACTIVE_REQUEST_STATUSES = (
    ApprovalRequest.Status.PENDING,
    ApprovalRequest.Status.UNDER_REVIEW,
)


def _record_details(source):
    if isinstance(source, ProjectBudget):
        return ApprovalDefinition.RecordType.BUDGET, source.project, source.original_amount
    if isinstance(source, BudgetRevision):
        return ApprovalDefinition.RecordType.BUDGET_REVISION, source.budget.project, source.revised_amount
    if isinstance(source, Expense):
        return ApprovalDefinition.RecordType.EXPENSE, source.project, source.amount
    if isinstance(source, PaymentRequest):
        return ApprovalDefinition.RecordType.PAYMENT_REQUEST, source.project, source.amount
    raise TypeError(f"Unsupported approval source: {source._meta.label_lower}")


def active_request_for(source):
    content_type = ContentType.objects.get_for_model(source, for_concrete_model=False)
    return ApprovalRequest.objects.filter(
        content_type=content_type,
        object_id=source.pk,
        status__in=ACTIVE_REQUEST_STATUSES,
    ).first()


def create_approval_request(source, actor):
    record_type, project, amount = _record_details(source)
    amount = Decimal(amount)
    content_type = ContentType.objects.get_for_model(source, for_concrete_model=False)
    if active_request_for(source):
        raise ValidationError("This financial record already has an active approval request.")

    definitions = list(
        ApprovalDefinition.objects.filter(
            organization_id=project.organization_id,
            record_type=record_type,
            is_active=True,
            minimum_amount__lte=amount,
        )
        .filter(Q(maximum_amount__isnull=True) | Q(maximum_amount__gte=amount))
        .order_by("approval_level", "created_at")
    )
    if not definitions:
        raise ValidationError(
            {"approval": "No active approval definition matches this record and amount."}
        )

    approval_request = ApprovalRequest.objects.create(
        organization_id=project.organization_id,
        project=project,
        content_type=content_type,
        object_id=source.pk,
        record_type=record_type,
        amount=amount,
        current_level=definitions[0].approval_level,
        requested_by=actor,
    )
    ApprovalStep.objects.bulk_create(
        [
            ApprovalStep(
                approval_request=approval_request,
                definition=definition,
                definition_name=definition.name,
                approval_level=definition.approval_level,
                approver_permission=definition.approver_permission,
            )
            for definition in definitions
        ]
    )
    record_audit_event(
        actor=actor,
        action=AuditAction.CREATE,
        entity=approval_request,
        summary="Created financial approval request.",
        organization_id=project.organization_id,
        project_id=project.pk,
        metadata={"record_type": record_type},
    )
    return approval_request


def user_can_decide(user, approval_request):
    if approval_request.requested_by_id == user.pk:
        return False
    prefetched_steps = getattr(approval_request, "_prefetched_objects_cache", {}).get("steps")
    if prefetched_steps is None:
        steps = approval_request.steps.filter(
            approval_level=approval_request.current_level,
            status=ApprovalStep.Status.PENDING,
        )
    else:
        steps = (
            step
            for step in prefetched_steps
            if step.approval_level == approval_request.current_level
            and step.status == ApprovalStep.Status.PENDING
        )
    return any(
        user_has_permission(
            user,
            step.approver_permission,
            approval_request.organization_id,
            approval_request.project_id,
        )
        for step in steps
    )


def visible_approval_requests(user):
    queryset = ApprovalRequest.objects.select_related(
        "organization", "project", "content_type", "requested_by"
    ).prefetch_related("steps__decision", "steps__definition")
    if user.is_superuser:
        return queryset

    visible = Q(requested_by=user)
    assignments = RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
    ).prefetch_related("role__permissions")
    for assignment in assignments:
        codes = {permission.code for permission in assignment.role.permissions.all()}
        scope = (
            Q(project_id=assignment.project_id)
            if assignment.project_id
            else Q(organization_id=assignment.organization_id)
        )
        if codes & READ_PERMISSIONS:
            visible |= scope
        if codes:
            visible |= scope & Q(steps__approver_permission__in=codes)
    return queryset.filter(visible).distinct()


def _validate_final_approval(source):
    if isinstance(source, ProjectBudget):
        total = sum((line.amount for line in source.lines.all()), start=Decimal("0"))
        if source.lines.exists() and total > source.original_amount:
            raise ValidationError(
                {"lines": "Budget category allocations cannot exceed the budget amount."}
            )
        return

    project = Project.objects.select_for_update().get(pk=_record_details(source)[1].pk)
    expenses = Expense.objects.filter(project=project, status=Expense.Status.APPROVED)
    if isinstance(source, Expense):
        expenses = expenses.exclude(pk=source.pk)
    approved_expenses = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    approved_payments = PaymentRequest.objects.filter(
        project=project,
        status__in=(PaymentRequest.Status.APPROVED, PaymentRequest.Status.PAID),
    )
    if isinstance(source, PaymentRequest):
        approved_payments = approved_payments.exclude(pk=source.pk)
    payment_total = approved_payments.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    budget = ProjectBudget.objects.filter(project=project).first()
    cap = budget.current_amount if budget else project.approved_budget

    if isinstance(source, Expense):
        if approved_expenses + payment_total + source.amount > cap:
            raise ValidationError(
                {"amount": "Approving this expense would exceed the project's approved budget."}
            )
    elif isinstance(source, PaymentRequest):
        if approved_expenses + payment_total + source.amount > cap:
            raise ValidationError(
                {"amount": "Approving this request would exceed the project's approved budget."}
            )
        if source.contract_id:
            paid = source.contract.payments.aggregate(total=Sum("amount"))["total"] or Decimal("0")
            reserved = PaymentRequest.objects.filter(
                contract=source.contract,
                status=PaymentRequest.Status.APPROVED,
            ).exclude(pk=source.pk).aggregate(total=Sum("amount"))["total"] or Decimal("0")
            if paid + reserved + source.amount > source.contract.value:
                raise ValidationError(
                    {"amount": "Approving this request would exceed the contract value."}
                )


def _apply_source_decision(source, decision, actor, comment):
    now = timezone.now()
    if decision == ApprovalDecision.Decision.APPROVED:
        _validate_final_approval(source)
        if isinstance(source, ProjectBudget):
            source.status = ProjectBudget.Status.APPROVED
            source.current_amount = source.original_amount
            source.save(update_fields=("status", "current_amount", "updated_at"))
            project = source.project
            project.approved_budget = source.original_amount
            project.save(update_fields=("approved_budget", "updated_at"))
        elif isinstance(source, BudgetRevision):
            source.status = BudgetRevision.Status.APPROVED
            source.decided_by = actor
            source.decided_at = now
            source.decision_note = comment
            source.save(update_fields=("status", "decided_by", "decided_at", "decision_note"))
            budget = source.budget
            budget.current_amount = source.revised_amount
            budget.save(update_fields=("current_amount", "updated_at"))
            project = budget.project
            project.approved_budget = source.revised_amount
            project.save(update_fields=("approved_budget", "updated_at"))
        elif isinstance(source, Expense):
            source.status = Expense.Status.APPROVED
            source.reviewed_by = actor
            source.save(update_fields=("status", "reviewed_by", "updated_at"))
        elif isinstance(source, PaymentRequest):
            source.status = PaymentRequest.Status.APPROVED
            source.reviewed_by = actor
            source.decision_note = comment
            source.save(update_fields=("status", "reviewed_by", "decision_note", "updated_at"))
        return

    returned = decision == ApprovalDecision.Decision.RETURNED
    if isinstance(source, ProjectBudget):
        source.status = (
            ProjectBudget.Status.RETURNED if returned else ProjectBudget.Status.REJECTED
        )
        source.save(update_fields=("status", "updated_at"))
    elif isinstance(source, BudgetRevision):
        source.status = (
            BudgetRevision.Status.RETURNED if returned else BudgetRevision.Status.REJECTED
        )
        source.decided_by = actor
        source.decided_at = now
        source.decision_note = comment
        source.save(update_fields=("status", "decided_by", "decided_at", "decision_note"))
    elif isinstance(source, Expense):
        source.status = Expense.Status.RETURNED if returned else Expense.Status.REJECTED
        source.reviewed_by = actor
        source.save(update_fields=("status", "reviewed_by", "updated_at"))
    elif isinstance(source, PaymentRequest):
        source.status = PaymentRequest.Status.RETURNED if returned else PaymentRequest.Status.REJECTED
        source.reviewed_by = actor
        source.decision_note = comment
        source.save(update_fields=("status", "reviewed_by", "decision_note", "updated_at"))


@transaction.atomic
def decide_approval_request(approval_request, actor, decision, comment=""):
    request = ApprovalRequest.objects.select_for_update().get(pk=approval_request.pk)
    if request.status not in ACTIVE_REQUEST_STATUSES:
        raise ValidationError("This approval request is no longer active.")
    if decision not in ApprovalDecision.Decision.values:
        raise ValidationError({"decision": "Select an allowed approval decision."})
    comment = comment.strip()
    if decision in (ApprovalDecision.Decision.REJECTED, ApprovalDecision.Decision.RETURNED) and not comment:
        raise ValidationError({"comment": "A reason is required for this decision."})

    steps = list(
        request.steps.filter(
            approval_level=request.current_level,
            status=ApprovalStep.Status.PENDING,
        ).order_by("created_at", "pk")
    )
    step = next(
        (
            candidate
            for candidate in steps
            if user_has_permission(
                actor,
                candidate.approver_permission,
                request.organization_id,
                request.project_id,
            )
        ),
        None,
    )
    if step is None:
        raise PermissionDenied("You do not have permission to decide the current approval step.")

    source = request.source_record
    if source is None:
        raise ValidationError("The financial record for this approval request no longer exists.")
    remaining_steps = request.steps.filter(status=ApprovalStep.Status.PENDING).exclude(pk=step.pk)
    source_transitioned = (
        decision != ApprovalDecision.Decision.APPROVED or not remaining_steps.exists()
    )
    if source_transitioned:
        _apply_source_decision(source, decision, actor, comment)
    elif decision != ApprovalDecision.Decision.APPROVED:
        _apply_source_decision(source, decision, actor, comment)

    ApprovalDecision.objects.create(
        step=step,
        decision=decision,
        reviewer=actor,
        comment=comment,
    )
    step.status = decision
    step.save(update_fields=("status",))

    if decision == ApprovalDecision.Decision.REJECTED:
        request.status = ApprovalRequest.Status.REJECTED
        request.completed_at = timezone.now()
    elif decision == ApprovalDecision.Decision.RETURNED:
        request.status = ApprovalRequest.Status.RETURNED
        request.completed_at = timezone.now()
    elif not remaining_steps.exists():
        request.status = ApprovalRequest.Status.APPROVED
        request.completed_at = timezone.now()
    else:
        next_level = (
            request.steps.filter(status=ApprovalStep.Status.PENDING)
            .order_by("approval_level")
            .values_list("approval_level", flat=True)
            .first()
        )
        request.current_level = next_level
        request.status = ApprovalRequest.Status.UNDER_REVIEW
    request.save(update_fields=("status", "current_level", "completed_at", "updated_at"))
    if source_transitioned:
        record_audit_event(
            actor=actor,
            action=AuditAction.APPROVAL,
            entity=source,
            summary=f"Recorded {decision} decision through the approval workflow.",
            organization_id=request.organization_id,
            project_id=request.project_id,
            metadata={"approval_request_id": str(request.pk)},
        )
    record_audit_event(
        actor=actor,
        action=AuditAction.APPROVAL,
        entity=request,
        summary=f"Recorded {decision} decision for financial approval request.",
        organization_id=request.organization_id,
        project_id=request.project_id,
        metadata={"decision": decision, "approval_level": step.approval_level},
    )
    return request


@transaction.atomic
def cancel_approval_request(approval_request, actor, comment=""):
    request = ApprovalRequest.objects.select_for_update().get(pk=approval_request.pk)
    if request.status not in ACTIVE_REQUEST_STATUSES:
        raise ValidationError("This approval request is no longer active.")
    if request.requested_by_id != actor.pk and not actor.is_superuser:
        raise PermissionDenied("Only the requester can cancel this approval request.")
    if request.steps.filter(decision__isnull=False).exists():
        raise ValidationError("An approval request cannot be cancelled after a decision.")

    source = request.source_record
    if source is None:
        raise ValidationError("The financial record for this approval request no longer exists.")
    if isinstance(source, ProjectBudget):
        source.status = ProjectBudget.Status.DRAFT
        source.save(update_fields=("status", "updated_at"))
    elif isinstance(source, BudgetRevision):
        source.status = BudgetRevision.Status.CANCELLED
        source.save(update_fields=("status",))
    elif isinstance(source, Expense):
        source.status = Expense.Status.DRAFT
        source.reviewed_by = None
        source.save(update_fields=("status", "reviewed_by", "updated_at"))
    elif isinstance(source, PaymentRequest):
        source.status = PaymentRequest.Status.DRAFT
        source.reviewed_by = None
        source.decision_note = ""
        source.save(update_fields=("status", "reviewed_by", "decision_note", "updated_at"))

    now = timezone.now()
    request.status = ApprovalRequest.Status.CANCELLED
    request.cancelled_by = actor
    request.cancellation_note = comment.strip()
    request.cancelled_at = now
    request.completed_at = now
    request.save(
        update_fields=(
            "status",
            "cancelled_by",
            "cancellation_note",
            "cancelled_at",
            "completed_at",
            "updated_at",
        )
    )
    record_audit_event(
        actor=actor,
        action=AuditAction.STATUS_CHANGE,
        entity=source,
        summary="Cancelled financial record approval request.",
        organization_id=request.organization_id,
        project_id=request.project_id,
        metadata={"approval_request_id": str(request.pk)},
    )
    record_audit_event(
        actor=actor,
        action=AuditAction.STATUS_CHANGE,
        entity=request,
        summary="Cancelled financial approval request.",
        organization_id=request.organization_id,
        project_id=request.project_id,
    )
    return request


def decide_source_record(source, actor, decision, comment=""):
    approval_request = active_request_for(source)
    if approval_request is None:
        raise ValidationError("This financial record has no active approval request.")
    return decide_approval_request(approval_request, actor, decision, comment)
