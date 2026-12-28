from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from django.db import transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404

from apps.accounts.models import RoleAssignment
from apps.accounts.permissions import (
    ScopedRolePermission,
    filter_projects_for_permission,
    user_has_permission,
)
from apps.audit.models import AuditAction
from apps.audit.models import AuditLog
from apps.audit.services import record_model_change
from apps.audit.permissions import filter_audit_logs_for_user
from config.api.pagination import StandardResultsSetPagination
from config.api.responses import api_response
from .progress import calculate_task_progress, calculate_project_progress

from .models import (
    Development,
    DevelopmentPhase,
    Contractor,
    Milestone,
    ProjectContractor,
    ProjectTeamMember,
    Project,
    ProjectCategory,
    Site,
    Task,
    TaskDependency,
    WorkPackage,
)
from .serializers import (
    DevelopmentPhaseSerializer,
    DevelopmentSerializer,
    ContractorSerializer,
    ProjectContractorSerializer,
    ProjectTeamMemberSerializer,
    ProjectCategorySerializer,
    ProjectSerializer,
    SiteSerializer,
    MilestoneSerializer,
    TaskDependencySerializer,
    TaskSerializer,
    WorkPackageSerializer,
)


def _organization_user_options(organization_id):
    from django.contrib.auth import get_user_model

    users = (
        get_user_model()
        .objects.filter(
            is_active=True,
            role_assignments__organization_id=organization_id,
            role_assignments__organization__is_active=True,
            role_assignments__role__is_active=True,
        )
        .distinct()
        .order_by("first_name", "last_name", "username")
    )
    return [
        {
            "id": user.pk,
            "username": user.username,
            "full_name": f"{user.first_name} {user.last_name}".strip()
            or user.username,
        }
        for user in users
    ]


