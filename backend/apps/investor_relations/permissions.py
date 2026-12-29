from django.db.models import Q
from rest_framework.permissions import BasePermission

from apps.accounts.permissions import user_has_permission
from apps.accounts.models import RoleAssignment

from .models import (
    InvestorRelationship,
    InvestorRelationshipGrant,
    InvestorUpdateApproverAssignment,
)


def has_scoped_approval_authority(
    user,
    organization_id,
    project_id,
    development_id,
):
    if user.is_superuser:
        return True
    assignments = RoleAssignment.objects.filter(
        user=user,
        organization_id=organization_id,
        organization__is_active=True,
        role__is_active=True,
    )
    if project_id:
        scope_matches = (
            (assignments.filter(project_id__isnull=True).exists())
            or assignments.filter(project_id=project_id).exists()
        )
    else:
        scope_matches = assignments.filter(project_id__isnull=True).exists()
    if not scope_matches:
        return False

    approval_assignments = InvestorUpdateApproverAssignment.objects.filter(
        user=user,
        organization_id=organization_id,
        is_active=True,
    )
    if project_id:
        approval_assignments = approval_assignments.filter(
            Q(project__isnull=True, development__isnull=True)
            | Q(project_id=project_id)
            | Q(development_id=development_id)
        )
    else:
        approval_assignments = approval_assignments.filter(
            Q(project__isnull=True, development__isnull=True)
            | Q(development_id=development_id)
        )
    return approval_assignments.exists()


def has_update_approval_authority(user, update):
    return has_scoped_approval_authority(
        user,
        update.organization_id,
        update.project_id,
        update.development_id,
    )


def has_milestone_approval_authority(user, milestone):
    project = milestone.project
    return has_scoped_approval_authority(
        user,
        project.organization_id,
        project.pk,
        project.development_phase.development_id,
    )


class InvestorContentManagementPermission(BasePermission):
    message = "You do not have permission to manage investor content configuration."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action = getattr(view, "action", None)
        permission_code = (
            "investor-relations-manage"
            if action in {"create", "update", "partial_update", "destroy"}
            else "investor-relations-view"
        )
        organization_id = (
            request.data.get("organization")
            or request.query_params.get("organization")
        )
        if organization_id:
            permitted = user_has_permission(
                request.user,
                permission_code,
                organization_id=organization_id,
            )
            if permission_code == "investor-relations-view":
                permitted = permitted or user_has_permission(
                    request.user,
                    "investor-relations-manage",
                    organization_id=organization_id,
                )
            return permitted
        role_permissions = (permission_code,)
        if permission_code == "investor-relations-view":
            role_permissions = (
                "investor-relations-view",
                "investor-relations-manage",
            )
        return RoleAssignment.objects.filter(
            user=request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=role_permissions,
            project_id__isnull=True,
        ).exists()

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        action = getattr(view, "action", None)
        permission_code = (
            "investor-relations-manage"
            if action in {"update", "partial_update", "destroy"}
            else "investor-relations-view"
        )
        organization_id = getattr(obj, "organization_id", None)
        if organization_id is None:
            organization_id = getattr(getattr(obj, "relationship", None), "organization_id", None)
        if organization_id is None:
            return False
        permitted = user_has_permission(
            request.user,
            permission_code,
            organization_id=organization_id,
        )
        if permission_code == "investor-relations-view":
            permitted = permitted or user_has_permission(
                request.user,
                "investor-relations-manage",
                organization_id=organization_id,
            )
        return permitted


