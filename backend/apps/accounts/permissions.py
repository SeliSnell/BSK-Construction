from uuid import UUID

from django.db.models import Exists, OuterRef, Q, QuerySet
from rest_framework.permissions import BasePermission

from .models import RoleAssignment


def user_has_permission(
    user,
    permission_code: str,
    organization_id: UUID | str | None,
    project_id: UUID | str | None = None,
) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    if organization_id is None:
        return False

    assignments = RoleAssignment.objects.filter(
        user=user,
        organization_id=organization_id,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code=permission_code,
    )
    if project_id is None:
        assignments = assignments.filter(project_id__isnull=True)
    else:
        assignments = assignments.filter(
            Q(project_id__isnull=True) | Q(project_id=project_id)
        )
    return assignments.exists()


def filter_projects_for_permission(
    queryset: QuerySet,
    user,
    permission_code: str,
) -> QuerySet:
    """Restrict a project queryset to organization- or project-scoped grants."""
    if not getattr(user, "is_authenticated", False):
        return queryset.none()
    if user.is_superuser:
        return queryset

    assignments = RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code=permission_code,
    )
    organization_ids = assignments.filter(
        project_id__isnull=True,
    ).values("organization_id")
    project_assignments = assignments.filter(
        project_id__isnull=False,
        organization_id=OuterRef("organization_id"),
        project_id=OuterRef("pk"),
    )

    return (
        queryset.annotate(
            _has_project_permission=Exists(project_assignments),
        )
        .filter(
            Q(organization_id__in=organization_ids)
            | Q(_has_project_permission=True)
        )
        .distinct()
    )


class ScopedRolePermission(BasePermission):
    message = "You do not have permission to access this resource."

    def has_permission(self, request, view) -> bool:
        permission_code = getattr(view, "required_permission", None)
        if not permission_code:
            return False

        scope = getattr(view, "get_permission_scope", None)
        if callable(scope):
            organization_id, project_id = scope()
        else:
            view_kwargs = getattr(view, "kwargs", {})
            organization_id = getattr(view, "organization_id", None)
            if organization_id is None:
                organization_id = view_kwargs.get(
                    "organization_id",
                    view_kwargs.get("organization_pk"),
                )
            project_id = getattr(view, "project_id", None)
            if project_id is None:
                project_id = view_kwargs.get(
                    "project_id",
                    view_kwargs.get("project_pk"),
                )

        return user_has_permission(
            request.user,
            permission_code,
            organization_id=organization_id,
            project_id=project_id,
        )

    def has_object_permission(self, request, view, obj) -> bool:
        permission_code = getattr(view, "required_permission", None)
        if not permission_code:
            return False

        scope_resolver = getattr(view, "get_object_permission_scope", None)
        if callable(scope_resolver):
            organization_id, project_id = scope_resolver(obj)
        else:
            organization_id = getattr(obj, "organization_id", None)
            project_id = getattr(obj, "project_id", None)
            if organization_id is None:
                organization_id = getattr(obj, "pk", None)

        return user_has_permission(
            request.user,
            permission_code,
            organization_id=organization_id,
            project_id=project_id,
        )
