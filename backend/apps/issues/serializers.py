from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import serializers

from apps.accounts.models import RoleAssignment
from apps.projects.models import Project

from .models import Issue, Risk


def validate_project_assignment(project, assigned_to):
    if assigned_to is None:
        return
    has_project_access = RoleAssignment.objects.filter(
        user=assigned_to,
        organization=project.organization,
        organization__is_active=True,
        role__is_active=True,
    ).filter(Q(project_id__isnull=True) | Q(project_id=project.pk)).exists()
    if not has_project_access:
        raise serializers.ValidationError(
            {"assigned_to": "Assignee must have an active role in the project organization or project."}
        )


class IssueSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    reported_by = serializers.PrimaryKeyRelatedField(read_only=True)
    resolved_by = serializers.PrimaryKeyRelatedField(read_only=True)
    is_escalated = serializers.BooleanField(read_only=True)

    class Meta:
        model = Issue
        fields = (
            "id", "project", "title", "description", "category", "priority",
            "severity", "status", "assigned_to", "due_date", "resolution_note",
            "resolved_by", "resolved_at", "is_escalated", "escalated_at",
            "escalation_note", "reported_by", "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "resolved_by", "resolved_at", "is_escalated", "escalated_at",
            "escalation_note", "reported_by", "created_at", "updated_at",
        )

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        assigned_to = attrs.get("assigned_to", getattr(self.instance, "assigned_to", None))
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "An issue cannot be moved to another project."}
            )
        if self.instance is None and attrs.get("status", Issue.Status.OPEN) != Issue.Status.OPEN:
            raise serializers.ValidationError(
                {"status": "New issues must start open."}
            )
        status_value = attrs.get("status", getattr(self.instance, "status", Issue.Status.OPEN))
        resolution_note = attrs.get(
            "resolution_note",
            getattr(self.instance, "resolution_note", ""),
        )
        if status_value in (Issue.Status.RESOLVED, Issue.Status.CLOSED) and not resolution_note.strip():
            raise serializers.ValidationError(
                {"resolution_note": "A resolution note is required to resolve or close an issue."}
            )
        validate_project_assignment(project, assigned_to)
        return attrs


class RiskSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    reported_by = serializers.PrimaryKeyRelatedField(read_only=True)
    resolved_by = serializers.PrimaryKeyRelatedField(read_only=True)
    is_escalated = serializers.BooleanField(read_only=True)
    risk_score = serializers.IntegerField(read_only=True)
    risk_level = serializers.CharField(read_only=True)

    class Meta:
        model = Risk
        fields = (
            "id", "project", "title", "description", "category", "likelihood",
            "impact", "risk_score", "risk_level", "status", "mitigation_plan",
            "assigned_to", "due_date", "resolution_note", "resolved_by",
            "resolved_at", "is_escalated", "escalated_at", "escalation_note",
            "reported_by", "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "risk_score", "risk_level", "resolved_by", "resolved_at",
            "is_escalated", "escalated_at", "escalation_note", "reported_by",
            "created_at", "updated_at",
        )

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        assigned_to = attrs.get("assigned_to", getattr(self.instance, "assigned_to", None))
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "A risk cannot be moved to another project."}
            )
        if self.instance is None and attrs.get("status", Risk.Status.IDENTIFIED) != Risk.Status.IDENTIFIED:
            raise serializers.ValidationError(
                {"status": "New risks must start identified."}
            )
        status_value = attrs.get("status", getattr(self.instance, "status", Risk.Status.IDENTIFIED))
        resolution_note = attrs.get(
            "resolution_note",
            getattr(self.instance, "resolution_note", ""),
        )
        if status_value == Risk.Status.CLOSED and not resolution_note.strip():
            raise serializers.ValidationError(
                {"resolution_note": "A resolution note is required to close a risk."}
            )
        validate_project_assignment(project, assigned_to)
        return attrs


class EscalationInputSerializer(serializers.Serializer):
    reason = serializers.CharField()

    def validate_reason(self, value):
        if not value.strip():
            raise serializers.ValidationError("An escalation reason is required.")
        return value.strip()