class ProjectHierarchyViewSetMixin:
    permission_classes = (ScopedRolePermission,)

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return "projects-manage"
        return "projects-view"

    @property
    def required_permission(self) -> str:
        return self.get_required_permission()

    def get_permission_scope(self):
        if self.action == "create":
            if isinstance(self, DevelopmentViewSet):
                organization_id = self.request.data.get("organization")
            elif isinstance(self, DevelopmentPhaseViewSet):
                development_id = self.request.data.get("development")
                development = Development.objects.filter(pk=development_id).first()
                organization_id = (
                    development.organization_id if development is not None else None
                )
            elif isinstance(self, SiteViewSet):
                project = Project.objects.filter(
                    pk=self.request.data.get("project")
                ).first()
                organization_id = project.organization_id if project else None
            else:
                organization_id = self.request.data.get("organization")

            if isinstance(self, SiteViewSet):
                project = Project.objects.filter(
                    pk=self.request.data.get("project")
                ).first()
                return (
                    (project.organization_id, project.pk)
                    if project is not None
                    else (None, None)
                )
            return organization_id, None

        if isinstance(self, SiteViewSet) and self.action == "list":
            project_id = (
                self.request.query_params.get("project")
            )
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
                if project is not None:
                    return project.organization_id, project.pk
            return self.request.query_params.get("organization"), None

        if self.action == "list":
            organization_id = self.request.query_params.get("organization")
            if organization_id is None and isinstance(self, DevelopmentPhaseViewSet):
                development_id = self.request.query_params.get("development")
                if development_id:
                    development = Development.objects.filter(pk=development_id).first()
                    if development is not None:
                        organization_id = development.organization_id
            return organization_id, None

        if getattr(self, "kwargs", {}).get("pk"):
            if isinstance(self, ProjectViewSet):
                project = Project.objects.filter(pk=self.kwargs["pk"]).first()
                if project is not None:
                    return project.organization_id, project.pk
            if isinstance(self, SiteViewSet):
                site = Site.objects.filter(pk=self.kwargs["pk"]).select_related(
                    "project"
                ).first()
                if site is not None:
                    return site.project.organization_id, site.project_id
            if isinstance(self, DevelopmentViewSet):
                development = Development.objects.filter(pk=self.kwargs["pk"]).first()
                if development is not None:
                    return development.organization_id, None
            if isinstance(self, DevelopmentPhaseViewSet):
                phase = DevelopmentPhase.objects.filter(
                    pk=self.kwargs["pk"]
                ).select_related("development").first()
                if phase is not None:
                    return phase.development.organization_id, None
            if isinstance(self, ProjectCategoryViewSet):
                category = ProjectCategory.objects.filter(
                    pk=self.kwargs["pk"]
                ).first()
                if category is not None:
                    return category.organization_id, None

        view_kwargs = getattr(self, "kwargs", {})
        organization_id = view_kwargs.get("organization_id")
        project_id = view_kwargs.get("project_id")
        return organization_id, project_id

    def get_object_permission_scope(self, obj):
        if isinstance(obj, Development):
            return obj.organization_id, None
        if isinstance(obj, DevelopmentPhase):
            return obj.development.organization_id, None
        if isinstance(obj, Project):
            return obj.organization_id, obj.pk
        if isinstance(obj, Site):
            return obj.project.organization_id, obj.project_id
        if isinstance(obj, ProjectCategory):
            return obj.organization_id, None
        if isinstance(obj, Task):
            return obj.project.organization_id, obj.project_id
        if isinstance(obj, TaskDependency):
            return (
                obj.predecessor.project.organization_id,
                obj.predecessor.project_id,
            )
        if isinstance(obj, Milestone):
            return obj.project.organization_id, obj.project_id
        if isinstance(obj, ProjectTeamMember):
            return obj.project.organization_id, obj.project_id
        if isinstance(obj, Contractor):
            return obj.organization_id, None
        if isinstance(obj, ProjectContractor):
            return obj.project.organization_id, obj.project_id
        if isinstance(obj, WorkPackage):
            return obj.project.organization_id, obj.project_id
        return getattr(obj, "organization_id", None), None

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(serializer.data, message="Hierarchy record.")

    def update(self, request: Request, *args, **kwargs) -> Response:
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(
            serializer.data,
            message="Hierarchy record updated.",
        )

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        try:
            with transaction.atomic():
                self.perform_destroy(instance)
        except ProtectedError:
            return api_response(
                None,
                message=(
                    "This record cannot be deleted because it is still "
                    "referenced by other records. Deactivate it or remove "
                    "dependent records first."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return api_response(
            None,
            message="Hierarchy record deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class DevelopmentViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = DevelopmentSerializer

    def get_queryset(self):
        queryset = Development.objects.select_related("organization").prefetch_related(
            "phases"
        )
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        organization_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="projects-view",
            project_id__isnull=True,
        ).values("organization_id")
        return queryset.filter(organization_id__in=organization_ids).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        development = serializer.save()
        record_model_change(
            actor=request.user,
            entity=development,
            action=AuditAction.CREATE,
        )
        return api_response(
            serializer.data,
            message="Development created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        development = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=development,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
        )
        instance.delete()

class DevelopmentPhaseViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = DevelopmentPhaseSerializer

    def get_queryset(self):
        queryset = DevelopmentPhase.objects.select_related(
            "development",
            "development__organization",
        )
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(
                development__organization_id=organization_id,
            )
        development_id = self.request.query_params.get("development")
        if development_id:
            queryset = queryset.filter(development_id=development_id)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        organization_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="projects-view",
            project_id__isnull=True,
        ).values("organization_id")
        return queryset.filter(
            development__organization_id__in=organization_ids,
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phase = serializer.save()
        record_model_change(
            actor=request.user,
            entity=phase,
            action=AuditAction.CREATE,
            organization_id=phase.development.organization_id,
        )
        return api_response(
            serializer.data,
            message="Development phase created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        phase = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=phase,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=phase.development.organization_id,
        )

    def perform_destroy(self, instance):
        organization_id = instance.development.organization_id
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=organization_id,
        )
        instance.delete()


class ProjectCategoryViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = ProjectCategorySerializer

    def get_queryset(self):
        queryset = ProjectCategory.objects.select_related("organization")
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        organization_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="projects-view",
            project_id__isnull=True,
        ).values("organization_id")
        return queryset.filter(organization_id__in=organization_ids).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        record_model_change(
            actor=request.user,
            entity=category,
            action=AuditAction.CREATE,
        )
        return api_response(
            serializer.data,
            message="Project category created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        category = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=category,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
        )
        instance.delete()


