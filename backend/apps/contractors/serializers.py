from rest_framework import serializers

from apps.projects.models import ProjectContractor

from .models import Contract, ContractorProgressSubmission


class ContractSerializer(serializers.ModelSerializer):
    assignment = serializers.PrimaryKeyRelatedField(
        queryset=ProjectContractor.objects.select_related("project", "contractor"),
    )
    project_code = serializers.CharField(source="assignment.project.code", read_only=True)
    project_name = serializers.CharField(source="assignment.project.name", read_only=True)
    contractor_name = serializers.CharField(
        source="assignment.contractor.name",
        read_only=True,
    )

    class Meta:
        model = Contract
        fields = (
            "id",
            "assignment",
            "project_code",
            "project_name",
            "contractor_name",
            "contract_number",
            "contract_type",
            "description",
            "value",
            "start_date",
            "end_date",
            "status",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        start_date = attrs.get(
            "start_date",
            getattr(self.instance, "start_date", None),
        )
        end_date = attrs.get(
            "end_date",
            getattr(self.instance, "end_date", None),
        )
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                {"end_date": "End date cannot be before start date."}
            )
        value = attrs.get("value", getattr(self.instance, "value", None))
        if value is not None and value < 0:
            raise serializers.ValidationError(
                {"value": "Contract value cannot be negative."}
            )
        return attrs


class ContractorProgressSubmissionSerializer(serializers.ModelSerializer):
    contract = serializers.PrimaryKeyRelatedField(
        queryset=Contract.objects.select_related(
            "assignment__project",
            "assignment__contractor",
        ),
    )
    submitted_by = serializers.PrimaryKeyRelatedField(read_only=True)
    reviewed_by = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ContractorProgressSubmission
        fields = (
            "id",
            "contract",
            "period_start",
            "period_end",
            "completion_percent",
            "description",
            "created_by",
            "status",
            "submitted_by",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "reviewer_comment",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_by",
            "status",
            "submitted_by",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        period_start = attrs.get(
            "period_start",
            getattr(self.instance, "period_start", None),
        )
        period_end = attrs.get(
            "period_end",
            getattr(self.instance, "period_end", None),
        )
        if period_start and period_end and period_end < period_start:
            raise serializers.ValidationError(
                {"period_end": "Period end cannot be before period start."}
            )
        completion = attrs.get(
            "completion_percent",
            getattr(self.instance, "completion_percent", None),
        )
        if completion is not None and not (0 <= completion <= 100):
            raise serializers.ValidationError(
                {"completion_percent": "Completion must be between 0 and 100."}
            )
        return attrs
