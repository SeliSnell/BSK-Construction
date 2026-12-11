from django.db import transaction
from django.db.models import Exists, OuterRef, Q, Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from apps.inventory.models import StockLocation, StockMovement
from apps.inventory.services import create_stock_movement
from config.api.responses import api_response

from .delivery_serializers import DeliverySerializer
from .models import Delivery, GoodsReceivedLine, PurchaseOrder


DELIVERY_READ_PERMISSIONS = ("procurement-view", "procurement-manage", "goods-receive")
DELIVERY_MANAGE_PERMISSIONS = ("procurement-manage", "goods-receive")


def _can_project(user, project, codes):
    return RoleAssignment.objects.filter(
        user=user,
        organization=project.organization,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code__in=codes,
    ).filter(Q(project_id__isnull=True) | Q(project_id=project.pk)).exists()


class DeliveryPermission(BasePermission):
    message = "You do not have permission to access this delivery."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action_name = getattr(view, "action", None)
        delivery = None
        if view.kwargs.get("pk"):
            delivery = Delivery.objects.select_related(
                "purchase_order__purchase_request__material_request__project__organization"
            ).filter(pk=view.kwargs["pk"]).first()
        if action_name == "create":
            order = PurchaseOrder.objects.select_related(
                "purchase_request__material_request__project"
            ).filter(pk=request.data.get("purchase_order")).first()
            if order:
                return _can_project(request.user, order.project, DELIVERY_MANAGE_PERMISSIONS)
            return RoleAssignment.objects.filter(
                user=request.user, organization__is_active=True, role__is_active=True,
                role__permissions__code__in=DELIVERY_MANAGE_PERMISSIONS,
            ).exists()
        if action_name == "list":
            return RoleAssignment.objects.filter(
                user=request.user, organization__is_active=True, role__is_active=True,
                role__permissions__code__in=DELIVERY_READ_PERMISSIONS,
            ).exists()
        if delivery is None:
            return False
        if action_name in {"update", "partial_update", "destroy", "confirm", "cancel"}:
            if not _can_project(request.user, delivery.project, DELIVERY_MANAGE_PERMISSIONS):
                return False
            if action_name in {"update", "partial_update", "destroy"}:
                return delivery.status == Delivery.Status.DRAFT
            if action_name == "confirm":
                return delivery.status == Delivery.Status.DRAFT
            return delivery.status == Delivery.Status.DRAFT
        return _can_project(request.user, delivery.project, DELIVERY_READ_PERMISSIONS)


