from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from config.api.responses import api_response

from .models import MaterialRequest, PurchaseOrder, PurchaseRequest
from .serializers import PurchaseOrderSerializer, PurchaseRequestSerializer


PURCHASE_REQUEST_READ_PERMISSIONS = (
    "purchase-requests-submit",
    "purchase-requests-approve",
    "procurement-view",
    "procurement-manage",
)
PURCHASE_ORDER_READ_PERMISSIONS = (
    "procurement-view",
    "procurement-manage",
    "purchase-requests-submit",
    "purchase-requests-approve",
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


class PurchaseRequestPermission(BasePermission):
    message = "You do not have permission to access this purchase request."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        action_name = getattr(view, "action", None)
        purchase_request = None
        if view.kwargs.get("pk"):
            purchase_request = PurchaseRequest.objects.select_related(
                "material_request__project__organization"
            ).filter(pk=view.kwargs["pk"]).first()

        if action_name == "create":
            source_request = MaterialRequest.objects.select_related("project").filter(
                pk=request.data.get("material_request")
            ).first()
            if source_request is None:
                return RoleAssignment.objects.filter(
                    user=request.user,
                    organization__is_active=True,
                    role__is_active=True,
                    role__permissions__code="purchase-requests-submit",
                ).exists()
            return _has_project_grant(
                request.user, source_request.project, ("purchase-requests-submit",)
            )
        if action_name == "list":
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=PURCHASE_REQUEST_READ_PERMISSIONS,
            ).exists()
        if purchase_request is None:
            return False

        if action_name == "review":
            codes = ("purchase-requests-approve",)
            if purchase_request.created_by_id == request.user.pk:
                return False
        elif action_name in {"submit", "update", "partial_update", "destroy"}:
            codes = ("purchase-requests-submit",)
            if purchase_request.created_by_id != request.user.pk:
                return False
            editable_statuses = {
                PurchaseRequest.Status.DRAFT,
                PurchaseRequest.Status.RETURNED,
            }
            if action_name == "destroy":
                editable_statuses = {PurchaseRequest.Status.DRAFT}
            if purchase_request.status not in editable_statuses:
                return False
        else:
            codes = PURCHASE_REQUEST_READ_PERMISSIONS
        return _has_project_grant(request.user, purchase_request.project, codes)


