from django.db.models import Sum
from rest_framework import serializers

from apps.organizations.models import Organization

from apps.inventory.models import Material
from apps.projects.models import Project, Site, Task, WorkPackage

from .models import (
    MaterialRequest,
    MaterialRequestLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequest,
    PurchaseRequestLine,
    Supplier,
)


class SupplierSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(queryset=Organization.objects.all())

    class Meta:
        model = Supplier
        fields = (
            "id", "organization", "code", "name", "contact_person", "email",
            "phone", "address", "notes", "status", "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        organization = attrs.get("organization", getattr(self.instance, "organization", None))
        code = attrs.get("code", getattr(self.instance, "code", ""))
        if organization is not None and code:
            existing = Supplier.objects.filter(organization=organization, code=code)
            if self.instance is not None:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError({"code": "This supplier code is already used in this organization."})
        return attrs


class MaterialRequestLineSerializer(serializers.ModelSerializer):
    material = serializers.PrimaryKeyRelatedField(
        queryset=Material.objects.filter(status=Material.Status.ACTIVE)
    )

    class Meta:
        model = MaterialRequestLine
        fields = (
            "id",
            "material",
            "material_name",
            "unit_of_measure",
            "quantity",
            "notes",
            "created_at",
        )
        read_only_fields = ("id", "material_name", "unit_of_measure", "created_at")

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Requested quantity must be greater than zero.")
        return value


class MaterialRequestSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.filter(is_active=True))
    site = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.all(), allow_null=True, required=False
    )
    work_package = serializers.PrimaryKeyRelatedField(
        queryset=WorkPackage.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    task = serializers.PrimaryKeyRelatedField(
        queryset=Task.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    items = MaterialRequestLineSerializer(many=True)
    requested_by = serializers.PrimaryKeyRelatedField(read_only=True)
    reviewed_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = MaterialRequest
        fields = (
            "id",
            "project",
            "site",
            "work_package",
            "task",
            "requested_by",
            "need_by",
            "priority",
            "purpose",
            "status",
            "items",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "reviewer_comment",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "requested_by",
            "status",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "reviewer_comment",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        site = attrs.get("site", getattr(self.instance, "site", None))
        work_package = attrs.get(
            "work_package", getattr(self.instance, "work_package", None)
        )
        task = attrs.get("task", getattr(self.instance, "task", None))
        items = attrs.get("items")

        if self.instance is not None and self.instance.status not in {
            MaterialRequest.Status.DRAFT,
            MaterialRequest.Status.RETURNED,
        }:
            raise serializers.ValidationError(
                {"status": "Only draft or returned material requests can be edited."}
            )
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError({"project": "Request project cannot be changed."})
        if site is not None:
            if site.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"site": "Site must belong to the request project."}
                )
            if (self.instance is None or self.instance.site_id != site.pk) and (
                site.status != Site.Status.ACTIVE
            ):
                raise serializers.ValidationError(
                    {"site": "Only active Sites can be assigned to new material requests."}
                )
        if work_package is not None and work_package.project_id != getattr(project, "pk", None):
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the request project."}
            )
        if task is not None:
            if task.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError({"task": "Task must belong to the request project."})
            if work_package is not None and task.work_package_id != work_package.pk:
                raise serializers.ValidationError(
                    {"task": "Task must belong to the selected work package."}
                )
        if items is not None:
            if not items:
                raise serializers.ValidationError({"items": "Add at least one material item."})
            for index, item in enumerate(items):
                material = item["material"]
                if material.organization_id != getattr(project, "organization_id", None):
                    raise serializers.ValidationError(
                        {"items": {index: {"material": "Material must belong to the project organization."}}}
                    )
        return attrs

    def _create_items(self, request, items):
        for item in items:
            material = item["material"]
            MaterialRequestLine.objects.create(
                request=request,
                material=material,
                material_name=material.name,
                unit_of_measure=material.unit_of_measure,
                quantity=item["quantity"],
                notes=item.get("notes", ""),
            )

    def create(self, validated_data):
        items = validated_data.pop("items")
        request = MaterialRequest.objects.create(**validated_data)
        self._create_items(request, items)
        return request

    def update(self, instance, validated_data):
        items = validated_data.pop("items", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if items is not None:
            instance.items.all().delete()
            self._create_items(instance, items)
        return instance


class PurchaseRequestLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseRequestLine
        fields = (
            "id", "material_request_line", "material", "material_name",
            "unit_of_measure", "quantity", "estimated_unit_cost", "created_at",
        )
        read_only_fields = fields


class PurchaseRequestSerializer(serializers.ModelSerializer):
    material_request = serializers.PrimaryKeyRelatedField(
        queryset=MaterialRequest.objects.select_related("project__organization")
    )
    items = PurchaseRequestLineSerializer(many=True, read_only=True)
    site = serializers.PrimaryKeyRelatedField(
        source="material_request.site", read_only=True
    )
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    reviewed_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = PurchaseRequest
        fields = (
            "id", "material_request", "site", "created_by", "status", "notes", "items",
            "submitted_at", "reviewed_by", "reviewed_at", "reviewer_comment",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "created_by", "status", "items", "submitted_at", "reviewed_by",
            "reviewed_at", "reviewer_comment", "created_at", "updated_at",
        )

    def validate_material_request(self, value):
        if value.status != MaterialRequest.Status.APPROVED:
            raise serializers.ValidationError(
                "A purchase request can only be created from an approved material request."
            )
        if hasattr(value, "purchase_request"):
            raise serializers.ValidationError(
                "A purchase request already exists for this material request."
            )
        return value

    def validate(self, attrs):
        if (
            self.instance is not None
            and "material_request" in attrs
            and attrs["material_request"] != self.instance.material_request
        ):
            raise serializers.ValidationError(
                {"material_request": "Source material request cannot be changed."}
            )
        if self.instance is not None and self.instance.status not in {
            PurchaseRequest.Status.DRAFT,
            PurchaseRequest.Status.RETURNED,
        }:
            raise serializers.ValidationError(
                {"status": "Only draft or returned purchase requests can be edited."}
            )
        return attrs

    def create(self, validated_data):
        material_request = validated_data["material_request"]
        purchase_request = PurchaseRequest.objects.create(**validated_data)
        for source_line in material_request.items.select_related("material"):
            PurchaseRequestLine.objects.create(
                purchase_request=purchase_request,
                material_request_line=source_line,
                material=source_line.material,
                material_name=source_line.material_name,
                unit_of_measure=source_line.unit_of_measure,
                quantity=source_line.quantity,
                estimated_unit_cost=source_line.material.unit_cost,
            )
        return purchase_request


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    purchase_request_line = serializers.PrimaryKeyRelatedField(
        queryset=PurchaseRequestLine.objects.select_related(
            "purchase_request__material_request__project",
            "material",
        )
    )
    material = serializers.PrimaryKeyRelatedField(read_only=True)
    material_name = serializers.CharField(read_only=True)
    unit_of_measure = serializers.CharField(read_only=True)
    line_total = serializers.DecimalField(
        max_digits=20, decimal_places=2, read_only=True
    )

    class Meta:
        model = PurchaseOrderLine
        fields = (
            "id", "purchase_request_line", "material", "material_name",
            "unit_of_measure", "quantity", "unit_price", "line_total", "created_at",
        )
        read_only_fields = ("id", "material", "material_name", "unit_of_measure", "line_total", "created_at")

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Ordered quantity must be greater than zero.")
        return value

    def validate_unit_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Unit price cannot be negative.")
        return value


class PurchaseOrderSerializer(serializers.ModelSerializer):
    purchase_request = serializers.PrimaryKeyRelatedField(
        queryset=PurchaseRequest.objects.select_related(
            "material_request__project__organization"
        )
    )
    supplier = serializers.PrimaryKeyRelatedField(queryset=Supplier.objects.all())
    site = serializers.PrimaryKeyRelatedField(
        source="purchase_request.material_request.site", read_only=True
    )
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    items = PurchaseOrderLineSerializer(many=True)

    class Meta:
        model = PurchaseOrder
        fields = (
            "id", "purchase_request", "site", "supplier", "order_number", "order_date",
            "expected_delivery_date", "status", "notes", "created_by", "issued_at",
            "items", "created_at", "updated_at",
        )
        read_only_fields = ("id", "status", "created_by", "issued_at", "created_at", "updated_at")

    def validate(self, attrs):
        purchase_request = attrs.get(
            "purchase_request", getattr(self.instance, "purchase_request", None)
        )
        supplier = attrs.get("supplier", getattr(self.instance, "supplier", None))
        items = attrs.get("items")
        order_date = attrs.get("order_date", getattr(self.instance, "order_date", None))
        expected_date = attrs.get(
            "expected_delivery_date",
            getattr(self.instance, "expected_delivery_date", None),
        )

        if self.instance is not None:
            if self.instance.status != PurchaseOrder.Status.DRAFT:
                raise serializers.ValidationError(
                    {"status": "Only draft purchase orders can be edited."}
                )
            if purchase_request != self.instance.purchase_request:
                raise serializers.ValidationError(
                    {"purchase_request": "Purchase request cannot be changed."}
                )
        if purchase_request is not None and purchase_request.status != PurchaseRequest.Status.APPROVED:
            raise serializers.ValidationError(
                {"purchase_request": "Purchase orders require an approved purchase request."}
            )
        if supplier is not None and purchase_request is not None:
            if supplier.organization_id != purchase_request.project.organization_id:
                raise serializers.ValidationError(
                    {"supplier": "Supplier must belong to the purchase request organization."}
                )
            if supplier.status != Supplier.Status.ACTIVE:
                raise serializers.ValidationError(
                    {"supplier": "Inactive suppliers cannot be used for new purchase orders."}
                )
        order_number = attrs.get(
            "order_number", getattr(self.instance, "order_number", None)
        )
        if supplier is not None and order_number:
            existing_order_number = PurchaseOrder.objects.filter(
                supplier=supplier,
                order_number=order_number,
            )
            if self.instance is not None:
                existing_order_number = existing_order_number.exclude(pk=self.instance.pk)
            if existing_order_number.exists():
                raise serializers.ValidationError(
                    {"order_number": "This order number is already used for this supplier."}
                )
        if order_date and expected_date and expected_date < order_date:
            raise serializers.ValidationError(
                {"expected_delivery_date": "Expected delivery cannot be before the order date."}
            )
        if items is not None:
            if not items:
                raise serializers.ValidationError({"items": "Add at least one purchase order line."})
            seen = set()
            for index, item in enumerate(items):
                request_line = item["purchase_request_line"]
                if request_line.purchase_request_id != getattr(purchase_request, "pk", None):
                    raise serializers.ValidationError(
                        {"items": {index: {"purchase_request_line": "Line must belong to the selected purchase request."}}}
                    )
                if request_line.pk in seen:
                    raise serializers.ValidationError(
                        {"items": {index: {"purchase_request_line": "A request line can only appear once per order."}}}
                    )
                seen.add(request_line.pk)
                already_ordered = PurchaseOrderLine.objects.filter(
                    purchase_request_line=request_line,
                ).exclude(purchase_order__status=PurchaseOrder.Status.CANCELLED)
                if self.instance is not None:
                    already_ordered = already_ordered.exclude(purchase_order=self.instance)
                ordered_quantity = already_ordered.aggregate(total=Sum("quantity"))["total"] or 0
                if ordered_quantity + item["quantity"] > request_line.quantity:
                    raise serializers.ValidationError(
                        {"items": {index: {"quantity": "Ordered quantity exceeds the approved request quantity remaining."}}}
                    )
        return attrs

    def _create_items(self, purchase_order, items):
        for item in items:
            request_line = item["purchase_request_line"]
            PurchaseOrderLine.objects.create(
                purchase_order=purchase_order,
                purchase_request_line=request_line,
                material=request_line.material,
                material_name=request_line.material_name,
                unit_of_measure=request_line.unit_of_measure,
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            )

    def create(self, validated_data):
        items = validated_data.pop("items")
        purchase_order = PurchaseOrder.objects.create(**validated_data)
        self._create_items(purchase_order, items)
        return purchase_order

    def update(self, instance, validated_data):
        items = validated_data.pop("items", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if items is not None:
            instance.items.all().delete()
            self._create_items(instance, items)
        return instance
