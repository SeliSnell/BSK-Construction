from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.issues.models import Issue
from apps.issues.serializers import validate_project_assignment
from apps.projects.models import Project, Task, WorkPackage
from apps.site_operations.models import SiteObservation

from .models import CorrectiveAction, QualityInspection


class QualityInspectionSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    work_package = serializers.PrimaryKeyRelatedField(
        queryset=WorkPackage.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    task = serializers.PrimaryKeyRelatedField(
        queryset=Task.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    inspected_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = QualityInspection
        fields = (
            "id",
            "project",
            "work_package",
            "task",
            "inspection_type",
            "title",
            "inspection_date",
            "location",
            "scope",
            "findings",
            "outcome",
            "inspected_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "inspected_by", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        task = attrs.get("task", getattr(self.instance, "task", None))

        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "An inspection cannot be moved to another project."}
            )
        if work_package is not None and work_package.project_id != project.pk:
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the inspection project."}
            )
        if task is not None:
            if task.project_id != project.pk:
                raise serializers.ValidationError(
                    {"task": "Task must belong to the inspection project."}
                )
            if work_package is not None and task.work_package_id != work_package.pk:
                raise serializers.ValidationError(
                    {"task": "Task must belong to the selected work package."}
                )
        return attrs


class CorrectiveActionSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    issue = serializers.PrimaryKeyRelatedField(
        queryset=Issue.objects.all(),
        allow_null=True,
        required=False,
    )
    quality_inspection = serializers.PrimaryKeyRelatedField(
        queryset=QualityInspection.objects.all(),
        allow_null=True,
        required=False,
    )
    site_observation = serializers.PrimaryKeyRelatedField(
        queryset=SiteObservation.objects.all(),
        allow_null=True,
        required=False,
    )
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    reported_by = serializers.PrimaryKeyRelatedField(read_only=True)
    resolved_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = CorrectiveAction
        fields = (
            "id",
            "project",
            "issue",
            "quality_inspection",
            "site_observation",
            "title",
            "description",
            "assigned_to",
            "due_date",
            "status",
            "resolution_note",
            "resolved_by",
            "resolved_at",
            "reported_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "resolved_by",
            "resolved_at",
            "reported_by",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "A corrective action cannot be moved to another project."}
            )

        source_fields = ("issue", "quality_inspection", "site_observation")
        sources = {
            field: attrs.get(field, getattr(self.instance, field, None))
            for field in source_fields
        }
        selected_sources = {
            field: source
            for field, source in sources.items()
            if source is not None
        }
        if len(selected_sources) != 1:
            raise serializers.ValidationError(
                {"source": "Select exactly one issue, inspection, or site observation."}
            )
        for field, source in selected_sources.items():
            if self.instance is not None and source != getattr(self.instance, field):
                raise serializers.ValidationError(
                    {field: "A corrective action source cannot be changed."}
                )
            source_project_id = (
                source.report.project_id
                if field == "site_observation"
                else source.project_id
            )
            if source_project_id != project.pk:
                raise serializers.ValidationError(
                    {field: "The source record must belong to the action project."}
                )

        assigned_to = attrs.get(
            "assigned_to",
            getattr(self.instance, "assigned_to", None),
        )
        validate_project_assignment(project, assigned_to)

        status_value = attrs.get(
            "status",
            getattr(self.instance, "status", CorrectiveAction.Status.OPEN),
        )
        if (
            self.instance is None
            and status_value != CorrectiveAction.Status.OPEN
        ):
            raise serializers.ValidationError(
                {"status": "New corrective actions must start open."}
            )
        if self.instance is not None and "status" in attrs:
            allowed_transitions = {
                CorrectiveAction.Status.OPEN: {
                    CorrectiveAction.Status.IN_PROGRESS,
                    CorrectiveAction.Status.RESOLVED,
                },
                CorrectiveAction.Status.IN_PROGRESS: {
                    CorrectiveAction.Status.OPEN,
                    CorrectiveAction.Status.RESOLVED,
                },
                CorrectiveAction.Status.RESOLVED: {
                    CorrectiveAction.Status.IN_PROGRESS,
                },
            }
            if (
                status_value != self.instance.status
                and status_value
                not in allowed_transitions.get(self.instance.status, set())
            ):
                raise serializers.ValidationError(
                    {"status": "This corrective action status transition is not allowed."}
                )
            if (
                status_value == CorrectiveAction.Status.RESOLVED
                and self.instance.status != CorrectiveAction.Status.RESOLVED
                and not attrs.get("resolution_note", "").strip()
            ):
                raise serializers.ValidationError(
                    {"resolution_note": "A resolution note is required to resolve an action."}
                )
        resolution_note = attrs.get(
            "resolution_note",
            getattr(self.instance, "resolution_note", ""),
        )
        if (
            status_value == CorrectiveAction.Status.RESOLVED
            and not resolution_note.strip()
        ):
            raise serializers.ValidationError(
                {"resolution_note": "A resolution note is required to resolve an action."}
            )
        return attrs
