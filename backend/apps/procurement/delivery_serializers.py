from django.db.models import Sum
from rest_framework import serializers

from .models import (
    Delivery,
    GoodsReceivedLine,
    PurchaseOrder,
    PurchaseOrderLine,
)


class GoodsReceivedLineSerializer(serializers.ModelSerializer):
    purchase_order_line = serializers.PrimaryKeyRelatedField(
        queryset=PurchaseOrderLine.objects.select_related("purchase_order", "material")
    )
    material = serializers.PrimaryKeyRelatedField(read_only=True)
    material_name = serializers.CharField(read_only=True)
    unit_of_measure = serializers.CharField(read_only=True)
    received_quantity = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)

    class Meta:
        model = GoodsReceivedLine
        fields = (
            "id", "purchase_order_line", "material", "material_name", "unit_of_measure",
            "accepted_quantity", "rejected_quantity", "received_quantity", "notes", "created_at",
        )
        read_only_fields = ("id", "material", "material_name", "unit_of_measure", "received_quantity", "created_at")

    def validate(self, attrs):
        accepted = attrs.get("accepted_quantity", 0)
        rejected = attrs.get("rejected_quantity", 0)
        if accepted < 0 or rejected < 0 or accepted + rejected <= 0:
            raise serializers.ValidationError("Accepted and rejected quantities must be nonnegative and total more than zero.")
        return attrs


class DeliverySerializer(serializers.ModelSerializer):
    purchase_order = serializers.PrimaryKeyRelatedField(
        queryset=PurchaseOrder.objects.select_related("purchase_request__material_request__project")
    )
    stock_location = serializers.PrimaryKeyRelatedField(read_only=True)
    site = serializers.PrimaryKeyRelatedField(
        source="purchase_order.purchase_request.material_request.site",
        read_only=True,
    )
    receiving_site = serializers.PrimaryKeyRelatedField(
        source="stock_location.site",
        read_only=True,
    )
    items = GoodsReceivedLineSerializer(many=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    received_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Delivery
        fields = (
            "id", "purchase_order", "site", "stock_location", "receiving_site",
            "delivery_note_number", "delivery_date", "status",
            "notes", "created_by", "received_by", "received_at", "items", "created_at", "updated_at",
        )
        read_only_fields = ("id", "status", "created_by", "received_by", "received_at", "created_at", "updated_at")

    def validate(self, attrs):
        order = attrs.get("purchase_order", getattr(self.instance, "purchase_order", None))
        delivery_date = attrs.get("delivery_date", getattr(self.instance, "delivery_date", None))
        items = attrs.get("items")
        if self.instance is not None:
            if self.instance.status != Delivery.Status.DRAFT:
                raise serializers.ValidationError("Only draft deliveries can be edited.")
            if order != self.instance.purchase_order:
                raise serializers.ValidationError({"purchase_order": "Purchase order cannot be changed."})
        if order is not None and order.status != PurchaseOrder.Status.ISSUED:
            raise serializers.ValidationError({"purchase_order": "Deliveries can only be recorded against issued purchase orders."})
        if order is not None and delivery_date and delivery_date < order.order_date:
            raise serializers.ValidationError({"delivery_date": "Delivery date cannot be before the purchase order date."})
        if items is not None:
            if not items:
                raise serializers.ValidationError({"items": "Add at least one goods received line."})
            seen = set()
            for index, item in enumerate(items):
                order_line = item["purchase_order_line"]
                if order_line.purchase_order_id != getattr(order, "pk", None):
                    raise serializers.ValidationError({"items": {index: {"purchase_order_line": "Line must belong to the selected purchase order."}}})
                if order_line.pk in seen:
                    raise serializers.ValidationError({"items": {index: {"purchase_order_line": "A purchase order line can only appear once per delivery."}}})
                seen.add(order_line.pk)
                received = GoodsReceivedLine.objects.filter(
                    purchase_order_line=order_line,
                    delivery__status=Delivery.Status.RECEIVED,
                ).aggregate(
                    accepted=Sum("accepted_quantity"), rejected=Sum("rejected_quantity")
                )
                total_received = (received["accepted"] or 0) + (received["rejected"] or 0)
                proposed = item["accepted_quantity"] + item["rejected_quantity"]
                if total_received + proposed > order_line.quantity:
                    raise serializers.ValidationError({"items": {index: {"accepted_quantity": "Receipt exceeds the purchase order quantity remaining."}}})
        return attrs

    def _save_items(self, delivery, items):
        for item in items:
            order_line = item["purchase_order_line"]
            GoodsReceivedLine.objects.create(
                delivery=delivery,
                purchase_order_line=order_line,
                material=order_line.material,
                material_name=order_line.material_name,
                unit_of_measure=order_line.unit_of_measure,
                accepted_quantity=item["accepted_quantity"],
                rejected_quantity=item["rejected_quantity"],
                notes=item.get("notes", ""),
            )

    def create(self, validated_data):
        items = validated_data.pop("items")
        delivery = Delivery.objects.create(**validated_data)
        self._save_items(delivery, items)
        return delivery

    def update(self, instance, validated_data):
        items = validated_data.pop("items", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if items is not None:
            instance.items.all().delete()
            self._save_items(instance, items)
        return instance
