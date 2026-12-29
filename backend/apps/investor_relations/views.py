from django.utils import timezone
import csv
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.views import APIView
from rest_framework.request import Request
from rest_framework.response import Response

from apps.audit.models import AuditAction
from apps.audit.services import record_audit_event, record_model_change
from apps.projects.models import Development, Project
from apps.documents.models import Document
from config.api.responses import api_response

from .models import (
    InvestorAudienceGroup,
    InvestorDocumentDisclosure,
    InvestorMilestoneDisclosure,
    InvestorRelationship,
    InvestorRelationshipGrant,
    InvestorUpdate,
    InvestorUpdateApproverAssignment,
    InvestorUpdateNotification,
)
from .permissions import InvestorRelationshipPermission
from .permissions import (
    InvestorAccessPermission,
    InvestorContentManagementPermission,
    InvestorDocumentDisclosurePermission,
    InvestorMilestoneDisclosurePermission,
    InvestorUpdatePermission,
    has_update_approval_authority,
)
from .access import active_grants_for_user, active_relationships_for_user
from .access import investor_development_ids, investor_project_ids
from .serializers import (
    InvestorAccountCreateSerializer,
    InvestorAccountSerializer,
    InvestorAudienceGroupSerializer,
    InvestorDocumentDisclosureSerializer,
    InvestorPublishedUpdateSerializer,
    InvestorMilestoneDisclosureSerializer,
    InvestorRelationshipGrantSerializer,
    InvestorRelationshipSerializer,
    InvestorUpdateApproverAssignmentSerializer,
    InvestorUpdateNotificationSerializer,
    InvestorUpdateSerializer,
)
from .services import (
    approve_document_disclosure,
    approve_milestone_disclosure,
    milestone_disclosure_is_current,
    publish_update,
    resolve_update_audience,
    verified_progress_for_project,
    resolve_document_audience,
    withdraw_document_disclosure,
    withdraw_milestone_disclosure,
    withdraw_update,
)


