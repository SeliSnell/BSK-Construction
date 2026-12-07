from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.accounts.permissions import filter_projects_for_permission, user_has_permission
from apps.audit.models import AuditAction
from apps.audit.services import record_audit_event, record_model_change
from apps.projects.models import Project
from config.api.responses import api_response

from .models import Issue, Risk
from .serializers import EscalationInputSerializer, IssueSerializer, RiskSerializer


class IssueRiskPermission(BasePermission):
    message = "You do not have permission to access this issue or risk."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        action_name = getattr(view, "action", "list")
        if action_name == "list":
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=("issues-view", "issues-manage"),
            ).exists()

        permission_code = (
            "issues-manage"
            if action_name in {
                "create",
                "update",
                "partial_update",
                "destroy",
                "escalate",
            }
            else "issues-view"
        )
        if action_name == "create":
            project = Project.objects.filter(
                pk=request.data.get("project"),
                is_active=True,
            ).select_related("organization").first()
            return bool(
                project
                and user_has_permission(
                    request.user,
                    permission_code,
                    project.organization_id,
                    project.pk,
                )
            )

        record = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
        if record is None:
            return False
        if permission_code == "issues-view":
            return any(
                user_has_permission(
                    request.user,
                    code,
                    record.project.organization_id,
                    record.project_id,
                )
                for code in ("issues-view", "issues-manage")
            )
        return user_has_permission(
            request.user,
            permission_code,
            record.project.organization_id,
            record.project_id,
        )


class IssueRiskViewSet(viewsets.ModelViewSet):
    permission_classes = (IssueRiskPermission,)
    record_model = None
    serializer_class = None

    def get_queryset(self):
        queryset = self.record_model.objects.select_related(
            "project",
            "project__organization",
            "assigned_to",
            "reported_by",
            "resolved_by",
        )
        if self.request.user.is_superuser:
            allowed_projects = Project.objects.all()
        else:
            visible_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "issues-view",
            )
            managed_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "issues-manage",
            )
            allowed_projects = visible_projects.union(managed_projects)
        queryset = queryset.filter(project_id__in=allowed_projects.values("pk"))

        project_id = self.request.query_params.get("project")
        status_filter = self.request.query_params.get("status")
        category = self.request.query_params.get("category")
        assigned_to = self.request.query_params.get("assigned_to")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if category:
            queryset = queryset.filter(category=category)
        if assigned_to:
            queryset = queryset.filter(assigned_to_id=assigned_to)
        return self.filter_register_queryset(queryset)

    def filter_register_queryset(self, queryset):
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = serializer.save(reported_by=request.user)
        record_model_change(
            actor=request.user,
            entity=record,
            action=AuditAction.CREATE,
            organization_id=record.project.organization_id,
            project_id=record.project_id,
        )
        return api_response(
            self.get_serializer(record).data,
            message=f"{self.record_label} created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        record = self.get_object()
        serializer = self.get_serializer(record, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        save_kwargs = {}
        if "status" in serializer.validated_data:
            status_value = serializer.validated_data["status"]
            terminal_statuses = self.terminal_statuses
            save_kwargs["resolved_by"] = (
                request.user if status_value in terminal_statuses else None
            )
        record = serializer.save(**save_kwargs)
        record_model_change(
            actor=request.user,
            entity=record,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data),
            organization_id=record.project.organization_id,
            project_id=record.project_id,
        )
        return api_response(
            self.get_serializer(record).data,
            message=f"{self.record_label} updated.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        record = self.get_object()
        try:
            with transaction.atomic():
                record_model_change(
                    actor=request.user,
                    entity=record,
                    action=AuditAction.DELETE,
                    organization_id=record.project.organization_id,
                    project_id=record.project_id,
                )
                record.delete()
        except ProtectedError as error:
            raise ValidationError(
                {"corrective_actions": "Delete linked corrective actions before deleting this record."}
            ) from error
        return api_response(
            None,
            message=f"{self.record_label} deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=True, methods=("post",))
    def escalate(self, request, pk=None):
        record = self.get_object()
        if record.status in self.terminal_statuses:
            raise ValidationError(
                {"status": "A resolved or closed record cannot be escalated."}
            )
        if record.is_escalated:
            raise ValidationError(
                {"escalation": "This record has already been escalated."}
            )
        serializer = EscalationInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record.escalated_at = timezone.now()
        record.escalation_note = serializer.validated_data["reason"]
        record.save(update_fields=("escalated_at", "escalation_note", "updated_at"))
        record_audit_event(
            actor=request.user,
            action=AuditAction.STATUS_CHANGE,
            entity=record,
            summary=f"Escalated {self.record_label.lower()}.",
            organization_id=record.project.organization_id,
            project_id=record.project_id,
            metadata={"changed_fields": ["escalated_at", "escalation_note"]},
        )
        return api_response(
            self.get_serializer(record).data,
            message=f"{self.record_label} escalated.",
        )


class IssueViewSet(IssueRiskViewSet):
    serializer_class = IssueSerializer
    record_model = Issue
    record_label = "Issue"
    terminal_statuses = (Issue.Status.RESOLVED, Issue.Status.CLOSED)

    def filter_register_queryset(self, queryset):
        priority = self.request.query_params.get("priority")
        severity = self.request.query_params.get("severity")
        if priority:
            queryset = queryset.filter(priority=priority)
        if severity:
            queryset = queryset.filter(severity=severity)
        return queryset


class RiskViewSet(IssueRiskViewSet):
    serializer_class = RiskSerializer
    record_model = Risk
    record_label = "Risk"
    terminal_statuses = (Risk.Status.CLOSED,)

    def filter_register_queryset(self, queryset):
        likelihood = self.request.query_params.get("likelihood")
        impact = self.request.query_params.get("impact")
        if likelihood:
            queryset = queryset.filter(likelihood=likelihood)
        if impact:
            queryset = queryset.filter(impact=impact)
        return queryset
