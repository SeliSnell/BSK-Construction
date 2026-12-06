from rest_framework import serializers

from apps.accounts.models import AccessPermission
from apps.audit.models import AuditLog
from apps.projects.models import Project
from .approval_workflow import user_can_decide
from .models import (ApprovalDefinition, BudgetCategory, BudgetLine, BudgetRevision,
                     ApprovalDecision, ApprovalRequest, ApprovalStep, ContractorPayment,
                     Expense, PaymentRequest, ProjectBudget)


class BudgetCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetCategory
        fields = ("id", "organization", "code", "name", "description", "is_active", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class BudgetLineSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = BudgetLine
        fields = ("id", "budget", "category", "category_name", "description", "amount", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        budget = attrs.get("budget", getattr(self.instance, "budget", None))
        category = attrs.get("category", getattr(self.instance, "category", None))
        if budget and category and budget.project.organization_id != category.organization_id:
            raise serializers.ValidationError({"category": "Category must belong to the project's organization."})
        return attrs


class ProjectBudgetSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    lines = BudgetLineSerializer(many=True, read_only=True)

    class Meta:
        model = ProjectBudget
        fields = ("id", "project", "original_amount", "current_amount", "currency", "status", "notes", "lines", "created_by", "created_at", "updated_at")
        read_only_fields = ("id", "current_amount", "status", "created_by", "created_at", "updated_at")

    def validate(self, attrs):
        amount = attrs.get("original_amount", getattr(self.instance, "original_amount", 0))
        project = attrs.get("project", getattr(self.instance, "project", None))
        if project and project.approved_budget and amount != project.approved_budget:
            raise serializers.ValidationError({"original_amount": "Budget must match the project's approved budget."})
        return attrs


class BudgetRevisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetRevision
        fields = ("id", "budget", "previous_amount", "revised_amount", "reason", "status", "requested_by", "decided_by", "decision_note", "created_at", "decided_at")
        read_only_fields = fields


class BudgetRevisionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetRevision
        fields = ("budget", "revised_amount", "reason")

    def validate_reason(self, value):
        if not value.strip():
            raise serializers.ValidationError("A reason is required.")
        return value


class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expense
        fields = ("id", "project", "category", "description", "amount", "incurred_on", "reference", "status", "created_by", "reviewed_by", "created_at", "updated_at")
        read_only_fields = ("id", "status", "created_by", "reviewed_by", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        category = attrs.get("category", getattr(self.instance, "category", None))
        if project and category and project.organization_id != category.organization_id:
            raise serializers.ValidationError({"category": "Category must belong to the project's organization."})
        return attrs


class PaymentRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentRequest
        fields = ("id", "project", "category", "contract", "payee_name", "invoice_reference", "description", "amount", "requested_on", "due_date", "status", "requested_by", "reviewed_by", "decision_note", "created_at", "updated_at")
        read_only_fields = ("id", "status", "requested_by", "reviewed_by", "decision_note", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        category = attrs.get("category", getattr(self.instance, "category", None))
        contract = attrs.get("contract", getattr(self.instance, "contract", None))
        if project and category and project.organization_id != category.organization_id:
            raise serializers.ValidationError({"category": "Category must belong to the project's organization."})
        if contract and (project is None or contract.assignment.project_id != project.pk):
            raise serializers.ValidationError({"contract": "Contract must belong to the selected project."})
        return attrs


class ContractorPaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContractorPayment
        fields = ("id", "payment_request", "contract", "amount", "paid_on", "payment_reference", "notes", "recorded_by", "created_at")
        read_only_fields = ("id", "recorded_by", "created_at")

    def validate(self, attrs):
        request = attrs.get("payment_request")
        contract = attrs.get("contract")
        amount = attrs.get("amount")
        if request and request.status != PaymentRequest.Status.APPROVED:
            raise serializers.ValidationError({"payment_request": "Only an approved payment request can be paid."})
        if request and (not request.contract_id or request.contract_id != getattr(contract, "pk", None)):
            raise serializers.ValidationError({"contract": "Contract must match the approved contractor payment request."})
        if request and amount is not None and amount != request.amount:
            raise serializers.ValidationError({"amount": "Payment amount must match the approved request."})
        return attrs


class ApprovalDefinitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApprovalDefinition
        fields = ("id", "organization", "name", "record_type", "minimum_amount", "maximum_amount", "approver_permission", "approval_level", "is_active", "created_by", "created_at", "updated_at")
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def validate_approver_permission(self, value):
        if not AccessPermission.objects.filter(code=value).exists():
            raise serializers.ValidationError("Select an existing permission code for approvers.")
        return value


class ApprovalDecisionSerializer(serializers.ModelSerializer):
    approval_request = serializers.UUIDField(source="step.approval_request_id", read_only=True)
    approval_level = serializers.IntegerField(source="step.approval_level", read_only=True)
    definition_name = serializers.CharField(source="step.definition_name", read_only=True)
    reviewer_name = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalDecision
        fields = (
            "id", "approval_request", "approval_level", "definition_name",
            "decision", "reviewer", "reviewer_name", "comment", "decided_at",
        )
        read_only_fields = fields

    def get_reviewer_name(self, obj):
        return obj.reviewer.get_full_name() if obj.reviewer else ""


class ApprovalStepSerializer(serializers.ModelSerializer):
    decision = ApprovalDecisionSerializer(read_only=True)

    class Meta:
        model = ApprovalStep
        fields = (
            "id", "definition_name", "approval_level", "approver_permission",
            "status", "created_at", "decision",
        )
        read_only_fields = fields


class ApprovalRequestSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    source_label = serializers.SerializerMethodField()
    steps = ApprovalStepSerializer(many=True, read_only=True)
    requester_name = serializers.SerializerMethodField()
    can_decide = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalRequest
        fields = (
            "id", "organization", "project", "project_name", "record_type",
            "object_id", "source_label", "amount", "status", "current_level",
            "requested_by", "requester_name", "cancelled_by", "cancellation_note",
            "submitted_at", "completed_at", "cancelled_at",
            "steps", "can_decide", "can_cancel",
        )
        read_only_fields = fields

    def get_source_label(self, obj):
        source = obj.source_record
        if source is None:
            return ""
        if isinstance(source, ProjectBudget):
            return f"Project budget for {source.project.name}"
        if isinstance(source, BudgetRevision):
            return source.reason
        if isinstance(source, Expense):
            return source.description
        if isinstance(source, PaymentRequest):
            return f"{source.payee_name}: {source.description}"
        return str(source)

    def get_requester_name(self, obj):
        return obj.requested_by.get_full_name() if obj.requested_by else ""

    def get_can_decide(self, obj):
        request = self.context.get("request")
        return bool(
            request
            and request.user.is_authenticated
            and user_can_decide(request.user, obj)
        )

    def get_can_cancel(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        if obj.status not in (ApprovalRequest.Status.PENDING, ApprovalRequest.Status.UNDER_REVIEW):
            return False
        steps = list(obj.steps.all())
        has_decision = any(getattr(step, "decision", None) is not None for step in steps)
        return bool(
            steps
            and not has_decision
            and (request.user.is_superuser or obj.requested_by_id == request.user.pk)
        )


class ApprovalDecisionInputSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="")


class ProjectFinancialSummarySerializer(serializers.Serializer):
    project_id = serializers.UUIDField()
    project_code = serializers.CharField()
    project_name = serializers.CharField()
    currency = serializers.CharField()
    original_approved_budget = serializers.DecimalField(max_digits=20, decimal_places=2)
    approved_revision_count = serializers.IntegerField()
    approved_revision_adjustment = serializers.DecimalField(max_digits=20, decimal_places=2)
    current_approved_budget = serializers.DecimalField(max_digits=20, decimal_places=2)
    approved_expenses = serializers.DecimalField(max_digits=20, decimal_places=2)
    contractor_payments_recorded = serializers.DecimalField(max_digits=20, decimal_places=2)
    total_recorded_expenditure = serializers.DecimalField(max_digits=20, decimal_places=2)
    pending_payment_request_count = serializers.IntegerField()
    pending_payment_request_amount = serializers.DecimalField(max_digits=20, decimal_places=2)
    approved_unpaid_payment_request_count = serializers.IntegerField()
    approved_unpaid_payment_request_amount = serializers.DecimalField(max_digits=20, decimal_places=2)
    remaining_budget = serializers.DecimalField(max_digits=20, decimal_places=2)
    budget_utilization_percentage = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        allow_null=True,
    )


class FinancialAuditEventSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "created_at",
            "actor",
            "action",
            "entity_type",
            "entity_id",
            "organization_id",
            "project_id",
            "summary",
            "metadata",
        )
        read_only_fields = fields

    def get_actor(self, obj):
        return obj.actor_identifier or None