class InvestorRelationshipViewSet(viewsets.ModelViewSet):
    serializer_class = InvestorRelationshipSerializer
    permission_classes = (InvestorRelationshipPermission,)
    http_method_names = ("get", "post", "patch", "put", "head", "options")

    def get_queryset(self):
        queryset = InvestorRelationship.objects.select_related(
            "organization",
            "account_user",
            "account_organization",
            "development",
            "project",
        )
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        if self.request.user.is_superuser:
            return queryset
        if self.action in {"list", "retrieve"}:
            from apps.accounts.models import RoleAssignment
            organization_ids = RoleAssignment.objects.filter(
                user=self.request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=(
                    "investor-relations-view",
                    "investor-relations-manage",
                ),
                project_id__isnull=True,
            ).values_list("organization_id", flat=True)
            return queryset.filter(organization_id__in=organization_ids)
        return queryset

    def perform_create(self, serializer):
        relationship = serializer.save(
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        record_model_change(
            actor=self.request.user,
            entity=relationship,
            action=AuditAction.CREATE,
            organization_id=relationship.organization_id,
            project_id=relationship.project_id,
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Investor relationship created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        relationship = serializer.save(updated_by=self.request.user)
        record_model_change(
            actor=self.request.user,
            entity=relationship,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=relationship.organization_id,
            project_id=relationship.project_id,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(
            serializer.data,
            message="Investor relationship updated.",
        )

    def perform_destroy(self, instance):
        raise ValidationError("Relationships must be suspended or revoked, not deleted.")

    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        relationship = self.get_object()
        relationship.status = InvestorRelationship.Status.REVOKED
        relationship.updated_by = request.user
        relationship.save(update_fields=("status", "updated_by", "updated_at"))
        record_model_change(
            actor=request.user,
            entity=relationship,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"],
            organization_id=relationship.organization_id,
            project_id=relationship.project_id,
        )
        return api_response(
            InvestorRelationshipSerializer(
                relationship,
                context={"request": request},
            ).data,
            message="Investor relationship revoked.",
        )


class InvestorRelationshipGrantViewSet(viewsets.ModelViewSet):
    serializer_class = InvestorRelationshipGrantSerializer
    permission_classes = (InvestorRelationshipPermission,)

    def get_queryset(self):
        queryset = InvestorRelationshipGrant.objects.select_related(
            "relationship",
            "granted_by",
            "revoked_by",
        )
        relationship_id = self.request.query_params.get("relationship")
        if relationship_id:
            queryset = queryset.filter(relationship_id=relationship_id)
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(relationship__organization_id=organization_id)
        if self.request.user.is_superuser:
            return queryset
        from apps.accounts.models import RoleAssignment
        organization_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "investor-relations-view",
                "investor-relations-manage",
            ),
            project_id__isnull=True,
        ).values_list("organization_id", flat=True)
        return queryset.filter(relationship__organization_id__in=organization_ids)

    def perform_create(self, serializer):
        grant = serializer.save(granted_by=self.request.user)
        record_model_change(
            actor=self.request.user,
            entity=grant,
            action=AuditAction.CREATE,
            organization_id=grant.relationship.organization_id,
            project_id=grant.relationship.project_id,
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Investor relationship grant created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        before_status = serializer.instance.status
        grant = serializer.save()
        changed_fields = list(serializer.validated_data.keys())
        if before_status != grant.status:
            if grant.status == grant.Status.REVOKED:
                grant.revoked_by = self.request.user
                grant.revoked_at = timezone.now()
                grant.save(update_fields=("revoked_by", "revoked_at", "updated_at"))
            else:
                grant.revoked_by = None
                grant.revoked_at = None
                grant.save(update_fields=("revoked_by", "revoked_at", "updated_at"))
        record_model_change(
            actor=self.request.user,
            entity=grant,
            action=(
                AuditAction.STATUS_CHANGE
                if "status" in changed_fields
                else AuditAction.UPDATE
            ),
            changed_fields=changed_fields,
            organization_id=grant.relationship.organization_id,
            project_id=grant.relationship.project_id,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(
            serializer.data,
            message="Investor relationship grant updated.",
        )

    def perform_destroy(self, instance):
        raise ValidationError("Content grants must be revoked, not deleted.")


class InvestorAccountManagementView(APIView):
    """List eligible zero-role accounts and provision new investor accounts."""

    def _has_org_permission(self, user, permission_codes, organization_id=None):
        if user.is_superuser:
            return True
        from uuid import UUID
        from apps.accounts.models import RoleAssignment

        qs = RoleAssignment.objects.filter(
            user=user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=permission_codes,
            project_id__isnull=True,
        )
        if organization_id:
            try:
                UUID(str(organization_id))
            except (TypeError, ValueError):
                return False
            qs = qs.filter(organization_id=organization_id)
        return qs.exists()

    def get(self, request: Request) -> Response:
        organization_id = request.query_params.get("organization") or None
        if not self._has_org_permission(
            request.user,
            ("investor-relations-view", "investor-relations-manage"),
            organization_id=organization_id,
        ):
            raise PermissionDenied(
                "You do not have permission to view investor accounts."
            )

        from django.contrib.auth import get_user_model
        from apps.accounts.models import RoleAssignment

        internal_user_ids = RoleAssignment.objects.filter(
            organization__is_active=True,
            role__is_active=True,
        ).values_list("user_id", flat=True)
        queryset = (
            get_user_model()
            .objects.filter(is_active=True, is_superuser=False, is_staff=False)
            .exclude(pk__in=internal_user_ids)
            .order_by("first_name", "last_name", "username")
        )
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )
        return api_response(
            InvestorAccountSerializer(queryset[:200], many=True).data,
            message="Eligible investor accounts.",
        )

    def post(self, request: Request) -> Response:
        organization_id = request.data.get("organization") or None
        if not organization_id or not self._has_org_permission(
            request.user,
            ("investor-relations-manage",),
            organization_id=organization_id,
        ):
            if not request.user.is_superuser:
                raise PermissionDenied(
                    "You do not have permission to register investor accounts."
                )

        serializer = InvestorAccountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = serializer.validated_data["organization_obj"]
        user = serializer.save()
        record_audit_event(
            actor=request.user,
            action=AuditAction.CREATE,
            entity=user,
            summary=f"Created investor account {user.username}.",
            organization_id=organization.pk,
            metadata={"purpose": "investor_account"},
        )
        return api_response(
            InvestorAccountSerializer(user).data,
            message="Investor account created. Link it to a relationship to grant access.",
            status_code=status.HTTP_201_CREATED,
        )


class InvestorAccessView(APIView):
    permission_classes = (InvestorAccessPermission,)

    def get(self, request: Request) -> Response:
        relationships = active_relationships_for_user(request.user)
        grants = active_grants_for_user(request.user)
        payload = {
            "relationships": [
                InvestorRelationshipSerializer(
                    relationship,
                    context={"request": request},
                ).data
                for relationship in relationships
            ],
            "grants": [
                InvestorRelationshipGrantSerializer(
                    grant,
                    context={"request": request},
                ).data
                for grant in grants
            ],
        }
        return api_response(payload, message="Authorized investor access.")


class InvestorDevelopmentListView(APIView):
    permission_classes = (InvestorAccessPermission,)

    def get(self, request: Request) -> Response:
        development_ids = investor_development_ids(request.user)
        developments = Development.objects.filter(
            pk__in=development_ids,
            is_active=True,
        ).order_by("name")
        payload = [
            {
                "id": str(development.pk),
                "name": development.name,
                "code": development.code,
                "description": development.description,
                "location": development.location,
            }
            for development in developments
        ]
        return api_response(payload, message="Authorized developments.")


class InvestorProjectListView(APIView):
    permission_classes = (InvestorAccessPermission,)

    def get(self, request: Request) -> Response:
        project_ids = investor_project_ids(request.user)
        projects = Project.objects.filter(
            pk__in=project_ids,
            is_active=True,
        ).select_related("development_phase__development").order_by("name")
        payload = [
            {
                "id": str(project.pk),
                "name": project.name,
                "code": project.code,
                "description": project.description,
                "location": project.location,
                "status": project.status,
                "development": {
                    "id": str(project.development_phase.development.pk),
                    "name": project.development_phase.development.name,
                },
            }
            for project in projects
        ]
        return api_response(payload, message="Authorized projects.")


class InvestorProjectDetailView(APIView):
    permission_classes = (InvestorAccessPermission,)

    def get(self, request: Request, project_id=None) -> Response:
        if str(project_id) not in {
            str(pk) for pk in investor_project_ids(request.user)
        }:
            raise PermissionDenied("This project is outside your relationship scope.")
        project = Project.objects.filter(
            pk=project_id,
            is_active=True,
        ).select_related("development_phase__development").first()
        if project is None:
            raise NotFound("Project not found.")

        milestone_granted = active_grants_for_user(
            request.user,
            category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        ).filter(
            relationship__scope=InvestorRelationship.Scope.PROJECT,
            relationship__project_id=project.pk,
        ).exists() or active_grants_for_user(
            request.user,
            category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        ).filter(
            relationship__scope=InvestorRelationship.Scope.DEVELOPMENT,
            relationship__development_id=project.development_phase.development_id,
        ).exists()

        disclosures = InvestorMilestoneDisclosure.objects.filter(
            milestone__project=project,
            status=InvestorMilestoneDisclosure.Status.PUBLISHED,
        ).select_related("milestone", "milestone__work_package").order_by(
            "milestone__target_date",
            "milestone__name",
        )
        milestones = [
            {
                "id": str(disclosure.milestone_id),
                "name": disclosure.approved_name,
                "target_date": disclosure.approved_target_date.isoformat(),
                "achieved_date": disclosure.approved_achieved_date.isoformat(),
                "status": "achieved",
            }
            for disclosure in disclosures
            if milestone_granted and milestone_disclosure_is_current(disclosure)
        ]
        payload = {
            "id": str(project.pk),
            "name": project.name,
            "code": project.code,
            "description": project.description,
            "location": project.location,
            "status": project.status,
            "development": {
                "id": str(project.development_phase.development.pk),
                "name": project.development_phase.development.name,
            },
            "milestone_access": milestone_granted,
            "milestones": milestones,
            "verified_progress": (
                verified_progress_for_project(project) if milestone_granted else []
            ),
        }
        response = api_response(payload, message="Authorized project detail.")
        response["Cache-Control"] = "private, no-store"
        return response


class InvestorProjectMilestoneExportView(APIView):
    permission_classes = (InvestorAccessPermission,)

    def get(self, request: Request, project_id=None) -> Response:
        if str(project_id) not in {
            str(pk) for pk in investor_project_ids(request.user)
        }:
            raise PermissionDenied("This project is outside your relationship scope.")
        project = Project.objects.filter(
            pk=project_id,
            is_active=True,
        ).select_related("development_phase__development").first()
        if project is None:
            raise NotFound("Project not found.")

        milestone_granted = active_grants_for_user(
            request.user,
            category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        ).filter(
            relationship__scope=InvestorRelationship.Scope.PROJECT,
            relationship__project_id=project.pk,
        ).exists() or active_grants_for_user(
            request.user,
            category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        ).filter(
            relationship__scope=InvestorRelationship.Scope.DEVELOPMENT,
            relationship__development_id=project.development_phase.development_id,
        ).exists()
        if not milestone_granted:
            raise PermissionDenied("Milestone export is not authorized.")

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="project-{project.code}-milestones.csv"'
        )
        writer = csv.writer(response)
        writer.writerow(
            ["milestone", "target_date", "achieved_date", "status"]
        )
        disclosures = InvestorMilestoneDisclosure.objects.filter(
            milestone__project=project,
            status=InvestorMilestoneDisclosure.Status.PUBLISHED,
        ).select_related("milestone").order_by("milestone__target_date", "milestone__name")
        for disclosure in disclosures:
            if not milestone_disclosure_is_current(disclosure):
                continue
            writer.writerow([
                disclosure.approved_name,
                disclosure.approved_target_date.isoformat(),
                disclosure.approved_achieved_date.isoformat(),
                "achieved",
            ])
        response["Cache-Control"] = "private, no-store"
        return response


class InvestorDocumentDisclosureViewSet(viewsets.ModelViewSet):
    serializer_class = InvestorDocumentDisclosureSerializer
    permission_classes = (InvestorDocumentDisclosurePermission,)
    http_method_names = ("get", "post", "head", "options")

    def get_queryset(self):
        queryset = InvestorDocumentDisclosure.objects.select_related(
            "document_version",
            "document_version__document",
            "document_version__document__project",
            "document_version__document__project__development_phase__development",
            "document_version__document__category",
            "created_by",
            "approved_by",
            "withdrawn_by",
        ).prefetch_related(
            "audience_relationships",
            "audience_groups",
            "published_recipients",
        )
        if self.request.user.is_superuser:
            return queryset

        from apps.accounts.models import RoleAssignment

        role_assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "documents-view",
                "documents-manage",
                "investor-relations-view",
                "investor-relations-manage",
            ),
        )
        organization_ids = role_assignments.filter(
            project_id__isnull=True,
        ).values_list("organization_id", flat=True)
        project_ids = role_assignments.filter(
            project_id__isnull=False,
        ).values_list("project_id", flat=True)
        approval_assignments = InvestorUpdateApproverAssignment.objects.filter(
            user=self.request.user,
            is_active=True,
        )
        approver_organization_ids = approval_assignments.filter(
            development__isnull=True,
            project__isnull=True,
        ).values_list("organization_id", flat=True)
        approver_development_ids = approval_assignments.filter(
            development__isnull=False,
        ).values_list("development_id", flat=True)
        approver_project_ids = approval_assignments.filter(
            project__isnull=False,
        ).values_list("project_id", flat=True)
        queryset = queryset.filter(
            Q(document_version__document__project__organization_id__in=organization_ids)
            | Q(document_version__document__project_id__in=project_ids)
            | Q(document_version__document__project__organization_id__in=approver_organization_ids)
            | Q(
                document_version__document__project__development_phase__development_id__in=
                approver_development_ids
            )
            | Q(document_version__document__project_id__in=approver_project_ids)
            | Q(created_by=self.request.user)
        ).distinct()
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(
                document_version__document__project_id=project_id,
            )
        return queryset

    def list(self, request, *args, **kwargs):
        permission = self.get_permissions()[0]
        disclosures = [
            disclosure
            for disclosure in self.get_queryset()
            if permission.has_object_permission(request, self, disclosure)
        ]
        serializer = self.get_serializer(disclosures, many=True)
        return api_response(
            serializer.data,
            message="Investor document disclosure requests.",
        )

    def retrieve(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_object())
        return api_response(
            serializer.data,
            message="Investor document disclosure request.",
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        version = serializer.validated_data["document_version"]
        if version.version_number != version.document.latest_version:
            raise ValidationError(
                {"document_version": "Only the latest document version can be requested."}
            )
        disclosure = serializer.save(created_by=request.user)
        resolve_document_audience(disclosure)
        document = version.document
        record_audit_event(
            actor=request.user,
            action=AuditAction.CREATE,
            entity=disclosure,
            summary="Requested investor disclosure for a project document.",
            organization_id=document.project.organization_id,
            project_id=document.project_id,
            metadata={
                "document_id": str(document.pk),
                "document_version_id": str(version.pk),
                "audience_relationship_ids": sorted(
                    str(item.pk)
                    for item in disclosure.audience_relationships.all()
                ),
            },
        )
        return api_response(
            self.get_serializer(disclosure).data,
            message="Document sent for investor disclosure approval.",
            status_code=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def approve(self, request, pk=None):
        disclosure = approve_document_disclosure(self.get_object(), request.user)
        return api_response(
            self.get_serializer(disclosure).data,
            message="Document approved for investor disclosure.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def withdraw(self, request, pk=None):
        disclosure = withdraw_document_disclosure(
            self.get_object(),
            request.user,
            str(request.data.get("reason", "")),
        )
        return api_response(
            self.get_serializer(disclosure).data,
            message="Document withdrawn from investor disclosure.",
        )


class InvestorMilestoneDisclosureViewSet(viewsets.ModelViewSet):
    serializer_class = InvestorMilestoneDisclosureSerializer
    permission_classes = (InvestorMilestoneDisclosurePermission,)
    http_method_names = ("get", "post", "head", "options")

    def get_queryset(self):
        queryset = InvestorMilestoneDisclosure.objects.select_related(
            "milestone",
            "milestone__project",
            "milestone__project__development_phase__development",
            "milestone__work_package",
            "created_by",
            "approved_by",
            "withdrawn_by",
        )
        if not self.request.user.is_superuser:
            from apps.accounts.models import RoleAssignment

            role_assignments = RoleAssignment.objects.filter(
                user=self.request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=(
                    "planning-view",
                    "planning-manage",
                    "investor-relations-view",
                    "investor-relations-manage",
                ),
            )
            organization_ids = role_assignments.filter(
                project_id__isnull=True,
            ).values_list("organization_id", flat=True)
            project_ids = role_assignments.filter(
                project_id__isnull=False,
            ).values_list("project_id", flat=True)
            approval_assignments = InvestorUpdateApproverAssignment.objects.filter(
                user=self.request.user,
                is_active=True,
            )
            approver_organization_ids = approval_assignments.filter(
                development__isnull=True,
                project__isnull=True,
            ).values_list("organization_id", flat=True)
            approver_development_ids = approval_assignments.filter(
                development__isnull=False,
            ).values_list("development_id", flat=True)
            approver_project_ids = approval_assignments.filter(
                project__isnull=False,
            ).values_list("project_id", flat=True)
            queryset = queryset.filter(
                Q(milestone__project__organization_id__in=organization_ids)
                | Q(milestone__project_id__in=project_ids)
                | Q(milestone__project__organization_id__in=approver_organization_ids)
                | Q(
                    milestone__project__development_phase__development_id__in=
                    approver_development_ids
                )
                | Q(milestone__project_id__in=approver_project_ids)
            ).distinct()
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(milestone__project_id=project_id)
        return queryset

    def list(self, request, *args, **kwargs):
        permission = self.get_permissions()[0]
        disclosures = [
            disclosure
            for disclosure in self.get_queryset()
            if permission.has_object_permission(request, self, disclosure)
        ]
        serializer = self.get_serializer(disclosures, many=True)
        return api_response(
            serializer.data,
            message="Investor milestone disclosure requests.",
        )

    def retrieve(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_object())
        return api_response(
            serializer.data,
            message="Investor milestone disclosure request.",
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        milestone = serializer.validated_data["milestone"]
        if InvestorMilestoneDisclosure.objects.filter(milestone=milestone).exists():
            raise ValidationError(
                {"milestone": "A disclosure request already exists for this milestone."}
            )
        disclosure = serializer.save(created_by=request.user)
        record_audit_event(
            actor=request.user,
            action=AuditAction.CREATE,
            entity=disclosure,
            summary="Requested investor disclosure for a project milestone.",
            organization_id=milestone.project.organization_id,
            project_id=milestone.project_id,
            metadata={"milestone_id": str(milestone.pk)},
        )
        return api_response(
            self.get_serializer(disclosure).data,
            message="Milestone submitted for investor disclosure approval.",
            status_code=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def approve(self, request, pk=None):
        disclosure = approve_milestone_disclosure(
            self.get_object(),
            request.user,
        )
        return api_response(
            self.get_serializer(disclosure).data,
            message="Milestone approved for investor disclosure.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def withdraw(self, request, pk=None):
        disclosure = withdraw_milestone_disclosure(
            self.get_object(),
            request.user,
            str(request.data.get("reason", "")),
        )
        return api_response(
            self.get_serializer(disclosure).data,
            message="Milestone withdrawn from investor disclosure.",
        )


class InvestorAudienceGroupViewSet(viewsets.ModelViewSet):
    serializer_class = InvestorAudienceGroupSerializer
    permission_classes = (InvestorContentManagementPermission,)
    http_method_names = ("get", "post", "patch", "put", "head", "options")

    def get_queryset(self):
        queryset = InvestorAudienceGroup.objects.prefetch_related("relationships")
        if self.request.user.is_superuser:
            return queryset
        from apps.accounts.models import RoleAssignment

        organization_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "investor-relations-view",
                "investor-relations-manage",
            ),
            project_id__isnull=True,
        ).values_list("organization_id", flat=True)
        return queryset.filter(organization_id__in=organization_ids)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = serializer.save(created_by=request.user)
        record_audit_event(
            actor=request.user,
            entity=group,
            action=AuditAction.CREATE,
            summary="Created investor audience group.",
            organization_id=group.organization_id,
            metadata={
                "relationship_ids": sorted(
                    str(pk)
                    for pk in group.relationships.values_list("pk", flat=True)
                ),
            },
        )
        return api_response(
            self.get_serializer(group).data,
            message="Investor audience group created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        group = self.get_object()
        previous_relationship_ids = set(
            group.relationships.values_list("pk", flat=True)
        )
        serializer = self.get_serializer(group, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        group = serializer.save()
        record_audit_event(
            actor=request.user,
            entity=group,
            action=AuditAction.UPDATE,
            summary="Updated investor audience group.",
            organization_id=group.organization_id,
            metadata={
                "changed_fields": sorted(serializer.validated_data.keys()),
                "previous_relationship_ids": sorted(
                    str(pk) for pk in previous_relationship_ids
                ),
                "relationship_ids": sorted(
                    str(pk)
                    for pk in group.relationships.values_list("pk", flat=True)
                ),
            },
        )
        return api_response(
            self.get_serializer(group).data,
            message="Investor audience group updated.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)


class InvestorUpdateApproverAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = InvestorUpdateApproverAssignmentSerializer
    permission_classes = (InvestorContentManagementPermission,)
    http_method_names = ("get", "post", "patch", "put", "head", "options")

    def get_queryset(self):
        queryset = InvestorUpdateApproverAssignment.objects.select_related(
            "organization",
            "user",
            "development",
            "project",
        )
        if self.request.user.is_superuser:
            return queryset
        from apps.accounts.models import RoleAssignment

        organization_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "investor-relations-view",
                "investor-relations-manage",
            ),
            project_id__isnull=True,
        ).values_list("organization_id", flat=True)
        return queryset.filter(organization_id__in=organization_ids)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = serializer.save(assigned_by=request.user)
        record_model_change(
            actor=request.user,
            entity=assignment,
            action=AuditAction.CREATE,
            organization_id=assignment.organization_id,
            project_id=assignment.project_id,
        )
        return api_response(
            self.get_serializer(assignment).data,
            message="Investor update approver assigned.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        assignment = self.get_object()
        serializer = self.get_serializer(
            assignment,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        assignment = serializer.save()
        record_model_change(
            actor=request.user,
            entity=assignment,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=assignment.organization_id,
            project_id=assignment.project_id,
        )
        return api_response(
            self.get_serializer(assignment).data,
            message="Investor update approver assignment updated.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)


class InvestorUpdateViewSet(viewsets.ModelViewSet):
    serializer_class = InvestorUpdateSerializer
    permission_classes = (InvestorUpdatePermission,)
    http_method_names = ("get", "post", "patch", "put", "head", "options")

    def get_queryset(self):
        queryset = InvestorUpdate.objects.select_related(
            "organization",
            "development",
            "project",
            "author",
            "previous_revision",
            "reviewed_by",
            "published_by",
            "withdrawn_by",
        ).prefetch_related("audience_relationships", "audience_groups")
        content_type = self.request.query_params.get("content_type")
        if content_type:
            queryset = queryset.filter(content_type=content_type)
        if self.request.user.is_superuser:
            return queryset
        from apps.accounts.models import RoleAssignment

        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "investor-relations-view",
                "investor-relations-manage",
            ),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values_list("organization_id", flat=True)
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values_list("project_id", flat=True)
        scope_filter = (
            Q(organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        )
        approver_scopes = InvestorUpdateApproverAssignment.objects.filter(
            user=self.request.user,
            is_active=True,
        )
        approver_organization_ids = approver_scopes.filter(
            development__isnull=True,
            project__isnull=True,
        ).values_list("organization_id", flat=True)
        approver_development_ids = approver_scopes.filter(
            development__isnull=False,
        ).values_list("development_id", flat=True)
        approver_project_ids = approver_scopes.filter(
            project__isnull=False,
        ).values_list("project_id", flat=True)
        scope_filter |= (
            Q(organization_id__in=approver_organization_ids)
            | Q(development_id__in=approver_development_ids)
            | Q(project_id__in=approver_project_ids)
            | Q(project__development_phase__development_id__in=approver_development_ids)
        )
        queryset = queryset.filter(scope_filter)
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        return queryset.distinct()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        update = serializer.save(author=request.user)
        record_model_change(
            actor=request.user,
            entity=update,
            action=AuditAction.CREATE,
            organization_id=update.organization_id,
            project_id=update.project_id,
        )
        return api_response(
            self.get_serializer(update).data,
            message="Investor update draft created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        update = self.get_object()
        if update.status not in {
            InvestorUpdate.Status.DRAFT,
            InvestorUpdate.Status.RETURNED,
        }:
            raise ValidationError(
                {"status": "Only draft or returned updates can be edited."}
            )
        serializer = self.get_serializer(update, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        update = serializer.save()
        record_model_change(
            actor=request.user,
            entity=update,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=update.organization_id,
            project_id=update.project_id,
        )
        return api_response(
            self.get_serializer(update).data,
            message="Investor update draft saved.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def perform_destroy(self, instance):
        raise ValidationError("Investor updates are retained; withdraw them instead.")

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def submit(self, request, pk=None):
        update = InvestorUpdate.objects.select_for_update().get(pk=self.get_object().pk)
        if update.status not in {
            InvestorUpdate.Status.DRAFT,
            InvestorUpdate.Status.RETURNED,
        }:
            raise ValidationError(
                {"status": "Only draft or returned updates can be submitted."}
            )
        if not update.title.strip() or not update.body.strip():
            raise ValidationError(
                {"content": "An update requires a title and body before submission."}
            )
        resolve_update_audience(update)
        update.status = InvestorUpdate.Status.SUBMITTED
        update.submitted_at = timezone.now()
        update.reviewed_by = None
        update.reviewed_at = None
        update.review_comment = ""
        update.save(
            update_fields=(
                "status",
                "submitted_at",
                "reviewed_by",
                "reviewed_at",
                "review_comment",
                "updated_at",
            )
        )
        record_model_change(
            actor=request.user,
            entity=update,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status", "submitted_at"],
            organization_id=update.organization_id,
            project_id=update.project_id,
        )
        return api_response(
            self.get_serializer(update).data,
            message="Investor update submitted for review.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def review(self, request, pk=None):
        update = InvestorUpdate.objects.select_for_update().get(pk=self.get_object().pk)
        decision = request.data.get("decision")
        comment = str(request.data.get("comment", "")).strip()
        if decision not in {"approved", "returned", "rejected"}:
            raise ValidationError(
                {"decision": "Choose approved, returned, or rejected."}
            )
        if update.status != InvestorUpdate.Status.SUBMITTED:
            raise ValidationError(
                {"status": "Only pending updates can be reviewed."}
            )
        if decision in {"returned", "rejected"} and not comment:
            raise ValidationError(
                {"comment": "A reason is required when returning or rejecting an update."}
            )
        update.status = decision
        update.reviewed_by = request.user
        update.reviewed_at = timezone.now()
        update.review_comment = comment
        update.save(
            update_fields=(
                "status",
                "reviewed_by",
                "reviewed_at",
                "review_comment",
                "updated_at",
            )
        )
        record_model_change(
            actor=request.user,
            entity=update,
            action=(
                AuditAction.APPROVAL
                if decision == InvestorUpdate.Status.APPROVED
                else AuditAction.STATUS_CHANGE
            ),
            changed_fields=["status", "reviewed_by", "reviewed_at", "review_comment"],
            organization_id=update.organization_id,
            project_id=update.project_id,
        )
        return api_response(
            self.get_serializer(update).data,
            message=f"Investor update {decision}.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def publish(self, request, pk=None):
        update = publish_update(self.get_object(), request.user)
        return api_response(
            self.get_serializer(update).data,
            message="Investor update published to its selected audience.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def withdraw(self, request, pk=None):
        update = withdraw_update(
            self.get_object(),
            request.user,
            str(request.data.get("reason", "")),
        )
        return api_response(
            self.get_serializer(update).data,
            message="Investor update withdrawn and audience notified.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def revise(self, request, pk=None):
        source = InvestorUpdate.objects.select_for_update().get(
            pk=self.get_object().pk,
        )
        reason = str(request.data.get("reason", "")).strip()
        if not reason:
            raise ValidationError({"reason": "A correction reason is required."})
        if source.status not in {
            InvestorUpdate.Status.PUBLISHED,
            InvestorUpdate.Status.WITHDRAWN,
            InvestorUpdate.Status.REJECTED,
        }:
            raise ValidationError(
                {"status": "Only published, withdrawn, or rejected updates can be revised."}
            )
        if source.revisions.exists():
            raise ValidationError(
                {"revision": "Create a correction from the latest revision."}
            )
        revision = InvestorUpdate.objects.create(
            organization=source.organization,
            development=source.development,
            project=source.project,
            content_type=source.content_type,
            title=source.title,
            body=source.body,
            revision_number=source.revision_number + 1,
            revision_reason=reason,
            previous_revision=source,
            author=request.user,
        )
        revision.audience_relationships.set(source.audience_relationships.all())
        revision.audience_groups.set(source.audience_groups.all())
        record_model_change(
            actor=request.user,
            entity=revision,
            action=AuditAction.CREATE,
            changed_fields=[
                "previous_revision",
                "revision_number",
                "revision_reason",
            ],
            organization_id=revision.organization_id,
            project_id=revision.project_id,
        )
        return api_response(
            self.get_serializer(revision).data,
            message="Correction draft created as a new revision.",
            status_code=status.HTTP_201_CREATED,
        )


class InvestorPublishedUpdateListView(APIView):
    permission_classes = (InvestorAccessPermission,)
    content_type = InvestorUpdate.ContentType.UPDATE
    grant_category = InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES

    def get_queryset(self, user):
        relationship_ids = active_grants_for_user(
            user,
            category=self.grant_category,
        ).values_list("relationship_id", flat=True)
        return InvestorUpdate.objects.filter(
            status=InvestorUpdate.Status.PUBLISHED,
            content_type=self.content_type,
            published_recipients__account_user=user,
            published_recipients__in=relationship_ids,
        ).distinct()

    def get(self, request: Request, update_id=None) -> Response:
        queryset = self.get_queryset(request.user)
        if update_id:
            update = get_object_or_404(queryset, pk=update_id)
            response = api_response(
                InvestorPublishedUpdateSerializer(update).data,
                message="Authorized investor update.",
            )
        else:
            response = api_response(
                InvestorPublishedUpdateSerializer(queryset, many=True).data,
                message="Authorized investor updates.",
            )
        response["Cache-Control"] = "private, no-store"
        return response


class InvestorPublishedAnnouncementListView(InvestorPublishedUpdateListView):
    content_type = InvestorUpdate.ContentType.ANNOUNCEMENT
    grant_category = InvestorRelationshipGrant.ContentCategory.ANNOUNCEMENTS


def investor_notifications_for_user(user):
    relationship_ids = set(
        active_relationships_for_user(user).values_list("pk", flat=True)
    )
    update_relationship_ids = set(active_grants_for_user(
        user,
        category=InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES,
    ).values_list("relationship_id", flat=True))
    document_relationship_ids = set(active_grants_for_user(
        user,
        category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
    ).values_list("relationship_id", flat=True))
    announcement_relationship_ids = set(active_grants_for_user(
        user,
        category=InvestorRelationshipGrant.ContentCategory.ANNOUNCEMENTS,
    ).values_list("relationship_id", flat=True))
    allowed_update_relationship_ids = relationship_ids & update_relationship_ids
    allowed_document_relationship_ids = relationship_ids & document_relationship_ids
    allowed_announcement_relationship_ids = relationship_ids & announcement_relationship_ids
    return InvestorUpdateNotification.objects.filter(
        recipient=user,
    ).filter(
        Q(
            update__content_type=InvestorUpdate.ContentType.UPDATE,
            relationship_id__in=allowed_update_relationship_ids,
        )
        | Q(
            update__content_type=InvestorUpdate.ContentType.ANNOUNCEMENT,
            relationship_id__in=allowed_announcement_relationship_ids,
        )
        | Q(
            document_disclosure__isnull=False,
            relationship_id__in=allowed_document_relationship_ids,
        )
    )


class InvestorUpdateNotificationListView(APIView):
    permission_classes = (InvestorAccessPermission,)

    def get(self, request: Request) -> Response:
        notifications = investor_notifications_for_user(request.user)
        response = api_response(
            InvestorUpdateNotificationSerializer(notifications, many=True).data,
            message="Investor notifications.",
        )
        response["Cache-Control"] = "private, no-store"
        return response


class InvestorUpdateNotificationReadView(APIView):
    permission_classes = (InvestorAccessPermission,)

    def post(self, request: Request, notification_id=None) -> Response:
        notification = get_object_or_404(
            investor_notifications_for_user(request.user),
            pk=notification_id,
        )
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=("read_at",))
        response = api_response(
            InvestorUpdateNotificationSerializer(notification).data,
            message="Notification marked as read.",
        )
        response["Cache-Control"] = "private, no-store"
        return response
