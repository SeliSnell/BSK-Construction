from rest_framework import serializers

from apps.organizations.models import Organization
from apps.projects.models import Project, Site
from apps.procurement.models import PurchaseRequest, PurchaseRequestLine
from apps.procurement.models import Supplier

from .models import Material, MaterialAllocation, StockBalance, StockLocation, StockMovement
from .services import create_material_allocation, create_stock_movement


class MaterialSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(queryset=Organization.objects.all())
    supplier = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.all(), allow_null=True, required=False
    )
    supplier_name = serializers.CharField(
        source="supplier.name", read_only=True, default=None
    )

    class Meta:
        model = Material
        fields = (
            "id", "organization", "supplier", "supplier_name", "code", "name", "category",
            "description", "unit_of_measure", "unit_cost", "reorder_threshold",
            "status", "created_at", "updated_at",
        )
        read_only_fields = ("id", "supplier_name", "created_at", "updated_at")

    def validate(self, attrs):
        org = attrs.get("organization", getattr(self.instance, "organization", None))
        supplier = attrs.get("supplier", getattr(self.instance, "supplier", None))
        if supplier is not None and supplier.organization_id != getattr(org, "pk", None):
            raise serializers.ValidationError({"supplier": "Supplier must belong to the material organization."})
        code = attrs.get("code", getattr(self.instance, "code", ""))
        if org is not None and code:
            existing = Material.objects.filter(organization=org, code=code)
            if self.instance is not None:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError({"code": "This material code is already used in this organization."})
        unit_cost = attrs.get("unit_cost", getattr(self.instance, "unit_cost", 0))
        if unit_cost < 0:
            raise serializers.ValidationError({"unit_cost": "Unit cost cannot be negative."})
        reorder_threshold = attrs.get("reorder_threshold", getattr(self.instance, "reorder_threshold", 0))
        if reorder_threshold < 0:
            raise serializers.ValidationError({"reorder_threshold": "Reorder threshold cannot be negative."})
        return attrs


class StockLocationSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(queryset=Organization.objects.all())
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.all(),
        allow_null=True, required=False,
    )
    site = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.all(), allow_null=True, required=False
    )
    site_name = serializers.CharField(
        source="site.name", read_only=True, default=None
    )
    site_code = serializers.CharField(
        source="site.code", read_only=True, default=None
    )

    class Meta:
        model = StockLocation
        fields = (
            "id", "organization", "project", "site", "site_name", "site_code",
            "code", "name", "location_type",
            "address", "is_active", "created_at", "updated_at",
        )
        read_only_fields = ("id", "site_name", "site_code", "created_at", "updated_at")

    def validate(self, attrs):
        organization = attrs.get("organization", getattr(self.instance, "organization", None))
        project = attrs.get("project", getattr(self.instance, "project", None))
        site = attrs.get("site", getattr(self.instance, "site", None))
        if project is not None and project.organization_id != getattr(organization, "pk", None):
            raise serializers.ValidationError({"project": "Project must belong to the stock location organization."})
        if site is not None:
            if project is None or site.project_id != project.pk:
                raise serializers.ValidationError(
                    {"site": "Site must belong to the stock location project."}
                )
            if (self.instance is None or self.instance.site_id != site.pk) and (
                site.status != Site.Status.ACTIVE
            ):
                raise serializers.ValidationError(
                    {"site": "Only active Sites can be assigned to new stock locations."}
                )
        if self.instance is not None:
            if (
                organization != self.instance.organization
                or project != self.instance.project
                or site != self.instance.site
            ):
                raise serializers.ValidationError(
                    "Stock location organization, project, and Site scope cannot be changed."
                )
        code = attrs.get("code", getattr(self.instance, "code", ""))
        if organization is not None and code:
            duplicates = StockLocation.objects.filter(organization=organization, code=code)
            if self.instance is not None:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError({"code": "This stock location code is already used in the organization."})
        if attrs.get("is_active") is False and self.instance is not None:
            if self.instance.balances.filter(quantity_on_hand__gt=0).exists():
                raise serializers.ValidationError({"is_active": "A location with stock on hand cannot be deactivated."})
        return attrs


