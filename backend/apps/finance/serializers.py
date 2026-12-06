from rest_framework import serializers

from apps.accounts.models import AccessPermission
from apps.projects.models import Project
from .models import (ApprovalDefinition, BudgetCategory, BudgetLine, BudgetRevision,
                     ContractorPayment, Expense, PaymentRequest, ProjectBudget)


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