class DeliveryViewSet(viewsets.ModelViewSet):
    serializer_class = DeliverySerializer
    permission_classes = (DeliveryPermission,)

    def get_queryset(self):
        queryset = Delivery.objects.select_related(
            "purchase_order__purchase_request__material_request__project__organization",
            "purchase_order__purchase_request__material_request__site",
            "purchase_order__supplier", "stock_location", "stock_location__site",
            "created_by", "received_by",
        ).prefetch_related("items__purchase_order_line", "items__material")
        filters = (
            ("purchase_order", "purchase_order_id"),
            ("project", "purchase_order__purchase_request__material_request__project_id"),
            ("site", "purchase_order__purchase_request__material_request__site_id"),
            ("receiving_site", "stock_location__site_id"),
            ("status", "status"),
        )
        for param, field in filters:
            value = self.request.query_params.get(param)
            if value:
                queryset = queryset.filter(**{field: value})
        if self.request.user.is_superuser:
            return queryset
        org_grants = RoleAssignment.objects.filter(
            user=self.request.user, organization__is_active=True, role__is_active=True,
            role__permissions__code__in=DELIVERY_READ_PERMISSIONS, project_id__isnull=True,
        )
        project_grants = RoleAssignment.objects.filter(
            user=self.request.user, organization__is_active=True, role__is_active=True,
            role__permissions__code__in=DELIVERY_READ_PERMISSIONS,
            organization_id=OuterRef("purchase_order__purchase_request__material_request__project__organization_id"),
            project_id=OuterRef("purchase_order__purchase_request__material_request__project_id"),
        )
        return queryset.annotate(_project_grant=Exists(project_grants)).filter(
            Q(purchase_order__purchase_request__material_request__project__organization_id__in=org_grants.values("organization_id"))
            | Q(_project_grant=True)
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        order_id = request.data.get("purchase_order")
        if order_id:
            PurchaseOrder.objects.select_for_update().filter(pk=order_id).first()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        delivery = serializer.save(created_by=request.user)
        record_model_change(
            actor=request.user, entity=delivery, action=AuditAction.CREATE,
            organization_id=delivery.project.organization_id, project_id=delivery.project_id,
        )
        return api_response(self.get_serializer(delivery).data, message="Delivery created as draft.", status_code=status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        delivery = self.get_object()
        return api_response(self.get_serializer(delivery).data, message="Delivery record.")

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        delivery = self.get_object()
        PurchaseOrder.objects.select_for_update().get(pk=delivery.purchase_order_id)
        serializer = self.get_serializer(delivery, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_model_change(
            actor=request.user, entity=delivery, action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=delivery.project.organization_id, project_id=delivery.project_id,
        )
        return api_response(serializer.data, message="Delivery updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        delivery = self.get_object()
        record_model_change(
            actor=request.user, entity=delivery, action=AuditAction.DELETE,
            organization_id=delivery.project.organization_id, project_id=delivery.project_id,
        )
        delivery.delete()
        return api_response(None, message="Draft delivery deleted.", status_code=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def confirm(self, request, pk=None):
        delivery = Delivery.objects.select_for_update().select_related(
            "purchase_order__purchase_request__material_request__project__organization"
        ).get(pk=pk)
        order = PurchaseOrder.objects.select_for_update().get(pk=delivery.purchase_order_id)
        if delivery.status != Delivery.Status.DRAFT:
            return api_response(None, message="Only draft deliveries can be confirmed.", status_code=status.HTTP_400_BAD_REQUEST)
        if order.status != PurchaseOrder.Status.ISSUED:
            return api_response(None, message="Delivery can only be confirmed for an issued purchase order.", status_code=status.HTTP_400_BAD_REQUEST)
        lines = list(delivery.items.select_related("purchase_order_line"))
        if not lines:
            return api_response(None, message="Add at least one received line before confirming.", status_code=status.HTTP_400_BAD_REQUEST)
        for line in lines:
            totals = GoodsReceivedLine.objects.filter(
                purchase_order_line=line.purchase_order_line,
                delivery__status=Delivery.Status.RECEIVED,
            ).aggregate(accepted=Sum("accepted_quantity"), rejected=Sum("rejected_quantity"))
            total_received = (totals["accepted"] or 0) + (totals["rejected"] or 0)
            if total_received + line.received_quantity > line.purchase_order_line.quantity:
                return api_response(None, message=f"Receipt exceeds ordered quantity for {line.material_name}.", status_code=status.HTTP_400_BAD_REQUEST)
        accepted_lines = [line for line in lines if line.accepted_quantity > 0]
        stock_location = None
        stock_location_id = request.data.get("stock_location")
        if accepted_lines:
            if not stock_location_id:
                return api_response(None, message="Choose the stock location receiving the accepted goods.", status_code=status.HTTP_400_BAD_REQUEST)
            stock_location = StockLocation.objects.select_for_update().filter(pk=stock_location_id).first()
            if stock_location is None or not stock_location.is_active:
                return api_response(None, message="Select an active stock location.", status_code=status.HTTP_400_BAD_REQUEST)
            if stock_location.organization_id != order.project.organization_id:
                return api_response(None, message="Stock location must belong to the purchase order organization.", status_code=status.HTTP_400_BAD_REQUEST)
            if stock_location.project_id is not None and stock_location.project_id != order.project_id:
                return api_response(None, message="Project stock location must match the purchase order project.", status_code=status.HTTP_400_BAD_REQUEST)
        elif stock_location_id:
            stock_location = StockLocation.objects.filter(
                pk=stock_location_id,
                organization_id=order.project.organization_id,
                is_active=True,
            ).first()
            if stock_location is None or (stock_location.project_id and stock_location.project_id != order.project_id):
                return api_response(None, message="Select an active stock location in the purchase order scope.", status_code=status.HTTP_400_BAD_REQUEST)

        delivery.status = Delivery.Status.RECEIVED
        delivery.stock_location = stock_location
        delivery.received_by = request.user
        delivery.received_at = timezone.now()
        delivery.save(update_fields=("status", "stock_location", "received_by", "received_at", "updated_at"))
        for line in accepted_lines:
            movement = create_stock_movement(
                movement_type=StockMovement.MovementType.RECEIPT,
                material=line.material,
                quantity=line.accepted_quantity,
                actor=request.user,
                to_location=stock_location,
                reference=delivery.delivery_note_number or str(delivery.pk),
                notes=f"Goods received against purchase order {order.order_number}.",
                goods_received_line=line,
            )
            record_model_change(
                actor=request.user, entity=movement, action=AuditAction.CREATE,
                organization_id=delivery.project.organization_id, project_id=delivery.project_id,
            )
        record_model_change(
            actor=request.user, entity=delivery, action=AuditAction.STATUS_CHANGE,
            changed_fields=["status", "received_by", "received_at"],
            organization_id=delivery.project.organization_id, project_id=delivery.project_id,
        )
        return api_response(self.get_serializer(delivery).data, message="Goods receipt confirmed.")

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def cancel(self, request, pk=None):
        delivery = Delivery.objects.select_for_update().select_related(
            "purchase_order__purchase_request__material_request__project__organization"
        ).get(pk=pk)
        if delivery.status != Delivery.Status.DRAFT:
            return api_response(None, message="Only draft deliveries can be cancelled.", status_code=status.HTTP_400_BAD_REQUEST)
        delivery.status = Delivery.Status.CANCELLED
        delivery.save(update_fields=("status", "updated_at"))
        record_model_change(
            actor=request.user, entity=delivery, action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"], organization_id=delivery.project.organization_id,
            project_id=delivery.project_id,
        )
        return api_response(self.get_serializer(delivery).data, message="Delivery cancelled.")