class StockBalanceSerializer(serializers.ModelSerializer):
    material_name = serializers.CharField(source="material.name", read_only=True)
    material_code = serializers.CharField(source="material.code", read_only=True)
    unit_of_measure = serializers.CharField(source="material.unit_of_measure", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = StockBalance
        fields = (
            "id", "material", "material_name", "material_code", "unit_of_measure",
            "location", "location_name", "quantity_on_hand", "updated_at",
        )


class MaterialAllocationSerializer(serializers.ModelSerializer):
    transfer_movement = serializers.SerializerMethodField()
    material_name = serializers.CharField(source="material.name", read_only=True)
    material_code = serializers.CharField(source="material.code", read_only=True)
    unit_of_measure = serializers.CharField(source="material.unit_of_measure", read_only=True)
    source_location_name = serializers.CharField(source="source_location.name", read_only=True)
    destination_location_name = serializers.CharField(source="destination_location.name", read_only=True)
    site = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.all(), allow_null=True, required=False
    )
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    purchase_request_line = serializers.PrimaryKeyRelatedField(
        queryset=PurchaseRequestLine.objects.select_related(
            "purchase_request__material_request__project", "material"
        ),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = MaterialAllocation
        fields = (
            "id", "project", "site", "material", "source_location", "destination_location",
            "purchase_request_line", "allocated_quantity", "remaining_quantity", "notes", "created_by",
            "created_at", "transfer_movement", "material_name", "material_code", "unit_of_measure",
            "source_location_name", "destination_location_name",
        )
        read_only_fields = ("id", "remaining_quantity", "created_by", "created_at", "transfer_movement")

    def get_transfer_movement(self, allocation):
        movement = allocation.stock_movements.filter(
            movement_type=StockMovement.MovementType.TRANSFER
        ).order_by("created_at").first()
        return str(movement.pk) if movement else None

    def validate(self, attrs):
        project = attrs.get("project")
        material = attrs.get("material")
        source = attrs.get("source_location")
        destination = attrs.get("destination_location")
        quantity = attrs.get("allocated_quantity")
        request_line = attrs.get("purchase_request_line")
        site = attrs.get("site")
        if project is not None and material is not None and material.organization_id != project.organization_id:
            raise serializers.ValidationError({"material": "Material must belong to the project organization."})
        if request_line is not None:
            if request_line.purchase_request.material_request.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError({"purchase_request_line": "Request line must trace to the selected project."})
            if request_line.material_id != getattr(material, "pk", None):
                raise serializers.ValidationError({"purchase_request_line": "Request line material must match the allocated material."})
            if request_line.purchase_request.status != PurchaseRequest.Status.APPROVED:
                raise serializers.ValidationError({"purchase_request_line": "Allocation can only reference an approved purchase request line."})
            requested_site = request_line.purchase_request.material_request.site
            if site is None and requested_site is not None:
                site = requested_site
                attrs["site"] = site
            elif requested_site is not None and site != requested_site:
                raise serializers.ValidationError(
                    {"site": "Allocation Site must match the source material request Site."}
                )
        if site is None and destination is not None:
            site = destination.site
            if site is not None:
                attrs["site"] = site
        if site is not None:
            if site.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"site": "Site must belong to the allocation project."}
                )
            if site.status != Site.Status.ACTIVE:
                raise serializers.ValidationError(
                    {"site": "Only active Sites can receive new allocations."}
                )
        for location in (source, destination):
            if location is not None:
                if location.organization_id != getattr(project, "organization_id", None):
                    raise serializers.ValidationError({"location": "Stock locations must belong to the project organization."})
                if not location.is_active:
                    raise serializers.ValidationError({"location": "Inactive stock locations cannot be allocated."})
        if source is not None and source.project_id not in {None, getattr(project, "pk", None)}:
            raise serializers.ValidationError({"source_location": "Source stock cannot be taken from another project's location."})
        if destination is not None and destination.project_id != getattr(project, "pk", None):
            raise serializers.ValidationError({"destination_location": "Destination must be a stock location assigned to this project."})
        if destination is not None and destination.site_id is not None and destination.site_id != getattr(site, "pk", None):
            raise serializers.ValidationError(
                {"destination_location": "Destination location Site must match the allocation Site."}
            )
        if source is not None and destination is not None and source.pk == destination.pk:
            raise serializers.ValidationError({"destination_location": "Source and destination locations must differ."})
        if quantity is not None and quantity <= 0:
            raise serializers.ValidationError({"allocated_quantity": "Allocation quantity must be greater than zero."})
        return attrs

    def create(self, validated_data):
        quantity = validated_data.pop("allocated_quantity")
        return create_material_allocation(
            actor=self.context["request"].user, quantity=quantity, **validated_data
        )


