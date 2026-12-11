from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import Material, MaterialAllocation, StockBalance, StockLocation, StockMovement


@admin.register(Material)
class MaterialAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "organization", "category", "unit_of_measure", "unit_cost", "status")
    list_filter = ("organization", "category", "status")
    search_fields = ("name", "code", "category", "description")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(StockLocation)
class StockLocationAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "organization", "project", "site", "location_type", "is_active")
    list_filter = ("organization", "project", "site", "location_type", "is_active")
    search_fields = ("name", "code", "address", "site__name", "site__code")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(StockBalance)
class StockBalanceAdmin(admin.ModelAdmin):
    list_display = ("material", "location", "quantity_on_hand", "updated_at")
    list_filter = ("location__organization", "location")
    search_fields = ("material__name", "material__code", "location__name")
    readonly_fields = ("id", "material", "location", "quantity_on_hand", "updated_at")


@admin.register(MaterialAllocation)
class MaterialAllocationAdmin(admin.ModelAdmin):
    list_display = ("project", "site", "material", "source_location", "destination_location", "allocated_quantity", "remaining_quantity", "created_at")
    list_filter = ("project__organization", "project", "site", "created_at")
    search_fields = ("project__name", "site__name", "site__code", "material__name", "material__code", "notes")
    readonly_fields = tuple(field.name for field in MaterialAllocation._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("created_at", "movement_type", "material", "quantity", "from_location", "to_location", "created_by")
    list_filter = ("movement_type", "created_at", "material__organization")
    search_fields = ("material__name", "material__code", "reference", "notes")
    readonly_fields = tuple(field.name for field in StockMovement._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
