from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import MaterialAllocation, StockBalance, StockLocation, StockMovement


@transaction.atomic
def create_stock_movement(*, movement_type, material, quantity, actor, from_location=None,
                          to_location=None, reference="", notes="", goods_received_line=None,
                          allocation=None):
    if quantity <= 0:
        raise ValidationError({"quantity": "Movement quantity must be greater than zero."})
    locations = [location for location in (from_location, to_location) if location is not None]
    if not locations or any(location.organization_id != material.organization_id for location in locations):
        raise ValidationError({"location": "Material and stock locations must belong to the same organization."})
    if len({location.pk for location in locations}) != len(locations):
        raise ValidationError({"to_location": "A transfer must use different source and destination locations."})

    # Lock location rows in a stable order. This also serializes first-time balance creation.
    location_ids = sorted((location.pk for location in locations), key=str)
    locked_locations = {
        location.pk: location
        for location in StockLocation.objects.select_for_update().filter(pk__in=location_ids)
    }
    if len(locked_locations) != len(location_ids):
        raise ValidationError({"location": "Stock location no longer exists."})
    from_location = locked_locations.get(getattr(from_location, "pk", None))
    to_location = locked_locations.get(getattr(to_location, "pk", None))
    if any(not location.is_active for location in locked_locations.values()):
        raise ValidationError({"location": "Inactive stock locations cannot be used for movements."})

    source_balance = None
    destination_balance = None
    if from_location is not None:
        source_balance, _ = StockBalance.objects.get_or_create(
            location=from_location, material=material, defaults={"quantity_on_hand": 0}
        )
        source_balance = StockBalance.objects.select_for_update().get(pk=source_balance.pk)
        if source_balance.quantity_on_hand < quantity:
            raise ValidationError({"quantity": "Movement exceeds the available stock at the source location."})
    if to_location is not None:
        destination_balance, _ = StockBalance.objects.get_or_create(
            location=to_location, material=material, defaults={"quantity_on_hand": 0}
        )
        destination_balance = StockBalance.objects.select_for_update().get(pk=destination_balance.pk)

    movement = StockMovement.objects.create(
        movement_type=movement_type,
        material=material,
        from_location=from_location,
        to_location=to_location,
        quantity=quantity,
        reference=reference,
        notes=notes,
        goods_received_line=goods_received_line,
        allocation=allocation,
        created_by=actor,
    )
    if source_balance is not None:
        StockBalance.objects.filter(pk=source_balance.pk).update(
            quantity_on_hand=F("quantity_on_hand") - quantity, updated_at=timezone.now()
        )
    if destination_balance is not None:
        StockBalance.objects.filter(pk=destination_balance.pk).update(
            quantity_on_hand=F("quantity_on_hand") + quantity, updated_at=timezone.now()
        )
    return movement


@transaction.atomic
def create_material_allocation(*, project, material, source_location, destination_location,
                               quantity, actor, notes="", purchase_request_line=None,
                               site=None):
    allocation = MaterialAllocation.objects.create(
        project=project,
        site=site,
        material=material,
        purchase_request_line=purchase_request_line,
        source_location=source_location,
        destination_location=destination_location,
        allocated_quantity=quantity,
        remaining_quantity=quantity,
        notes=notes,
        created_by=actor,
    )
    create_stock_movement(
        movement_type=StockMovement.MovementType.TRANSFER,
        material=material,
        quantity=quantity,
        actor=actor,
        from_location=source_location,
        to_location=destination_location,
        reference=f"allocation:{allocation.pk}",
        notes=notes,
        allocation=allocation,
    )
    return allocation


@transaction.atomic
def consume_material_allocation(*, allocation, quantity, actor, reference="", notes=""):
    allocation = MaterialAllocation.objects.select_for_update().select_related(
        "material", "destination_location"
    ).get(pk=allocation.pk)
    if quantity <= 0:
        raise ValidationError({"quantity": "Consumption quantity must be greater than zero."})
    if quantity > allocation.remaining_quantity:
        raise ValidationError({"quantity": "Consumption exceeds the unconsumed project allocation."})
    movement = create_stock_movement(
        movement_type=StockMovement.MovementType.CONSUMPTION,
        material=allocation.material,
        quantity=quantity,
        actor=actor,
        from_location=allocation.destination_location,
        reference=reference,
        notes=notes,
        allocation=allocation,
    )
    allocation.remaining_quantity -= quantity
    allocation.save(update_fields=("remaining_quantity",))
    return movement
