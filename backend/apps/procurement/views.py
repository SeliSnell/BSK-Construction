from django.db.models import ProtectedError, Q
from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from config.api.responses import api_response

from apps.projects.models import Project, Site

from .models import (
    MaterialRequest,
    PurchaseOrder,
    PurchaseRequest,
    Supplier,
)
from .serializers import (
    MaterialRequestSerializer,
    PurchaseOrderSerializer,
    PurchaseRequestSerializer,
    SupplierSerializer,
)


MATERIAL_REQUEST_READ_PERMISSIONS = (
    "materials-request",
    "procurement-view",
    "procurement-manage",
)


def _has_project_grant(user, project, permission_codes):
    if project is None:
        return False
    return RoleAssignment.objects.filter(
        user=user,
        organization=project.organization,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code__in=permission_codes,
    ).filter(Q(project_id__isnull=True) | Q(project_id=project.pk)).exists()


class MaterialRequestPermission(BasePermission):
    message = "You do not have permission to access this material request."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        action_name = getattr(view, "action", None)
        request_id = view.kwargs.get("pk")
        record = None
        if request_id:
            record = MaterialRequest.objects.select_related("project").filter(
                pk=request_id
            ).first()
        if action_name in {"list", "create"}:
            if action_name == "create":
                project = Project.objects.filter(
                    pk=request.data.get("project"), is_active=True
                ).select_related("organization").first()
                if project is None:
                    return RoleAssignment.objects.filter(
                        user=request.user,
                        organization__is_active=True,
                        role__is_active=True,
                        role__permissions__code="materials-request",
                    ).exists()
                return _has_project_grant(
                    request.user, project, ("materials-request",)
                )
            site_id = request.query_params.get("site")
            if site_id:
                site = Site.objects.filter(pk=site_id).select_related("project").first()
                if site is None:
                    return False
                return _has_project_grant(
                    request.user, site.project, MATERIAL_REQUEST_READ_PERMISSIONS
                )
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=MATERIAL_REQUEST_READ_PERMISSIONS,
            ).exists()

        if record is None:
            return False
        if action_name == "review":
            codes = ("procurement-manage",)
        elif action_name in {"update", "partial_update", "destroy", "submit"}:
            codes = ("materials-request",)
            if record.requested_by_id != request.user.pk:
                return False
            editable = record.status in {
                MaterialRequest.Status.DRAFT,
                MaterialRequest.Status.RETURNED,
            }
            if action_name == "submit":
                editable = record.status in {
                    MaterialRequest.Status.DRAFT,
                    MaterialRequest.Status.RETURNED,
                }
            if action_name == "destroy":
                editable = record.status == MaterialRequest.Status.DRAFT
            if not editable:
                return False
        else:
            codes = MATERIAL_REQUEST_READ_PERMISSIONS
        return _has_project_grant(request.user, record.project, codes)


