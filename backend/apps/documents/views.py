from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import FileResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.accounts.permissions import filter_projects_for_permission, user_has_permission
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from apps.organizations.models import Organization
from apps.projects.models import Project
from config.api.responses import api_response

from .models import Document, DocumentCategory, DocumentVersion
from .serializers import (
    DocumentCategorySerializer,
    DocumentSerializer,
    DocumentUploadSerializer,
    DocumentVersionSerializer,
    DocumentVersionUploadSerializer,
)
from .services import CONTENT_TYPES, create_document_version


def document_role_assignments(user):
    return RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code__in=("documents-view", "documents-manage"),
    )


class DocumentPermission(BasePermission):
    message = "You do not have permission to access this document."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        from apps.investor_relations.access import (
            is_investor_account,
        )
        investor_account = is_investor_account(request.user)
        if investor_account:
            action_name = getattr(view, "action", "list")
            if action_name in {"create", "update", "partial_update", "destroy"}:
                return False
            if action_name == "versions" and request.method != "GET":
                return False
            if action_name == "list":
                from apps.investor_relations.access import active_grants_for_user
                from apps.investor_relations.models import InvestorRelationshipGrant

                return active_grants_for_user(
                    request.user,
                    category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
                ).exists()
            document = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
            return document is not None

        action_name = getattr(view, "action", "list")
        if action_name == "list":
            return document_role_assignments(request.user).exists()

        can_manage = action_name in {
            "create",
            "update",
            "partial_update",
            "destroy",
        } or (action_name == "versions" and request.method == "POST")
        permission_code = "documents-manage" if can_manage else "documents-view"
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

        document = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
        if document is None:
            return False
        if permission_code == "documents-view":
            return any(
                user_has_permission(
                    request.user,
                    code,
                    document.project.organization_id,
                    document.project_id,
                )
                for code in ("documents-view", "documents-manage")
            )
        return user_has_permission(
            request.user,
            permission_code,
            document.project.organization_id,
            document.project_id,
        )


class DocumentCategoryPermission(BasePermission):
    message = "You do not have permission to access document categories."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        action_name = getattr(view, "action", "list")
        if action_name == "list":
            return document_role_assignments(request.user).exists()
        if action_name == "create":
            organization = Organization.objects.filter(
                pk=request.data.get("organization"),
                is_active=True,
            ).first()
            return bool(
                organization
                and user_has_permission(
                    request.user,
                    "documents-manage",
                    organization.pk,
                )
            )

        category = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
        if category is None:
            return False
        if action_name in {"update", "partial_update", "destroy"}:
            return user_has_permission(
                request.user,
                "documents-manage",
                category.organization_id,
            )
        return document_role_assignments(request.user).filter(
            organization_id=category.organization_id,
        ).exists()


class DocumentCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentCategorySerializer
    permission_classes = (DocumentCategoryPermission,)

    def get_queryset(self):
        queryset = DocumentCategory.objects.select_related("organization")
        if not self.request.user.is_superuser:
            queryset = queryset.filter(
                organization_id__in=document_role_assignments(
                    self.request.user
                ).values("organization_id")
            )
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        record_model_change(
            actor=request.user,
            entity=category,
            action=AuditAction.CREATE,
            organization_id=category.organization_id,
        )
        return api_response(
            serializer.data,
            message="Document category created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        category = self.get_object()
        serializer = self.get_serializer(
            category,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        record_model_change(
            actor=request.user,
            entity=category,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data),
            organization_id=category.organization_id,
        )
        return api_response(
            serializer.data,
            message="Document category updated.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        try:
            with transaction.atomic():
                record_model_change(
                    actor=request.user,
                    entity=category,
                    action=AuditAction.DELETE,
                    organization_id=category.organization_id,
                )
                category.delete()
        except ProtectedError as error:
            raise ValidationError(
                {"category": "Categories in use by documents cannot be deleted."}
            ) from error
        return api_response(
            None,
            message="Document category deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = (DocumentPermission,)
    content_types = CONTENT_TYPES

    def get_serializer_class(self):
        if self.action == "create":
            return DocumentUploadSerializer
        return self.serializer_class

    def get_queryset(self):
        queryset = Document.objects.select_related(
            "project",
            "project__development_phase__development",
            "project__organization",
            "category",
            "work_package",
            "task",
            "created_by",
        )
        from apps.investor_relations.access import (
            is_investor_account,
        )
        if is_investor_account(self.request.user):
            from apps.investor_relations.services import investor_document_ids

            queryset = queryset.filter(pk__in=investor_document_ids(self.request.user))
        elif self.request.user.is_superuser:
            allowed_projects = Project.objects.all()
            queryset = queryset.filter(project_id__in=allowed_projects.values("pk"))
        else:
            visible_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "documents-view",
            )
            managed_projects = filter_projects_for_permission(
                Project.objects.all(),
                self.request.user,
                "documents-manage",
            )
            allowed_projects = visible_projects | managed_projects
            queryset = queryset.filter(project_id__in=allowed_projects.values("pk"))

        project_id = self.request.query_params.get("project")
        category_id = self.request.query_params.get("category")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        if category_id:
            queryset = queryset.filter(category_id=category_id)
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def retrieve(self, request, *args, **kwargs):
        response = super().retrieve(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = serializer.save(created_by=request.user)
        document.refresh_from_db()
        version = document.versions.get(version_number=1)
        record_model_change(
            actor=request.user,
            entity=document,
            action=AuditAction.CREATE,
            organization_id=document.project.organization_id,
            project_id=document.project_id,
        )
        record_model_change(
            actor=request.user,
            entity=version,
            action=AuditAction.CREATE,
            organization_id=document.project.organization_id,
            project_id=document.project_id,
        )
        return api_response(
            self.get_serializer(document).data,
            message="Document uploaded.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        document = self.get_object()
        serializer = self.get_serializer(
            document,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        document = serializer.save()
        record_model_change(
            actor=request.user,
            entity=document,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data),
            organization_id=document.project.organization_id,
            project_id=document.project_id,
        )
        return api_response(
            serializer.data,
            message="Document updated.",
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        document = self.get_object()
        try:
            with transaction.atomic():
                record_model_change(
                    actor=request.user,
                    entity=document,
                    action=AuditAction.DELETE,
                    organization_id=document.project.organization_id,
                    project_id=document.project_id,
                )
                document.delete()
        except ProtectedError as error:
            raise ValidationError(
                {"document": "This document cannot be deleted while referenced."}
            ) from error
        return api_response(
            None,
            message="Document deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=True, methods=("get", "post"))
    def versions(self, request, pk=None):
        document = self.get_object()
        if request.method == "GET":
            versions = document.versions.all()
            from apps.investor_relations.access import is_investor_account

            if is_investor_account(request.user):
                from apps.investor_relations.services import investor_document_version_ids

                visible_version_ids = investor_document_version_ids(
                    request.user,
                    document=document,
                )
                versions = document.versions.filter(pk__in=visible_version_ids)
            serializer = DocumentVersionSerializer(versions, many=True)
            response = api_response(
                serializer.data,
                message="Document versions loaded.",
            )
            response["Cache-Control"] = "private, no-store"
            return response

        serializer = DocumentVersionUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        version = create_document_version(
            document,
            serializer.validated_data["file"],
            request.user,
            serializer.validated_data.get("change_notes", ""),
        )
        record_model_change(
            actor=request.user,
            entity=version,
            action=AuditAction.CREATE,
            organization_id=document.project.organization_id,
            project_id=document.project_id,
        )
        return api_response(
            DocumentVersionSerializer(version).data,
            message="Document version uploaded.",
            status_code=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=("get",),
        url_path=r"versions/(?P<version_id>[^/.]+)/download",
    )
    def download_version(self, request, pk=None, version_id=None):
        document = self.get_object()
        version = document.versions.filter(pk=version_id).first()
        if version is None:
            raise NotFound("Document version not found.")
        from apps.investor_relations.access import is_investor_account

        if is_investor_account(request.user):
            from apps.investor_relations.services import investor_document_version_ids

            if version.pk not in investor_document_version_ids(
                request.user,
                document=document,
            ):
                raise NotFound("Document version not found.")
        try:
            file_handle = default_storage.open(version.storage_name, "rb")
        except FileNotFoundError as error:
            raise NotFound("Document file is no longer available.") from error
        response = FileResponse(
            file_handle,
            as_attachment=True,
            filename=version.file_name,
            content_type=self.content_types[version.file_extension],
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