class SitePermission(ScopedRolePermission):
    """Allow a scoped site list while keeping its queryset project-filtered."""

    def has_permission(self, request, view) -> bool:
        if getattr(view, "action", None) != "list":
            return super().has_permission(request, view)
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        assignments = RoleAssignment.objects.filter(
            user=request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="projects-view",
        )
        organization_id = request.query_params.get("organization")
        if organization_id:
            assignments = assignments.filter(organization_id=organization_id)
        project_id = request.query_params.get("project")
        if project_id:
            assignments = assignments.filter(
                Q(project_id__isnull=True) | Q(project_id=project_id)
            )
        return assignments.exists()


class SiteViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = SiteSerializer
    permission_classes = (SitePermission,)

    def get_queryset(self):
        queryset = Site.objects.select_related(
            "project",
            "project__organization",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(project__organization_id=organization_id)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        return queryset.filter(
            project__in=filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "projects-view",
            ).values("pk")
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        site = serializer.save()
        record_model_change(
            actor=request.user,
            entity=site,
            action=AuditAction.CREATE,
            organization_id=site.project.organization_id,
            project_id=site.project_id,
        )
        return api_response(
            serializer.data,
            message="Site created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        site = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=site,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=site.project.organization_id,
            project_id=site.project_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class WorkPackageViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = WorkPackageSerializer

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy", "assignee_options"}:
            return "planning-manage"
        return "planning-view"

    def get_permission_scope(self):
        if self.action == "create":
            project_id = self.request.data.get("project")
            project = Project.objects.filter(pk=project_id).first()
            if project is None:
                return None, None
            return project.organization_id, project.pk
        if self.action in {"list", "assignee_options"}:
            project_id = self.request.query_params.get("project")
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
                if project is not None:
                    return project.organization_id, project.pk
            organization_id = self.request.query_params.get("organization")
            return organization_id, None
        if getattr(self, "kwargs", {}).get("pk"):
            work_package = WorkPackage.objects.filter(
                pk=self.kwargs["pk"]
            ).select_related("project").first()
            if work_package is not None:
                return (
                    work_package.project.organization_id,
                    work_package.project_id,
                )
        return super().get_permission_scope()

    def get_queryset(self):
        queryset = WorkPackage.objects.select_related(
            "project",
            "project__organization",
            "parent",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="planning-view",
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_package = serializer.save()
        record_model_change(
            actor=request.user,
            entity=work_package,
            action=AuditAction.CREATE,
            organization_id=work_package.project.organization_id,
            project_id=work_package.project_id,
        )
        return api_response(
            serializer.data,
            message="Work package created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        work_package = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=work_package,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=work_package.project.organization_id,
            project_id=work_package.project_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class TaskViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = TaskSerializer

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy", "assignee_options"}:
            return "planning-manage"
        return "planning-view"

    def get_permission_scope(self):
        if self.action == "create":
            project_id = self.request.data.get("project")
            project = Project.objects.filter(pk=project_id).first()
            if project is None:
                return None, None
            return project.organization_id, project.pk
        if self.action in {"list", "assignee_options"}:
            project_id = self.request.query_params.get("project")
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
                if project is not None:
                    return project.organization_id, project.pk
        if getattr(self, "kwargs", {}).get("pk"):
            task = Task.objects.filter(pk=self.kwargs["pk"]).select_related(
                "project"
            ).first()
            if task is not None:
                return task.project.organization_id, task.project_id
        return super().get_permission_scope()

    def get_queryset(self):
        queryset = Task.objects.select_related(
            "project",
            "work_package",
            "assigned_to",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        work_package_id = self.request.query_params.get("work_package")
        if work_package_id:
            queryset = queryset.filter(work_package_id=work_package_id)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        priority = self.request.query_params.get("priority")
        if priority:
            queryset = queryset.filter(priority=priority)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="planning-view",
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = serializer.save()
        record_model_change(
            actor=request.user,
            entity=task,
            action=AuditAction.CREATE,
            organization_id=task.project.organization_id,
            project_id=task.project_id,
        )
        return api_response(
            serializer.data,
            message="Task created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        task = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=task,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=task.project.organization_id,
            project_id=task.project_id,
        )

    @action(detail=False, methods=["get"], url_path="assignee-options")
    def assignee_options(self, request: Request) -> Response:
        project_id = request.query_params.get("project")
        if not project_id:
            return api_response([], message="Project is required.")
        project = Project.objects.filter(pk=project_id, is_active=True).first()
        if project is None:
            return api_response([], message="Project not found.")
        return api_response(
            _organization_user_options(project.organization_id),
            message="Eligible task assignees.",
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class TaskDependencyViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = TaskDependencySerializer

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return "planning-manage"
        return "planning-view"

    def get_permission_scope(self):
        if self.action == "create":
            predecessor_id = self.request.data.get("predecessor")
            predecessor = Task.objects.filter(
                pk=predecessor_id
            ).select_related("project").first()
            if predecessor is None:
                return None, None
            return predecessor.project.organization_id, predecessor.project_id
        if self.action == "list":
            project_id = self.request.query_params.get("project")
            project = Project.objects.filter(pk=project_id).first()
            if project is not None:
                return project.organization_id, project.pk
        if getattr(self, "kwargs", {}).get("pk"):
            dependency = TaskDependency.objects.filter(
                pk=self.kwargs["pk"]
            ).select_related("predecessor__project").first()
            if dependency is not None:
                return (
                    dependency.predecessor.project.organization_id,
                    dependency.predecessor.project_id,
                )
        return super().get_permission_scope()

    def get_queryset(self):
        queryset = TaskDependency.objects.select_related(
            "predecessor",
            "successor",
            "predecessor__project",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(predecessor__project_id=project_id)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="planning-view",
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(predecessor__project__organization_id__in=organization_ids)
            | Q(predecessor__project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dependency = serializer.save()
        record_model_change(
            actor=request.user,
            entity=dependency,
            action=AuditAction.CREATE,
            organization_id=dependency.predecessor.project.organization_id,
            project_id=dependency.predecessor.project_id,
        )
        return api_response(
            serializer.data,
            message="Task dependency created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.predecessor.project.organization_id,
            project_id=instance.predecessor.project_id,
        )
        instance.delete()

    def perform_update(self, serializer):
        dependency = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=dependency,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=dependency.predecessor.project.organization_id,
            project_id=dependency.predecessor.project_id,
        )


class MilestoneViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = MilestoneSerializer

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy", "assignee_options"}:
            return "planning-manage"
        return "planning-view"

    def get_permission_scope(self):
        if self.action == "create":
            project_id = self.request.data.get("project")
            project = Project.objects.filter(pk=project_id).first()
            if project is None:
                return None, None
            return project.organization_id, project.pk
        if self.action in {"list", "assignee_options"}:
            project_id = self.request.query_params.get("project")
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
                if project is not None:
                    return project.organization_id, project.pk
        if getattr(self, "kwargs", {}).get("pk"):
            milestone = Milestone.objects.filter(
                pk=self.kwargs["pk"]
            ).select_related("project").first()
            if milestone is not None:
                return milestone.project.organization_id, milestone.project_id
        return super().get_permission_scope()

    def get_queryset(self):
        queryset = Milestone.objects.select_related(
            "project",
            "work_package",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="planning-view",
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        milestone = serializer.save()
        record_model_change(
            actor=request.user,
            entity=milestone,
            action=AuditAction.CREATE,
            organization_id=milestone.project.organization_id,
            project_id=milestone.project_id,
        )
        return api_response(
            serializer.data,
            message="Milestone created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        milestone = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=milestone,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=milestone.project.organization_id,
            project_id=milestone.project_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class ProjectTeamMemberViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = ProjectTeamMemberSerializer

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return "workforce-manage"
        return "workforce-view"

    def get_permission_scope(self):
        if self.action == "create":
            project = Project.objects.filter(
                pk=self.request.data.get("project")
            ).first()
            if project is not None:
                return project.organization_id, project.pk
        if getattr(self, "kwargs", {}).get("pk"):
            member = ProjectTeamMember.objects.filter(
                pk=self.kwargs["pk"]
            ).select_related("project").first()
            if member is not None:
                return member.project.organization_id, member.project_id
        project_id = self.request.query_params.get("project")
        if project_id:
            project = Project.objects.filter(pk=project_id).first()
            if project is not None:
                return project.organization_id, project.pk
        return None, None

    def get_queryset(self):
        queryset = ProjectTeamMember.objects.select_related(
            "project",
            "user",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(user__username__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="workforce-view",
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = serializer.save()
        record_model_change(
            actor=request.user,
            entity=member,
            action=AuditAction.CREATE,
            organization_id=member.project.organization_id,
            project_id=member.project_id,
        )
        return api_response(
            serializer.data,
            message="Project team member assigned.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        member = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=member,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=member.project.organization_id,
            project_id=member.project_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class ContractorViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = ContractorSerializer

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return "contractors-manage"
        return "contractors-view"

    def get_permission_scope(self):
        if self.action == "create":
            organization_id = self.request.data.get("organization")
            return organization_id, None
        if getattr(self, "kwargs", {}).get("pk"):
            contractor = Contractor.objects.filter(
                pk=self.kwargs["pk"]
            ).first()
            if contractor is not None:
                return contractor.organization_id, None
        organization_id = self.request.query_params.get("organization")
        return organization_id, None

    def get_queryset(self):
        queryset = Contractor.objects.select_related("organization")
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        organization_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="contractors-view",
            project_id__isnull=True,
        ).values("organization_id")
        return queryset.filter(
            organization_id__in=organization_ids
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contractor = serializer.save()
        record_model_change(
            actor=request.user,
            entity=contractor,
            action=AuditAction.CREATE,
        )
        return api_response(
            serializer.data,
            message="Contractor created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        contractor = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=contractor,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
        )
        instance.delete()


class ProjectContractorViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = ProjectContractorSerializer

    def get_required_permission(self) -> str:
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return "contractors-manage"
        return "contractors-view"

    def get_permission_scope(self):
        if self.action == "create":
            project = Project.objects.filter(
                pk=self.request.data.get("project")
            ).first()
            if project is not None:
                return project.organization_id, project.pk
        if getattr(self, "kwargs", {}).get("pk"):
            assignment = ProjectContractor.objects.filter(
                pk=self.kwargs["pk"]
            ).select_related("project").first()
            if assignment is not None:
                return assignment.project.organization_id, assignment.project_id
        project_id = self.request.query_params.get("project")
        if project_id:
            project = Project.objects.filter(pk=project_id).first()
            if project is not None:
                return project.organization_id, project.pk
        return None, None

    def get_queryset(self):
        queryset = ProjectContractor.objects.select_related(
            "project",
            "contractor",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code="contractors-view",
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = serializer.save()
        record_model_change(
            actor=request.user,
            entity=assignment,
            action=AuditAction.CREATE,
            organization_id=assignment.project.organization_id,
            project_id=assignment.project_id,
        )
        return api_response(
            serializer.data,
            message="Contractor assigned to project.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        assignment = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=assignment,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=assignment.project.organization_id,
            project_id=assignment.project_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class ProjectViewSet(ProjectHierarchyViewSetMixin, viewsets.ModelViewSet):
    serializer_class = ProjectSerializer

    def get_permission_scope(self):
        if self.action == "manager_options":
            return self.request.query_params.get("organization"), None
        if self.action == "list":
            organization_id = self.request.query_params.get("organization")
            if organization_id and not user_has_permission(
                self.request.user,
                "projects-view",
                organization_id,
            ):
                project_id = RoleAssignment.objects.filter(
                    user=self.request.user,
                    organization_id=organization_id,
                    organization__is_active=True,
                    role__is_active=True,
                    role__permissions__code="projects-view",
                    project_id__isnull=False,
                ).values_list("project_id", flat=True).first()
                return organization_id, project_id
            return organization_id, None
        return super().get_permission_scope()

    def get_required_permission(self) -> str:
        if self.action == "schedule":
            return "planning-view"
        if self.action == "activity":
            return "audit-view"
        if self.action in {"create", "update", "partial_update", "destroy", "manager_options"}:
            return "projects-manage"
        return "projects-view"

    def get_queryset(self):
        queryset = Project.objects.select_related(
            "organization",
            "development_phase",
            "development_phase__development",
            "category",
            "project_manager",
        )
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        development_phase_id = self.request.query_params.get("development_phase")
        if development_phase_id:
            queryset = queryset.filter(
                development_phase_id=development_phase_id,
            )
        category_id = self.request.query_params.get("category")
        if category_id:
            queryset = queryset.filter(category_id=category_id)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        priority = self.request.query_params.get("priority")
        if priority:
            queryset = queryset.filter(priority=priority)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                name__icontains=search,
            ) | queryset.filter(code__icontains=search)
        permission_code = "projects-view"
        if getattr(self, "action", None) == "schedule":
            permission_code = "planning-view"
        elif getattr(self, "action", None) == "activity":
            permission_code = "audit-view"
        return filter_projects_for_permission(
            queryset,
            self.request.user,
            permission_code,
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = serializer.save()
        record_model_change(
            actor=request.user,
            entity=project,
            action=AuditAction.CREATE,
            organization_id=project.organization_id,
            project_id=project.pk,
        )
        return api_response(
            serializer.data,
            message="Project created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        project = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=project,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=project.organization_id,
            project_id=project.pk,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.organization_id,
            project_id=instance.pk,
        )
        instance.delete()

    @action(detail=False, methods=["get"], url_path="manager-options")
    def manager_options(self, request: Request) -> Response:
        organization_id = request.query_params.get("organization")
        if not organization_id:
            return api_response([], message="Organization is required.")
        return api_response(
            _organization_user_options(organization_id),
            message="Eligible project managers.",
        )

    @action(detail=True, methods=["get"], url_path="progress")
    def progress(self, request: Request, pk=None) -> Response:
        project = self.get_object()
        project_data = calculate_project_progress(project)
        milestones = project.milestones.filter(is_active=True)
        payload = {
            "project_id": str(project.pk),
            "project_status": project.status,
            "schedule_condition": project_data["schedule_condition"],
            "claimed_progress_percent": project_data["claimed_progress_percent"],
            "progress_percent": project_data["progress_percent"],       # compat alias
            "weighted_progress_percent": project_data["weighted_progress_percent"],
            "weights_configured": project_data["weights_configured"],
            "has_reviewed_evidence": project_data["has_reviewed_evidence"],
            "task_count": project_data["task_count"],
            "completed_task_count": project_data["completed_task_count"],
            "in_progress_task_count": project_data["in_progress_task_count"],
            "blocked_task_count": project_data["blocked_task_count"],
            "work_packages": project_data["work_packages"],
            "milestone_count": milestones.count(),
            "achieved_milestone_count": milestones.filter(
                status="achieved"
            ).count(),
        }
        return api_response(payload, message="Project progress.")

    @action(detail=True, methods=["get"], url_path="workspace")
    def workspace(self, request: Request, pk=None) -> Response:
        project = self.get_object()
        permission_codes = {
            "overview": "projects-view",
            "work_breakdown": "planning-view",
            "tasks": "planning-view",
            "schedule": "planning-view",
            "team": "projects-view",
            "documents": "documents-view",
            "activity": "audit-view",
        }
        modules = [
            {
                "key": key,
                "label": label,
                "enabled": getattr(request.user, "is_superuser", False)
                or user_has_permission(
                    request.user,
                    permission_code,
                    project.organization_id,
                    project.pk,
                ),
            }
            for key, permission_code, label in (
                ("overview", permission_codes["overview"], "Overview"),
                (
                    "work_breakdown",
                    permission_codes["work_breakdown"],
                    "Work breakdown",
                ),
                ("tasks", permission_codes["tasks"], "Tasks"),
                ("schedule", permission_codes["schedule"], "Schedule"),
                ("team", permission_codes["team"], "Team"),
                ("documents", permission_codes["documents"], "Documents"),
                ("activity", permission_codes["activity"], "Activity history"),
            )
        ]
        payload = {
            "project": ProjectSerializer(
                project,
                context={"request": request},
            ).data,
            "hierarchy": {
                "development": {
                    "id": str(project.development_phase.development.pk),
                    "name": project.development_phase.development.name,
                    "code": project.development_phase.development.code,
                },
                "development_phase": {
                    "id": str(project.development_phase.pk),
                    "name": project.development_phase.name,
                    "code": project.development_phase.code,
                    "sequence": project.development_phase.sequence,
                },
            },
            "modules": modules,
        }
        return api_response(payload, message="Project workspace.")

    @action(detail=True, methods=["get"], url_path="schedule")
    def schedule(self, request: Request, pk=None) -> Response:
        project = self.get_object()
        from .progress import schedule_condition_for_project
        work_packages = [
            {
                "id": str(item.pk),
                "name": item.name,
                "code": item.code,
                "status": item.status,
                "sequence": item.sequence,
                "start_date": item.start_date,
                "planned_completion_date": item.planned_completion_date,
                "parent_id": str(item.parent_id) if item.parent_id else None,
                "weight": str(item.weight) if item.weight is not None else None,
            }
            for item in project.work_packages.all()
        ]
        tasks = [
            {
                "id": str(item.pk),
                "work_package_id": str(item.work_package_id),
                "name": item.name,
                "code": item.code,
                "status": item.status,
                "priority": item.priority,
                "sequence": item.sequence,
                "start_date": item.start_date,
                "planned_completion_date": item.planned_completion_date,
                "actual_completion_date": item.actual_completion_date,
                "progress_percent": item.progress_percent,
                "progress_note": item.progress_note,
                "planned_quantity": str(item.planned_quantity) if item.planned_quantity is not None else None,
                "planned_unit": item.planned_unit,
            }
            for item in project.tasks.select_related("work_package")
        ]
        milestones = [
            {
                "id": str(item.pk),
                "work_package_id": (
                    str(item.work_package_id) if item.work_package_id else None
                ),
                "name": item.name,
                "code": item.code,
                "target_date": item.target_date,
                "achieved_date": item.achieved_date,
                "status": item.status,
            }
            for item in project.milestones.all()
        ]
        dependencies = [
            {
                "id": str(item.pk),
                "predecessor_id": str(item.predecessor_id),
                "successor_id": str(item.successor_id),
                "dependency_type": item.dependency_type,
                "lag_days": item.lag_days,
            }
            for item in TaskDependency.objects.filter(
                predecessor__project=project,
                successor__project=project,
            )
        ]
        payload = {
            "project_id": str(project.pk),
            "schedule_condition": schedule_condition_for_project(project),
            "work_packages": work_packages,
            "tasks": tasks,
            "milestones": milestones,
            "dependencies": dependencies,
        }
        return api_response(payload, message="Project schedule.")

    @action(detail=True, methods=["get"], url_path="activity")
    def activity(self, request: Request, pk=None) -> Response:
        project = get_object_or_404(Project, pk=pk)
        can_view = (
            getattr(request.user, "is_superuser", False)
            or user_has_permission(
                request.user,
                "audit-view",
                project.organization_id,
                project.pk,
            )
        )
        if not can_view:
            raise PermissionDenied("You do not have permission to view project activity.")

        queryset = AuditLog.objects.filter(project_id=project.pk)
        queryset = filter_audit_logs_for_user(queryset, request.user)

        action_filter = request.query_params.get("action")
        if action_filter:
            queryset = queryset.filter(action=action_filter)
        entity_type = request.query_params.get("entity_type")
        if entity_type:
            queryset = queryset.filter(entity_type__icontains=entity_type)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        results = [
            {
                "id": str(event.pk),
                "created_at": event.created_at,
                "actor": event.actor_identifier or None,
                "action": event.action,
                "entity_type": event.entity_type,
                "entity_id": event.entity_id,
                "organization_id": (
                    str(event.organization_id)
                    if event.organization_id
                    else None
                ),
                "project_id": (
                    str(event.project_id) if event.project_id else None
                ),
                "summary": event.summary,
                "metadata": event.metadata,
            }
            for event in page
        ]
        return paginator.get_paginated_response(results)
