from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import RoleAssignment

from .models import InvestorRelationship, InvestorRelationshipGrant


def is_investor_account(user):
    if not getattr(user, "is_authenticated", False) or user.is_superuser:
        return False
    if RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
    ).exists():
        return False
    return InvestorRelationship.objects.filter(account_user=user).exists()


def active_relationships_for_user(user, on_date=None):
    if not getattr(user, "is_authenticated", False) or user.is_superuser:
        return InvestorRelationship.objects.none()
    if RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
    ).exists():
        return InvestorRelationship.objects.none()

    today = on_date or timezone.localdate()
    return InvestorRelationship.objects.filter(
        account_user=user,
        status=InvestorRelationship.Status.ACTIVE,
        effective_from__lte=today,
    ).filter(
        Q(effective_until__isnull=True) | Q(effective_until__gte=today)
    )


def active_grants_for_user(user, category=None, on_date=None):
    relationships = active_relationships_for_user(user, on_date=on_date)
    today = on_date or timezone.localdate()
    queryset = InvestorRelationshipGrant.objects.filter(
        relationship__in=relationships,
        status=InvestorRelationshipGrant.Status.ACTIVE,
        effective_from__lte=today,
    ).filter(
        Q(effective_until__isnull=True) | Q(effective_until__gte=today)
    )
    if category:
        if category == InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES:
            return queryset.none()
        queryset = queryset.filter(content_category=category)
    else:
        queryset = queryset.exclude(
            content_category=InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES
        )
    return queryset


def investor_development_ids(user, category=None):
    relationships = active_relationships_for_user(user)
    if category:
        relationship_ids = active_grants_for_user(user, category=category).values(
            "relationship_id"
        )
        relationships = relationships.filter(pk__in=relationship_ids)

    development_ids = set(
        relationships.filter(
            scope=InvestorRelationship.Scope.DEVELOPMENT,
            development_id__isnull=False,
        ).values_list("development_id", flat=True)
    )
    return development_ids


def investor_project_ids(user, category=None):
    relationships = active_relationships_for_user(user)
    if category:
        relationship_ids = active_grants_for_user(user, category=category).values(
            "relationship_id"
        )
        relationships = relationships.filter(pk__in=relationship_ids)

    project_ids = set(
        relationships.filter(
            scope=InvestorRelationship.Scope.PROJECT,
            project_id__isnull=False,
        ).values_list("project_id", flat=True)
    )
    development_ids = set(
        relationships.filter(
            scope=InvestorRelationship.Scope.DEVELOPMENT,
            development_id__isnull=False,
        ).values_list("development_id", flat=True)
    )
    if development_ids:
        from apps.projects.models import Project
        project_ids.update(
            Project.objects.filter(
                development_phase__development_id__in=development_ids,
                is_active=True,
            ).values_list("pk", flat=True)
        )
    return project_ids


def investor_can_access_development(user, development_id, category=None):
    relationships = active_relationships_for_user(user)
    scoped = relationships.filter(
        Q(scope=InvestorRelationship.Scope.DEVELOPMENT, development_id=development_id)
    )
    if category:
        return active_grants_for_user(user, category=category).filter(
            relationship__in=scoped
        ).exists()
    return scoped.exists()


def investor_can_access_project(user, project_id, category=None):
    relationships = active_relationships_for_user(user)
    scoped = relationships.filter(
        Q(scope=InvestorRelationship.Scope.PROJECT, project_id=project_id)
    )
    if category:
        return active_grants_for_user(user, category=category).filter(
            relationship__in=scoped
        ).exists()
    return scoped.exists()