class StockMovementSerializer(serializers.ModelSerializer):
    from_location = serializers.PrimaryKeyRelatedField(
        queryset=StockLocation.objects.all(), allow_null=True, required=False
    )
    to_location = serializers.PrimaryKeyRelatedField(
        queryset=StockLocation.objects.all(), allow_null=True, required=False
    )
    goods_received_line = serializers.PrimaryKeyRelatedField(read_only=True)
    allocation = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = StockMovement
        fields = (
            "id", "movement_type", "material", "from_location", "to_location",
            "quantity", "reference", "notes", "goods_received_line", "created_by",
            "created_by_name", "created_at",
            "allocation",
        )
        read_only_fields = (
            "id", "goods_received_line", "created_by", "created_by_name", "created_at",
        )

    def get_created_by_name(self, obj):
        user = obj.created_by
        if user is None:
            return None
        return f"{user.first_name} {user.last_name}".strip() or user.username

    def validate(self, attrs):
        movement_type = attrs.get("movement_type")
        material = attrs.get("material")
        source = attrs.get("from_location")
        destination = attrs.get("to_location")
        if movement_type == StockMovement.MovementType.RECEIPT:
            raise serializers.ValidationError({"movement_type": "Receipt movements are created by confirming a delivery."})
        if movement_type == StockMovement.MovementType.CONSUMPTION:
            raise serializers.ValidationError({"movement_type": "Consumption movements are created from project material consumption records."})
        if movement_type == StockMovement.MovementType.TRANSFER:
            if source is None or destination is None:
                raise serializers.ValidationError("Transfers require both source and destination locations.")
            if source == destination:
                raise serializers.ValidationError({"to_location": "A transfer must use different locations."})
        elif movement_type == StockMovement.MovementType.ADJUSTMENT_IN:
            if source is not None or destination is None:
                raise serializers.ValidationError("Positive adjustments require only a destination location.")
        elif movement_type == StockMovement.MovementType.ADJUSTMENT_OUT:
            if source is None or destination is not None:
                raise serializers.ValidationError("Negative adjustments require only a source location.")
        for location in (source, destination):
            if location is not None and material is not None and location.organization_id != material.organization_id:
                raise serializers.ValidationError({"location": "Material and locations must belong to the same organization."})
        if movement_type == StockMovement.MovementType.TRANSFER and (
            (source is not None and source.location_type == StockLocation.LocationType.SITE)
            or (destination is not None and destination.location_type == StockLocation.LocationType.SITE)
        ):
            raise serializers.ValidationError({"movement_type": "Use the project allocation endpoint for transfers involving a project site."})
        quantity = attrs.get("quantity")
        if quantity is not None and quantity <= 0:
            raise serializers.ValidationError({"quantity": "Movement quantity must be greater than zero."})
        if movement_type in {StockMovement.MovementType.ADJUSTMENT_IN, StockMovement.MovementType.ADJUSTMENT_OUT}:
            if not attrs.get("notes", "").strip() and not attrs.get("reference", "").strip():
                raise serializers.ValidationError({"notes": "Stock adjustments require a reason or reference."})
        return attrs

    def create(self, validated_data):
        return create_stock_movement(actor=self.context["request"].user, **validated_data)
