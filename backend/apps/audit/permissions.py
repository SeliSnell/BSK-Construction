from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.accounts.models import RoleAssignment

from .models import AuditLog


def user_can_view_audit(user) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    return RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code="audit-view",
    ).exists()


def filter_audit_logs_for_user(queryset: QuerySet[AuditLog], user):
    if not getattr(user, "is_authenticated", False):
        return queryset.none()
    if user.is_superuser:
        return queryset

    assignments = RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code="audit-view",
    )
    organization_scopes = assignments.filter(
        project_id__isnull=True,
    ).values("organization_id")
    project_scopes = assignments.filter(
        project_id__isnull=False,
        organization_id=OuterRef("organization_id"),
        project_id=OuterRef("project_id"),
    )
    return queryset.annotate(
        _has_audit_project_scope=Exists(project_scopes),
    ).filter(
        Q(organization_id__in=organization_scopes)
        | Q(_has_audit_project_scope=True)
    )
