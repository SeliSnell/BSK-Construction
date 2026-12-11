import uuid

from django.conf import settings
from django.db import models

from apps.organizations.models import Organization


class Material(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="materials",
    )
    supplier = models.ForeignKey(
        "procurement.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="materials",
    )
    code = models.CharField(max_length=60, blank=True)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    unit_of_measure = models.CharField(max_length=50)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    reorder_threshold = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                condition=models.Q(code__gt=""),
                name="unique_material_code_per_organization",
            ),
            models.CheckConstraint(condition=models.Q(unit_cost__gte=0), name="material_unit_cost_nonnegative"),
            models.CheckConstraint(condition=models.Q(reorder_threshold__gte=0), name="material_reorder_threshold_nonnegative"),
        ]

    def __str__(self):
        return self.name


class StockLocation(models.Model):
    class LocationType(models.TextChoices):
        WAREHOUSE = "warehouse", "Warehouse"
        SITE = "site", "Project site"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="stock_locations"
    )
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, null=True, blank=True,
        related_name="stock_locations",
    )
    site = models.ForeignKey(
        "projects.Site",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_locations",
    )
    code = models.CharField(max_length=60, blank=True)
    name = models.CharField(max_length=200)
    location_type = models.CharField(
        max_length=20, choices=LocationType.choices, default=LocationType.WAREHOUSE
    )
    address = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"), condition=models.Q(code__gt=""),
                name="unique_stock_location_code_per_org",
            ),
        ]

    def __str__(self):
        return self.name


class StockBalance(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    location = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, related_name="balances"
    )
    material = models.ForeignKey(
        Material, on_delete=models.PROTECT, related_name="stock_balances"
    )
    quantity_on_hand = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("material__name", "location__name")
        constraints = [
            models.UniqueConstraint(fields=("location", "material"), name="unique_material_balance_per_location"),
            models.CheckConstraint(condition=models.Q(quantity_on_hand__gte=0), name="stock_balance_nonnegative"),
        ]

    def __str__(self):
        return f"{self.material} at {self.location}: {self.quantity_on_hand}"


class MaterialAllocation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="material_allocations"
    )
    site = models.ForeignKey(
        "projects.Site",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="material_allocations",
    )
    material = models.ForeignKey(
        Material, on_delete=models.PROTECT, related_name="project_allocations"
    )
    purchase_request_line = models.ForeignKey(
        "procurement.PurchaseRequestLine", on_delete=models.PROTECT, null=True, blank=True,
        related_name="material_allocations",
    )
    source_location = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, related_name="allocations_from"
    )
    destination_location = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, related_name="project_allocations"
    )
    allocated_quantity = models.DecimalField(max_digits=14, decimal_places=3)
    remaining_quantity = models.DecimalField(max_digits=14, decimal_places=3)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="material_allocations"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(condition=models.Q(allocated_quantity__gt=0), name="allocation_quantity_positive"),
            models.CheckConstraint(
                condition=models.Q(remaining_quantity__gte=0) & models.Q(remaining_quantity__lte=models.F("allocated_quantity")),
                name="allocation_remaining_within_allocated",
            ),
            models.CheckConstraint(
                condition=~models.Q(source_location=models.F("destination_location")),
                name="allocation_locations_differ",
            ),
        ]

    def __str__(self):
        return f"{self.material} allocation to {self.project} ({self.remaining_quantity} remaining)"


class StockMovement(models.Model):
    class MovementType(models.TextChoices):
        RECEIPT = "receipt", "Goods receipt"
        TRANSFER = "transfer", "Transfer"
        CONSUMPTION = "consumption", "Project consumption"
        ADJUSTMENT_IN = "adjustment_in", "Positive adjustment"
        ADJUSTMENT_OUT = "adjustment_out", "Negative adjustment"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    material = models.ForeignKey(
        Material, on_delete=models.PROTECT, related_name="stock_movements"
    )
    from_location = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, null=True, blank=True,
        related_name="outgoing_movements",
    )
    to_location = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, null=True, blank=True,
        related_name="incoming_movements",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    reference = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    goods_received_line = models.OneToOneField(
        "procurement.GoodsReceivedLine", on_delete=models.PROTECT,
        null=True, blank=True, related_name="stock_movement",
    )
    allocation = models.ForeignKey(
        MaterialAllocation, on_delete=models.PROTECT, null=True, blank=True,
        related_name="stock_movements",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="stock_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="stock_movement_quantity_positive"),
            models.CheckConstraint(
                condition=(
                    models.Q(movement_type="receipt", from_location__isnull=True, to_location__isnull=False)
                    | models.Q(movement_type="transfer", from_location__isnull=False, to_location__isnull=False)
                    | models.Q(movement_type="consumption", from_location__isnull=False, to_location__isnull=True)
                    | models.Q(movement_type="adjustment_in", from_location__isnull=True, to_location__isnull=False)
                    | models.Q(movement_type="adjustment_out", from_location__isnull=False, to_location__isnull=True)
                ),
                name="stock_movement_location_shape_valid",
            ),
            models.CheckConstraint(
                condition=(~models.Q(movement_type="transfer") | ~models.Q(from_location=models.F("to_location"))),
                name="stock_transfer_locations_differ",
            ),
            models.CheckConstraint(
                condition=(models.Q(movement_type="receipt", goods_received_line__isnull=False)
                           | (~models.Q(movement_type="receipt") & models.Q(goods_received_line__isnull=True))),
                name="stock_receipt_reference_valid",
            ),
        ]

    def __str__(self):
        return f"{self.get_movement_type_display()}: {self.material} x {self.quantity}"
