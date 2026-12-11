from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import (
    MaterialRequest,
    MaterialRequestLine,
    Delivery,
    GoodsReceivedLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequest,
    PurchaseRequestLine,
    Supplier,
)


class MaterialRequestLineInline(admin.TabularInline):
    model = MaterialRequestLine
    extra = 0
    fields = ("material", "material_name", "unit_of_measure", "quantity", "notes")
    readonly_fields = ("material_name", "unit_of_measure")


class PurchaseRequestLineInline(admin.TabularInline):
    model = PurchaseRequestLine
    extra = 0
    fields = (
        "material_request_line", "material", "material_name", "unit_of_measure",
        "quantity", "estimated_unit_cost",
    )
    readonly_fields = fields


class PurchaseOrderLineInline(admin.TabularInline):
    model = PurchaseOrderLine
    extra = 0
    fields = (
        "purchase_request_line", "material", "material_name", "unit_of_measure",
        "quantity", "unit_price",
    )
    readonly_fields = fields


class GoodsReceivedLineInline(admin.TabularInline):
    model = GoodsReceivedLine
    extra = 0
    fields = (
        "purchase_order_line", "material", "material_name", "unit_of_measure",
        "accepted_quantity", "rejected_quantity", "notes",
    )
    readonly_fields = fields


@admin.register(Delivery)
class DeliveryAdmin(AuditTrackedModelAdmin):
    list_display = ("delivery_note_number", "purchase_order", "site", "receiving_site", "delivery_date", "status", "received_by")
    list_filter = ("status", "delivery_date", "purchase_order__supplier__organization", "purchase_order__purchase_request__material_request__site", "stock_location__site")
    search_fields = ("delivery_note_number", "purchase_order__order_number", "purchase_order__purchase_request__material_request__site__name", "stock_location__site__name", "notes")
    readonly_fields = ("id", "status", "stock_location", "created_by", "received_by", "received_at", "created_at", "updated_at")
    inlines = (GoodsReceivedLineInline,)


@admin.register(MaterialRequest)
class MaterialRequestAdmin(AuditTrackedModelAdmin):
    list_display = ("project", "site", "requested_by", "need_by", "priority", "status", "created_at")
    list_filter = ("status", "priority", "project__organization", "site")
    search_fields = ("project__name", "site__name", "site__code", "requested_by__username", "purpose", "reviewer_comment")
    readonly_fields = (
        "id", "requested_by", "submitted_at", "reviewed_by", "reviewed_at",
        "created_at", "updated_at",
    )
    inlines = (MaterialRequestLineInline,)


@admin.register(PurchaseRequest)
class PurchaseRequestAdmin(AuditTrackedModelAdmin):
    list_display = ("material_request", "created_by", "status", "submitted_at", "reviewed_by")
    list_filter = ("status", "material_request__project__organization")
    search_fields = ("material_request__project__name", "created_by__username", "notes")
    readonly_fields = (
        "id", "created_by", "status", "submitted_at", "reviewed_by", "reviewed_at",
        "created_at", "updated_at",
    )
    inlines = (PurchaseRequestLineInline,)


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(AuditTrackedModelAdmin):
    list_display = ("order_number", "supplier", "purchase_request", "order_date", "status")
    list_filter = ("status", "supplier__organization", "order_date")
    search_fields = ("order_number", "supplier__name", "purchase_request__material_request__project__name")
    readonly_fields = (
        "id", "created_by", "status", "issued_at", "created_at", "updated_at",
    )
    inlines = (PurchaseOrderLineInline,)


@admin.register(Supplier)
class SupplierAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "organization", "contact_person", "phone", "status")
    list_filter = ("organization", "status")
    search_fields = ("name", "code", "contact_person", "email", "phone")
    readonly_fields = ("id", "created_at", "updated_at")