class MaterialRequestViewSet(viewsets.ModelViewSet):
    serializer_class = MaterialRequestSerializer
    permission_classes = (MaterialRequestPermission,)

    def get_queryset(self):
        queryset = MaterialRequest.objects.select_related(
            "project__organization", "site", "work_package", "task", "requested_by", "reviewed_by"
        ).prefetch_related("items__material")
        for param, field in (
            ("project", "project_id"),
            ("site", "site_id"),
            ("work_package", "work_package_id"),
            ("task", "task_id"),
            ("requested_by", "requested_by_id"),
            ("status", "status"),
            ("priority", "priority"),
        ):
            value = self.request.query_params.get(param)
            if value:
                queryset = queryset.filter(**{field: value})
        if self.request.user.is_superuser:
            return queryset
        grants = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=MATERIAL_REQUEST_READ_PERMISSIONS,
        )
        organization_ids = grants.filter(project_id__isnull=True).values(
            "organization_id"
        )
        project_ids = grants.filter(project_id__isnull=False).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    @transaction.atomic
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        material_request = serializer.save(requested_by=request.user)
        record_model_change(
            actor=request.user,
            entity=material_request,
            action=AuditAction.CREATE,
            organization_id=material_request.project.organization_id,
            project_id=material_request.project_id,
        )
        return api_response(
            self.get_serializer(material_request).data,
            message="Material request saved as draft.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        material_request = self.get_object()
        return api_response(
            self.get_serializer(material_request).data,
            message="Material request.",
        )

    @transaction.atomic
    @transaction.atomic
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        material_request = self.get_object()
        serializer = self.get_serializer(
            material_request, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_model_change(
            actor=request.user,
            entity=material_request,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=material_request.project.organization_id,
            project_id=material_request.project_id,
        )
        return api_response(serializer.data, message="Material request updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        material_request = self.get_object()
        record_model_change(
            actor=request.user,
            entity=material_request,
            action=AuditAction.DELETE,
            organization_id=material_request.project.organization_id,
            project_id=material_request.project_id,
        )
        material_request.delete()
        return api_response(
            None,
            message="Draft material request deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def submit(self, request, pk=None):
        material_request = MaterialRequest.objects.select_for_update().select_related(
            "project__organization"
        ).get(pk=pk)
        if material_request.status not in {
            MaterialRequest.Status.DRAFT,
            MaterialRequest.Status.RETURNED,
        }:
            return api_response(
                None,
                message="Only draft or returned material requests can be submitted.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        material_request.status = MaterialRequest.Status.SUBMITTED
        material_request.submitted_at = timezone.now()
        material_request.reviewed_by = None
        material_request.reviewed_at = None
        material_request.reviewer_comment = ""
        material_request.save(
            update_fields=(
                "status", "submitted_at", "reviewed_by", "reviewed_at",
                "reviewer_comment", "updated_at",
            )
        )
        record_model_change(
            actor=request.user,
            entity=material_request,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"],
            organization_id=material_request.project.organization_id,
            project_id=material_request.project_id,
        )
        return api_response(
            self.get_serializer(material_request).data,
            message="Material request submitted.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def review(self, request, pk=None):
        material_request = MaterialRequest.objects.select_for_update().select_related(
            "project__organization"
        ).get(pk=pk)
        decision = request.data.get("decision")
        if decision not in {"approved", "returned"}:
            return api_response(
                None,
                message="Decision must be 'approved' or 'returned'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if material_request.status != MaterialRequest.Status.SUBMITTED:
            return api_response(
                None,
                message="Only submitted material requests can be reviewed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        material_request.status = decision
        material_request.reviewed_by = request.user
        material_request.reviewed_at = timezone.now()
        material_request.reviewer_comment = request.data.get("reviewer_comment", "")
        material_request.save(
            update_fields=(
                "status", "reviewed_by", "reviewed_at", "reviewer_comment",
                "updated_at",
            )
        )
        record_model_change(
            actor=request.user,
            entity=material_request,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status", "reviewed_by", "reviewed_at"],
            organization_id=material_request.project.organization_id,
            project_id=material_request.project_id,
        )
        return api_response(
            self.get_serializer(material_request).data,
            message=f"Material request {decision}.",
        )


class SupplierPermission(BasePermission):
    message = "You do not have permission to access supplier records."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action = getattr(view, "action", None)
        is_write = action in {"create", "update", "partial_update", "destroy"}
        codes = (
            ("suppliers-manage",)
            if is_write
            else ("procurement-view", "suppliers-manage")
        )
        organization_id = request.data.get("organization") or request.query_params.get(
            "organization"
        )
        if action in {"retrieve", "update", "partial_update", "destroy"}:
            organization_id = Supplier.objects.filter(pk=view.kwargs.get("pk")).values_list(
                "organization_id", flat=True
            ).first()
        assignments = RoleAssignment.objects.filter(
            user=request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=codes,
        )
        if organization_id:
            assignments = assignments.filter(organization_id=organization_id)
        return assignments.exists()


class SupplierViewSet(viewsets.ModelViewSet):
    serializer_class = SupplierSerializer
    permission_classes = (SupplierPermission,)

    def get_queryset(self):
        queryset = Supplier.objects.select_related("organization")
        org_id = self.request.query_params.get("organization")
        status_filter = self.request.query_params.get("status")
        search = self.request.query_params.get("search")
        if org_id:
            queryset = queryset.filter(organization_id=org_id)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(code__icontains=search)
                | Q(contact_person__icontains=search) | Q(email__icontains=search)
            )
        if self.request.user.is_superuser:
            return queryset
        org_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=("procurement-view", "suppliers-manage"),
        ).values("organization_id")
        return queryset.filter(organization_id__in=org_ids).distinct()

    def _save(self, serializer, action):
        supplier = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=supplier,
            action=action,
            changed_fields=(
                list(serializer.validated_data.keys())
                if action == AuditAction.UPDATE
                else None
            ),
            organization_id=supplier.organization_id,
        )
        return supplier

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self._save(serializer, AuditAction.CREATE)
        return api_response(
            serializer.data,
            message="Supplier created.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        supplier = self.get_object()
        return api_response(self.get_serializer(supplier).data, message="Supplier record.")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        supplier = self.get_object()
        serializer = self.get_serializer(supplier, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(serializer.data, message="Supplier updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def perform_update(self, serializer):
        self._save(serializer, AuditAction.UPDATE)

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.organization_id,
        )
        instance.delete()

    def destroy(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                self.perform_destroy(self.get_object())
        except ProtectedError:
            return api_response(
                None,
                message="This supplier cannot be deleted because it is referenced by materials or purchase orders. Mark it inactive instead.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return api_response(
            None,
            message="Supplier deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )
