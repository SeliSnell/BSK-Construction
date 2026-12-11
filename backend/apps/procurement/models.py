import uuid

from django.conf import settings
from django.db import models

from apps.organizations.models import Organization
from apps.projects.models import Project, Task, WorkPackage


class Supplier(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="suppliers",
    )
    code = models.CharField(max_length=60, blank=True)
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                condition=models.Q(code__gt=""),
                name="unique_supplier_code_per_organization",
            ),
        ]

    def __str__(self):
        return self.name


class MaterialRequest(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        RETURNED = "returned", "Returned for revision"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="material_requests",
    )
    site = models.ForeignKey(
        "projects.Site",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="material_requests",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_requests",
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_requests",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="material_requests",
    )
    need_by = models.DateField(null=True, blank=True)
    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.NORMAL,
    )
    purpose = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_material_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewer_comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.project}: material request {self.pk}"


class MaterialRequestLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey(
        MaterialRequest,
        on_delete=models.CASCADE,
        related_name="items",
    )
    material = models.ForeignKey(
        "inventory.Material",
        on_delete=models.PROTECT,
        related_name="request_lines",
    )
    material_name = models.CharField(max_length=200)
    unit_of_measure = models.CharField(max_length=50)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="material_request_line_quantity_positive",
            ),
        ]

    def __str__(self):
        return f"{self.material_name}: {self.quantity} {self.unit_of_measure}"


class PurchaseRequest(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        RETURNED = "returned", "Returned for revision"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    material_request = models.OneToOneField(
        MaterialRequest,
        on_delete=models.PROTECT,
        related_name="purchase_request",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_purchase_requests",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    notes = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_purchase_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewer_comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    @property
    def project(self):
        return self.material_request.project

    @property
    def project_id(self):
        return self.material_request.project_id

    def __str__(self):
        return f"Purchase request from {self.material_request}"


class PurchaseRequestLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_request = models.ForeignKey(
        PurchaseRequest,
        on_delete=models.CASCADE,
        related_name="items",
    )
    material_request_line = models.OneToOneField(
        MaterialRequestLine,
        on_delete=models.PROTECT,
        related_name="purchase_request_line",
    )
    material = models.ForeignKey(
        "inventory.Material",
        on_delete=models.PROTECT,
        related_name="purchase_request_lines",
    )
    material_name = models.CharField(max_length=200)
    unit_of_measure = models.CharField(max_length=50)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    estimated_unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="purchase_request_line_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(estimated_unit_cost__gte=0),
                name="purchase_request_line_cost_nonnegative",
            ),
        ]

    def __str__(self):
        return f"{self.material_name}: {self.quantity} {self.unit_of_measure}"


class PurchaseOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_request = models.ForeignKey(
        PurchaseRequest,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    order_number = models.CharField(max_length=100)
    order_date = models.DateField()
    expected_delivery_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_purchase_orders",
    )
    issued_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-order_date", "order_number")
        constraints = [
            models.UniqueConstraint(
                fields=("supplier", "order_number"),
                name="unique_order_number_per_supplier",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expected_delivery_date__isnull=True)
                    | models.Q(expected_delivery_date__gte=models.F("order_date"))
                ),
                name="purchase_order_expected_date_valid",
            ),
        ]

    @property
    def project(self):
        return self.purchase_request.project

    @property
    def project_id(self):
        return self.purchase_request.project_id

    def __str__(self):
        return self.order_number


class PurchaseOrderLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    purchase_request_line = models.ForeignKey(
        PurchaseRequestLine,
        on_delete=models.PROTECT,
        related_name="purchase_order_lines",
    )
    material = models.ForeignKey(
        "inventory.Material",
        on_delete=models.PROTECT,
        related_name="purchase_order_lines",
    )
    material_name = models.CharField(max_length=200)
    unit_of_measure = models.CharField(max_length=50)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("purchase_order", "purchase_request_line"),
                name="unique_purchase_request_line_per_order",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="purchase_order_line_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0),
                name="purchase_order_line_price_nonnegative",
            ),
        ]

    @property
    def line_total(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return f"{self.material_name}: {self.quantity} {self.unit_of_measure}"


class Delivery(models.Model):
    """A physical shipment against an issued purchase order."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        RECEIVED = "received", "Received"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="deliveries"
    )
    stock_location = models.ForeignKey(
        "inventory.StockLocation", on_delete=models.PROTECT, null=True, blank=True,
        related_name="deliveries",
    )
    delivery_note_number = models.CharField(max_length=100, blank=True)
    delivery_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_deliveries"
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="confirmed_deliveries",
    )
    received_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-delivery_date", "-created_at")

    @property
    def project(self):
        return self.purchase_order.project

    @property
    def project_id(self):
        return self.purchase_order.project_id

    @property
    def site(self):
        return self.purchase_order.purchase_request.material_request.site

    @property
    def receiving_site(self):
        if self.stock_location_id is None:
            return None
        return self.stock_location.site

    def __str__(self):
        return self.delivery_note_number or f"Delivery for {self.purchase_order}"


class GoodsReceivedLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="items")
    purchase_order_line = models.ForeignKey(
        PurchaseOrderLine, on_delete=models.PROTECT, related_name="goods_received_lines"
    )
    material = models.ForeignKey(
        "inventory.Material", on_delete=models.PROTECT, related_name="goods_received_lines"
    )
    material_name = models.CharField(max_length=200)
    unit_of_measure = models.CharField(max_length=50)
    accepted_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    rejected_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.UniqueConstraint(fields=("delivery", "purchase_order_line"), name="unique_po_line_per_delivery"),
            models.CheckConstraint(
                condition=(models.Q(accepted_quantity__gte=0) & models.Q(rejected_quantity__gte=0)),
                name="goods_received_quantities_nonnegative",
            ),
            models.CheckConstraint(
                condition=(models.Q(accepted_quantity__gt=0) | models.Q(rejected_quantity__gt=0)),
                name="goods_received_quantity_positive",
            ),
        ]

    @property
    def received_quantity(self):
        return self.accepted_quantity + self.rejected_quantity

    def __str__(self):
        return f"{self.material_name}: {self.received_quantity} {self.unit_of_measure}"