class PurchaseRequestViewSet(viewsets.ModelViewSet):
    serializer_class = PurchaseRequestSerializer
    permission_classes = (PurchaseRequestPermission,)

    def get_queryset(self):
        queryset = PurchaseRequest.objects.select_related(
            "material_request__project__organization", "material_request__site",
            "material_request__requested_by",
            "created_by",
            "reviewed_by",
        ).prefetch_related("items__material")
        filters = (
            ("project", "material_request__project_id"),
            ("site", "material_request__site_id"),
            ("material_request", "material_request_id"),
            ("status", "status"),
        )
        for param, field in filters:
            value = self.request.query_params.get(param)
            if value:
                queryset = queryset.filter(**{field: value})
        if self.request.user.is_superuser:
            return queryset
        org_grants = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=PURCHASE_REQUEST_READ_PERMISSIONS,
            project_id__isnull=True,
        )
        project_grants = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=PURCHASE_REQUEST_READ_PERMISSIONS,
            organization_id=OuterRef("material_request__project__organization_id"),
            project_id=OuterRef("material_request__project_id"),
        )
        return queryset.annotate(
            _has_project_grant=Exists(project_grants)
        ).filter(
            Q(material_request__project__organization_id__in=org_grants.values("organization_id"))
            | Q(_has_project_grant=True)
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        source_request_id = request.data.get("material_request")
        if source_request_id:
            MaterialRequest.objects.select_for_update().filter(
                pk=source_request_id
            ).first()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        purchase_request = serializer.save(created_by=request.user)
        record_model_change(
            actor=request.user,
            entity=purchase_request,
            action=AuditAction.CREATE,
            organization_id=purchase_request.project.organization_id,
            project_id=purchase_request.project_id,
        )
        return api_response(
            self.get_serializer(purchase_request).data,
            message="Purchase request created as draft.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        purchase_request = self.get_object()
        return api_response(
            self.get_serializer(purchase_request).data,
            message="Purchase request.",
        )

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        purchase_request = self.get_object()
        serializer = self.get_serializer(
            purchase_request, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_model_change(
            actor=request.user,
            entity=purchase_request,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=purchase_request.project.organization_id,
            project_id=purchase_request.project_id,
        )
        return api_response(serializer.data, message="Purchase request updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        purchase_request = self.get_object()
        record_model_change(
            actor=request.user,
            entity=purchase_request,
            action=AuditAction.DELETE,
            organization_id=purchase_request.project.organization_id,
            project_id=purchase_request.project_id,
        )
        purchase_request.delete()
        return api_response(
            None,
            message="Draft purchase request deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def submit(self, request, pk=None):
        purchase_request = PurchaseRequest.objects.select_for_update().select_related(
            "material_request__project__organization"
        ).get(pk=pk)
        if purchase_request.status not in {
            PurchaseRequest.Status.DRAFT,
            PurchaseRequest.Status.RETURNED,
        }:
            return api_response(
                None,
                message="Only draft or returned purchase requests can be submitted.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        purchase_request.status = PurchaseRequest.Status.SUBMITTED
        purchase_request.submitted_at = timezone.now()
        purchase_request.reviewed_by = None
        purchase_request.reviewed_at = None
        purchase_request.reviewer_comment = ""
        purchase_request.save(
            update_fields=(
                "status", "submitted_at", "reviewed_by", "reviewed_at",
                "reviewer_comment", "updated_at",
            )
        )
        record_model_change(
            actor=request.user,
            entity=purchase_request,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"],
            organization_id=purchase_request.project.organization_id,
            project_id=purchase_request.project_id,
        )
        return api_response(
            self.get_serializer(purchase_request).data,
            message="Purchase request submitted.",
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def review(self, request, pk=None):
        purchase_request = PurchaseRequest.objects.select_for_update().select_related(
            "material_request__project__organization"
        ).get(pk=pk)
        decision = request.data.get("decision")
        if decision not in {"approved", "returned"}:
            return api_response(
                None,
                message="Decision must be 'approved' or 'returned'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if purchase_request.status != PurchaseRequest.Status.SUBMITTED:
            return api_response(
                None,
                message="Only submitted purchase requests can be reviewed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        purchase_request.status = decision
        purchase_request.reviewed_by = request.user
        purchase_request.reviewed_at = timezone.now()
        purchase_request.reviewer_comment = request.data.get("reviewer_comment", "")
        purchase_request.save(
            update_fields=(
                "status", "reviewed_by", "reviewed_at", "reviewer_comment",
                "updated_at",
            )
        )
        record_model_change(
            actor=request.user,
            entity=purchase_request,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status", "reviewed_by", "reviewed_at"],
            organization_id=purchase_request.project.organization_id,
            project_id=purchase_request.project_id,
        )
        return api_response(
            self.get_serializer(purchase_request).data,
            message=f"Purchase request {decision}.",
        )


class PurchaseOrderPermission(BasePermission):
    message = "You do not have permission to access purchase orders."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action_name = getattr(view, "action", None)
        order = None
        if view.kwargs.get("pk"):
            order = PurchaseOrder.objects.select_related(
                "purchase_request__material_request__project__organization"
            ).filter(pk=view.kwargs["pk"]).first()
        if action_name == "create":
            purchase_request = PurchaseRequest.objects.select_related(
                "material_request__project"
            ).filter(pk=request.data.get("purchase_request")).first()
            if purchase_request is None:
                return RoleAssignment.objects.filter(
                    user=request.user,
                    organization__is_active=True,
                    role__is_active=True,
                    role__permissions__code="procurement-manage",
                ).exists()
            return _has_project_grant(
                request.user, purchase_request.project, ("procurement-manage",)
            )
        if action_name == "list":
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=PURCHASE_ORDER_READ_PERMISSIONS,
            ).exists()
        if order is None:
            return False
        if action_name in {"update", "partial_update", "destroy", "issue", "cancel"}:
            if not _has_project_grant(request.user, order.project, ("procurement-manage",)):
                return False
            if action_name in {"update", "partial_update", "destroy"}:
                return order.status == PurchaseOrder.Status.DRAFT
            return order.status in {
                PurchaseOrder.Status.DRAFT,
                PurchaseOrder.Status.ISSUED,
            }
        return _has_project_grant(
            request.user, order.project, PURCHASE_ORDER_READ_PERMISSIONS
        )


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    serializer_class = PurchaseOrderSerializer
    permission_classes = (PurchaseOrderPermission,)

    def get_queryset(self):
        queryset = PurchaseOrder.objects.select_related(
            "purchase_request__material_request__project__organization",
            "purchase_request__material_request__site",
            "supplier",
            "created_by",
        ).prefetch_related("items__purchase_request_line", "items__material")
        filters = (
            ("project", "purchase_request__material_request__project_id"),
            ("site", "purchase_request__material_request__site_id"),
            ("purchase_request", "purchase_request_id"),
            ("supplier", "supplier_id"),
            ("status", "status"),
        )
        for param, field in filters:
            value = self.request.query_params.get(param)
            if value:
                queryset = queryset.filter(**{field: value})
        if self.request.user.is_superuser:
            return queryset
        org_grants = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=PURCHASE_ORDER_READ_PERMISSIONS,
            project_id__isnull=True,
        )
        project_grants = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=PURCHASE_ORDER_READ_PERMISSIONS,
            organization_id=OuterRef(
                "purchase_request__material_request__project__organization_id"
            ),
            project_id=OuterRef(
                "purchase_request__material_request__project_id"
            ),
        )
        return queryset.annotate(
            _has_project_grant=Exists(project_grants)
        ).filter(
            Q(
                purchase_request__material_request__project__organization_id__in=
                org_grants.values("organization_id")
            )
            | Q(_has_project_grant=True)
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        purchase_request_id = request.data.get("purchase_request")
        if purchase_request_id:
            PurchaseRequest.objects.select_for_update().filter(
                pk=purchase_request_id
            ).first()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save(created_by=request.user)
        record_model_change(
            actor=request.user,
            entity=order,
            action=AuditAction.CREATE,
            organization_id=order.project.organization_id,
            project_id=order.project_id,
        )
        return api_response(
            self.get_serializer(order).data,
            message="Purchase order created as draft.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        order = self.get_object()
        return api_response(self.get_serializer(order).data, message="Purchase order.")

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        order = self.get_object()
        PurchaseRequest.objects.select_for_update().get(pk=order.purchase_request_id)
        serializer = self.get_serializer(order, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_model_change(
            actor=request.user,
            entity=order,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=order.project.organization_id,
            project_id=order.project_id,
        )
        return api_response(serializer.data, message="Purchase order updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        order = self.get_object()
        record_model_change(
            actor=request.user,
            entity=order,
            action=AuditAction.DELETE,
            organization_id=order.project.organization_id,
            project_id=order.project_id,
        )
        order.delete()
        return api_response(
            None,
            message="Draft purchase order deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def issue(self, request, pk=None):
        order = PurchaseOrder.objects.select_for_update().select_related(
            "purchase_request__material_request__project__organization"
        ).get(pk=pk)
        if order.status != PurchaseOrder.Status.DRAFT:
            return api_response(
                None,
                message="Only draft purchase orders can be issued.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        order.status = PurchaseOrder.Status.ISSUED
        order.issued_at = timezone.now()
        order.save(update_fields=("status", "issued_at", "updated_at"))
        record_model_change(
            actor=request.user,
            entity=order,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"],
            organization_id=order.project.organization_id,
            project_id=order.project_id,
        )
        return api_response(self.get_serializer(order).data, message="Purchase order issued.")

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def cancel(self, request, pk=None):
        order = PurchaseOrder.objects.select_for_update().select_related(
            "purchase_request__material_request__project__organization"
        ).get(pk=pk)
        PurchaseRequest.objects.select_for_update().get(pk=order.purchase_request_id)
        if order.status not in {
            PurchaseOrder.Status.DRAFT,
            PurchaseOrder.Status.ISSUED,
        }:
            return api_response(
                None,
                message="This purchase order cannot be cancelled.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        order.status = PurchaseOrder.Status.CANCELLED
        order.save(update_fields=("status", "updated_at"))
        record_model_change(
            actor=request.user,
            entity=order,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"],
            organization_id=order.project.organization_id,
            project_id=order.project_id,
        )
        return api_response(self.get_serializer(order).data, message="Purchase order cancelled.")