class InvestorUpdatePermission(BasePermission):
    message = "You do not have permission to manage or approve this investor update."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action = getattr(view, "action", None)
        if action in {"review", "publish", "withdraw"}:
            return True
        is_draft_action = action in {"create", "update", "partial_update", "submit", "revise"}
        permission_codes = (
            ("investor-relations-manage", "investor-updates-draft")
            if is_draft_action
            else ("investor-relations-view",)
        )
        organization_id = (
            request.data.get("organization")
            or request.query_params.get("organization")
        )
        project_id = request.data.get("project")
        if organization_id:
            permitted = any(
                user_has_permission(
                    request.user,
                    code,
                    organization_id=organization_id,
                    project_id=project_id,
                )
                for code in permission_codes
            )
            if action in {"list", "retrieve"}:
                permitted = permitted or user_has_permission(
                    request.user,
                    "investor-relations-manage",
                    organization_id=organization_id,
                    project_id=project_id,
                )
            return permitted
        permitted = RoleAssignment.objects.filter(
            user=request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                ("investor-relations-view", "investor-relations-manage")
                if action in {"list", "retrieve"}
                else permission_codes
            ),
        ).exists()
        if action in {"list", "retrieve"}:
            permitted = permitted or InvestorUpdateApproverAssignment.objects.filter(
                user=request.user,
                is_active=True,
            ).exists()
        return permitted

    def has_object_permission(self, request, view, obj):
        action = getattr(view, "action", None)
        if request.user.is_superuser:
            return action not in {"review", "publish"} or obj.author_id != request.user.pk
        if action in {"review", "publish", "withdraw"}:
            return (
                has_update_approval_authority(request.user, obj)
                and (action not in {"review", "publish"} or obj.author_id != request.user.pk)
            )
        if action == "retrieve" and has_update_approval_authority(request.user, obj):
            return True
        is_draft_action = action in {"update", "partial_update", "submit", "revise"}
        permission_codes = (
            ("investor-relations-manage", "investor-updates-draft")
            if is_draft_action
            else ("investor-relations-view",)
        )
        if not any(
            user_has_permission(
                request.user,
                code,
                organization_id=obj.organization_id,
                project_id=obj.project_id,
            )
            for code in permission_codes
        ):
            return False
        if action in {"update", "partial_update", "submit"}:
            return obj.author_id == request.user.pk
        return True


class InvestorMilestoneDisclosurePermission(BasePermission):
    message = "You do not have permission to manage this investor milestone disclosure."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action = getattr(view, "action", None)
        if action in {"approve", "withdraw"}:
            return True
        if action == "create":
            from apps.projects.models import Milestone

            milestone = Milestone.objects.select_related("project").filter(
                pk=request.data.get("milestone"),
            ).first()
            if milestone is None:
                return False
            return any(
                user_has_permission(
                    request.user,
                    permission_code,
                    organization_id=milestone.project.organization_id,
                    project_id=milestone.project_id,
                )
                for permission_code in (
                    "planning-manage",
                    "investor-relations-manage",
                )
            )
        return True

    def has_object_permission(self, request, view, disclosure):
        if request.user.is_superuser:
            return True
        milestone = disclosure.milestone
        if view.action in {"approve", "withdraw"}:
            return has_milestone_approval_authority(request.user, milestone)
        return has_milestone_approval_authority(request.user, milestone) or any(
            user_has_permission(
                request.user,
                permission_code,
                organization_id=milestone.project.organization_id,
                project_id=milestone.project_id,
            )
            for permission_code in (
                "planning-view",
                "planning-manage",
                "investor-relations-view",
                "investor-relations-manage",
            )
        )


class InvestorDocumentDisclosurePermission(BasePermission):
    message = "You do not have permission to manage this investor document disclosure."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        action = getattr(view, "action", None)
        if action in {"approve", "withdraw"}:
            return True
        if action == "create":
            from apps.documents.models import DocumentVersion

            version = DocumentVersion.objects.select_related(
                "document__project",
            ).filter(pk=request.data.get("document_version")).first()
            if version is None:
                return False
            return any(
                user_has_permission(
                    request.user,
                    permission_code,
                    organization_id=version.document.project.organization_id,
                    project_id=version.document.project_id,
                )
                for permission_code in (
                    "documents-manage",
                    "investor-relations-manage",
                )
            )

        if action in {"list", "retrieve"}:
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=(
                    "documents-view",
                    "documents-manage",
                    "investor-relations-view",
                    "investor-relations-manage",
                ),
            ).exists() or InvestorUpdateApproverAssignment.objects.filter(
                user=request.user,
                is_active=True,
            ).exists()
        return False

    def has_object_permission(self, request, view, disclosure):
        if request.user.is_superuser:
            return True
        document = disclosure.document_version.document
        if view.action in {"approve", "withdraw"}:
            return has_scoped_approval_authority(
                request.user,
                document.project.organization_id,
                document.project_id,
                document.project.development_phase.development_id,
            )
        if disclosure.created_by_id == request.user.pk:
            return True
        return any(
            user_has_permission(
                request.user,
                permission_code,
                organization_id=document.project.organization_id,
                project_id=document.project_id,
            )
            for permission_code in (
                "documents-view",
                "documents-manage",
                "investor-relations-view",
                "investor-relations-manage",
            )
        )


class InvestorAccessPermission(BasePermission):
    message = "Investor access is not authorized for this resource."

    def has_permission(self, request, view):
        if not getattr(request.user, "is_authenticated", False):
            return False
        if request.user.is_superuser:
            return False

        from apps.accounts.models import RoleAssignment
        if RoleAssignment.objects.filter(
            user=request.user,
            organization__is_active=True,
            role__is_active=True,
        ).exists():
            return False

        from .models import InvestorRelationship
        relationship_id = getattr(view, "kwargs", {}).get("relationship_id")
        relationships = InvestorRelationship.objects.filter(
            account_user=request.user,
        )
        if relationship_id:
            relationships = relationships.filter(pk=relationship_id)
        return any(
            relationship.is_active_now()
            for relationship in relationships
        )


class InvestorRelationshipPermission(BasePermission):
    message = "You do not have permission to manage investor relationships."

    def has_permission(self, request, view):
        if request.user.is_superuser:
            return True
        is_manage_action = view.action in {
            "create",
            "update",
            "partial_update",
            "destroy",
            "revoke",
        }
        permission_code = "investor-relations-manage" if is_manage_action else "investor-relations-view"
        organization_id = view.request.query_params.get("organization")
        if view.action == "create":
            organization_id = request.data.get("organization")
            if organization_id is None and request.data.get("relationship"):
                from .models import InvestorRelationship

                organization_id = InvestorRelationship.objects.filter(
                    pk=request.data["relationship"],
                ).values_list("organization_id", flat=True).first()
        if is_manage_action and organization_id is None:
            grant_id = getattr(view, "kwargs", {}).get("pk")
            if getattr(view, "basename", None) == "investor-relationship-grant" and grant_id:
                grant = InvestorRelationshipGrant.objects.filter(pk=grant_id).select_related(
                    "relationship"
                ).first()
                organization_id = (
                    grant.relationship.organization_id if grant is not None else None
                )
            elif getattr(view, "basename", None) == "investor-relationship" and grant_id:
                relationship_id = getattr(view, "kwargs", {}).get("pk")
                if relationship_id:
                    organization_id = InvestorRelationship.objects.filter(
                        pk=relationship_id,
                    ).values_list("organization_id", flat=True).first()
        permitted = user_has_permission(
            request.user,
            permission_code,
            organization_id=organization_id,
        )
        if not is_manage_action:
            permitted = permitted or user_has_permission(
                request.user,
                "investor-relations-manage",
                organization_id=organization_id,
            )
        return permitted

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        is_manage_action = view.action in {"update", "partial_update", "destroy", "revoke"}
        permission_code = "investor-relations-manage" if is_manage_action else "investor-relations-view"
        organization_id = getattr(obj, "organization_id", None)
        if organization_id is None:
            organization_id = getattr(getattr(obj, "relationship", None), "organization_id", None)
        permitted = user_has_permission(
            request.user,
            permission_code,
            organization_id=organization_id,
        )
        if not is_manage_action:
            permitted = permitted or user_has_permission(
                request.user,
                "investor-relations-manage",
                organization_id=organization_id,
            )
        return permitted
