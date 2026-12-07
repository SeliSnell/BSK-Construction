from django.db import transaction
from django.db.models.deletion import ProtectedError
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.accounts.permissions import filter_projects_for_permission, user_has_permission
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from apps.projects.models import Project
from config.api.responses import api_response

from .models import CorrectiveAction, QualityInspection
from .serializers import CorrectiveActionSerializer, QualityInspectionSerializer


class QualityPermission(BasePermission):
    message = "You do not have permission to access this quality record."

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
                role__permissions__code__in=("quality-view", "quality-manage"),
            ).exists()

        permission_code = (
            "quality-manage"
            if action_name in {"create", "update", "partial_update", "destroy"}
            else "quality-view"
        )
        if action_name == "create":
            project = Project.objects.filter(
                pk=request.data.get("project"),
                is_active=True,
            ).first()
            return bool(
                project
                and user_has_permission(
                    request.user,
                    permission_code,
                    project.organization_id,
                    project.pk,
                )
            )

        inspection = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
        if inspection is None:
            return False
        if permission_code == "quality-view":
            return any(
                user_has_permission(
                    request.user,
                    code,
                    inspection.project.organization_id,
                    inspection.project_id,
                )
                for code in ("quality-view", "quality-manage")
            )
        return user_has_permission(
            request.user,
            permission_code,
            inspection.project.organization_id,
            inspection.project_id,
        )


class QualityInspectionViewSet(viewsets.ModelViewSet):
    serializer_class = QualityInspectionSerializer
    permission_classes = (QualityPermission,)

    def get_queryset(self):
        queryset = QualityInspection.objects.select_related(
            "project",
            "project__organization",
            "work_package",
            "task",
            "inspected_by",
        )
        if self.request.user.is_superuser:
            allowed_projects = Project.objects.all()
        else:
            visible_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "quality-view",
            )
            managed_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "quality-manage",
            )
            allowed_projects = visible_projects.union(managed_projects)
        queryset = queryset.filter(project_id__in=allowed_projects.values("pk"))

        project_id = self.request.query_params.get("project")
        inspection_type = self.request.query_params.get("inspection_type")
        outcome = self.request.query_params.get("outcome")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        if inspection_type:
            queryset = queryset.filter(inspection_type=inspection_type)
        if outcome:
            queryset = queryset.filter(outcome=outcome)
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        inspection = serializer.save(inspected_by=request.user)
        record_model_change(
            actor=request.user,
            entity=inspection,
            action=AuditAction.CREATE,
            organization_id=inspection.project.organization_id,
            project_id=inspection.project_id,
        )
        return api_response(
            self.get_serializer(inspection).data,
            message="Quality or safety inspection created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        inspection = self.get_object()
        serializer = self.get_serializer(
            inspection,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        inspection = serializer.save()
        record_model_change(
            actor=request.user,
            entity=inspection,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data),
            organization_id=inspection.project.organization_id,
            project_id=inspection.project_id,
        )
        return api_response(
            self.get_serializer(inspection).data,
            message="Quality or safety inspection updated.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        inspection = self.get_object()
        try:
            with transaction.atomic():
                record_model_change(
                    actor=request.user,
                    entity=inspection,
                    action=AuditAction.DELETE,
                    organization_id=inspection.project.organization_id,
                    project_id=inspection.project_id,
                )
                inspection.delete()
        except ProtectedError as error:
            raise ValidationError(
                {"corrective_actions": "Delete linked corrective actions before deleting this inspection."}
            ) from error
        return api_response(
            None,
            message="Quality or safety inspection deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class CorrectiveActionViewSet(viewsets.ModelViewSet):
    serializer_class = CorrectiveActionSerializer
    permission_classes = (QualityPermission,)

    def get_queryset(self):
        queryset = CorrectiveAction.objects.select_related(
            "project",
            "project__organization",
            "issue",
            "quality_inspection",
            "site_observation__report",
            "assigned_to",
            "resolved_by",
            "reported_by",
        )
        if self.request.user.is_superuser:
            allowed_projects = Project.objects.all()
        else:
            visible_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "quality-view",
            )
            managed_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "quality-manage",
            )
            allowed_projects = visible_projects.union(managed_projects)
        queryset = queryset.filter(project_id__in=allowed_projects.values("pk"))

        project_id = self.request.query_params.get("project")
        status_filter = self.request.query_params.get("status")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action_record = serializer.save(reported_by=request.user)
        record_model_change(
            actor=request.user,
            entity=action_record,
            action=AuditAction.CREATE,
            organization_id=action_record.project.organization_id,
            project_id=action_record.project_id,
        )
        return api_response(
            self.get_serializer(action_record).data,
            message="Corrective action created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        action_record = self.get_object()
        serializer = self.get_serializer(
            action_record,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        save_kwargs = {}
        if (
            "status" in serializer.validated_data
            and serializer.validated_data["status"] != action_record.status
        ):
            save_kwargs["resolved_by"] = (
                request.user
                if serializer.validated_data["status"] == CorrectiveAction.Status.RESOLVED
                else None
            )
        action_record = serializer.save(**save_kwargs)
        record_model_change(
            actor=request.user,
            entity=action_record,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data),
            organization_id=action_record.project.organization_id,
            project_id=action_record.project_id,
        )
        return api_response(
            self.get_serializer(action_record).data,
            message="Corrective action updated.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        action_record = self.get_object()
        record_model_change(
            actor=request.user,
            entity=action_record,
            action=AuditAction.DELETE,
            organization_id=action_record.project.organization_id,
            project_id=action_record.project_id,
        )
        action_record.delete()
        return api_response(
            None,
            message="Corrective action deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )
