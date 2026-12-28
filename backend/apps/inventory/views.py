from django.db import transaction
from django.db.models import ProtectedError, Q
from rest_framework import mixins, status, viewsets
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from apps.projects.models import Project, Site
from config.api.responses import api_response

from .models import Material, MaterialAllocation, StockBalance, StockLocation, StockMovement
from .serializers import (
    MaterialSerializer,
    MaterialAllocationSerializer,
    StockBalanceSerializer,
    StockLocationSerializer,
    StockMovementSerializer,
)


def _organization_grants(user, codes):
    return RoleAssignment.objects.filter(
        user=user,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code__in=codes,
    )


def _scoped_organizations(user, codes):
    return _organization_grants(user, codes).values("organization_id")


def _has_project_grant(user, project, codes):
    return RoleAssignment.objects.filter(
        user=user,
        organization=project.organization,
        organization__is_active=True,
        role__is_active=True,
        role__permissions__code__in=codes,
    ).filter(Q(project_id__isnull=True) | Q(project_id=project.pk)).exists()


class MaterialPermission(BasePermission):
    message = "You do not have permission to access material catalogue records."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action = getattr(view, "action", None)
        is_write = action in {"create", "update", "partial_update", "destroy"}
        codes = ("inventory-manage",) if is_write else ("inventory-view", "inventory-manage", "materials-request")
        if action in {"retrieve", "update", "partial_update", "destroy"}:
            org_id = Material.objects.filter(pk=view.kwargs.get("pk")).values_list(
                "organization_id", flat=True
            ).first()
        else:
            org_id = request.data.get("organization") or request.query_params.get("organization")
        assignments = RoleAssignment.objects.filter(
            user=request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=codes,
        )
        if org_id:
            assignments = assignments.filter(organization_id=org_id)
        return assignments.exists()


class MaterialViewSet(viewsets.ModelViewSet):
    serializer_class = MaterialSerializer
    permission_classes = (MaterialPermission,)

    def get_queryset(self):
        queryset = Material.objects.select_related("organization", "supplier")
        filters = (
            ("organization", "organization_id"),
            ("supplier", "supplier_id"),
            ("category", "category"),
            ("status", "status"),
        )
        for param, field in filters:
            value = self.request.query_params.get(param)
            if value:
                queryset = queryset.filter(**{field: value})
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(category__icontains=search)
                | Q(description__icontains=search)
            )
        if self.request.user.is_superuser:
            return queryset
        org_ids = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=("inventory-view", "inventory-manage", "materials-request"),
        ).values("organization_id")
        return queryset.filter(organization_id__in=org_ids).distinct()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        material = serializer.save()
        record_model_change(
            actor=request.user,
            entity=material,
            action=AuditAction.CREATE,
            organization_id=material.organization_id,
        )
        return api_response(
            serializer.data,
            message="Material created.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        material = self.get_object()
        return api_response(self.get_serializer(material).data, message="Material record.")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        material = self.get_object()
        serializer = self.get_serializer(material, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(serializer.data, message="Material updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def perform_update(self, serializer):
        material = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=material,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=material.organization_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.organization_id,
        )
        instance.delete()

    def destroy(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                self.perform_destroy(self.get_object())
        except ProtectedError:
            return api_response(
                None,
                message="This material cannot be deleted because it is referenced by stock or procurement records. Mark it inactive instead.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return api_response(
            None,
            message="Material deleted.",
            status_code=status.HTTP_204_NO_CONTENT,
        )


class OrganizationInventoryPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        action_name = getattr(view, "action", None)
        write = action_name in {"create", "update", "partial_update", "destroy"}
        codes = ("inventory-manage",) if write else ("inventory-view", "inventory-manage")
        org_id = None
        if action_name == "create":
            org_id = request.data.get("organization")
        elif action_name in {"retrieve", "update", "partial_update", "destroy"}:
            obj = view.get_queryset().filter(pk=view.kwargs.get("pk")).first()
            if obj is not None:
                org_id = getattr(obj, "organization_id", None)
                if org_id is None and hasattr(obj, "location_id"):
                    org_id = obj.location.organization_id
                if org_id is None and hasattr(obj, "material_id"):
                    org_id = obj.material.organization_id
        grants = _organization_grants(request.user, codes)
        if org_id:
            grants = grants.filter(organization_id=org_id)
        return grants.exists()


class StockLocationPermission(BasePermission):
    message = "You do not have permission to access stock locations."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        action_name = getattr(view, "action", None)
        write = action_name in {"create", "update", "partial_update", "destroy"}
        organization_id = None
        if action_name == "create":
            organization_id = request.data.get("organization")
        elif action_name == "list":
            organization_id = request.query_params.get("organization")
        if action_name in {"retrieve", "update", "partial_update", "destroy"}:
            organization_id = StockLocation.objects.filter(
                pk=view.kwargs.get("pk")
            ).values_list("organization_id", flat=True).first()

        codes = ("inventory-manage",) if write else ("inventory-view", "inventory-manage")
        grants = _organization_grants(request.user, codes)
        if organization_id:
            grants = grants.filter(organization_id=organization_id)
        if grants.exists():
            return True
        if write or action_name not in {"list", "retrieve"}:
            return False

        project_id = request.query_params.get("project")
        site_id = request.query_params.get("site")
        if not project_id and site_id:
            site = Site.objects.filter(pk=site_id).select_related("project").first()
            project_id = site.project_id if site is not None else None
        project = Project.objects.filter(pk=project_id).first() if project_id else None
        if project is None or (
            organization_id and str(project.organization_id) != str(organization_id)
        ):
            return False
        return _has_project_grant(request.user, project, ("goods-receive",))


class StockLocationViewSet(viewsets.ModelViewSet):
    serializer_class = StockLocationSerializer
    permission_classes = (StockLocationPermission,)

    def get_queryset(self):
        queryset = StockLocation.objects.select_related("organization", "project", "site")
        for parameter, field in (("organization", "organization_id"), ("location_type", "location_type"), ("is_active", "is_active")):
            value = self.request.query_params.get(parameter)
            if value:
                queryset = queryset.filter(**{field: value})
        project_id = self.request.query_params.get("project")
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(site_id=site_id)
            if not project_id:
                site = Site.objects.filter(pk=site_id).only("project_id").first()
                project_id = site.project_id if site is not None else None
        if project_id:
            queryset = queryset.filter(Q(project_id=project_id) | Q(project__isnull=True))
        if self.request.user.is_superuser:
            return queryset
        inventory_locations = queryset.filter(
            organization_id__in=_scoped_organizations(
                self.request.user, ("inventory-view", "inventory-manage")
            )
        )
        project = Project.objects.filter(pk=project_id).first() if project_id else None
        if project and _has_project_grant(self.request.user, project, ("goods-receive",)):
            receiver_locations = queryset.filter(organization_id=project.organization_id)
            return (inventory_locations | receiver_locations).distinct()
        return inventory_locations

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        location = serializer.save()
        record_model_change(actor=request.user, entity=location, action=AuditAction.CREATE, organization_id=location.organization_id, project_id=location.project_id)
        return api_response(self.get_serializer(location).data, message="Stock location created.", status_code=status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        location = self.get_object()
        return api_response(self.get_serializer(location).data, message="Stock location.")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        location = self.get_object()
        serializer = self.get_serializer(location, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_model_change(actor=request.user, entity=location, action=AuditAction.UPDATE, changed_fields=list(serializer.validated_data.keys()), organization_id=location.organization_id, project_id=location.project_id)
        return api_response(serializer.data, message="Stock location updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        location = self.get_object()
        if location.balances.exists() or location.incoming_movements.exists() or location.outgoing_movements.exists():
            return api_response(None, message="Stock locations referenced by balances or movements cannot be deleted; deactivate the location instead.", status_code=status.HTTP_400_BAD_REQUEST)
        record_model_change(actor=request.user, entity=location, action=AuditAction.DELETE, organization_id=location.organization_id, project_id=location.project_id)
        location.delete()
        return api_response(None, message="Stock location deleted.", status_code=status.HTTP_204_NO_CONTENT)


class StockBalancePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return _organization_grants(request.user, ("inventory-view", "inventory-manage")).exists()


class StockBalanceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StockBalanceSerializer
    permission_classes = (StockBalancePermission,)

    def get_queryset(self):
        queryset = StockBalance.objects.select_related("material", "location", "location__organization")
        for parameter, field in (("material", "material_id"), ("location", "location_id"), ("organization", "location__organization_id")):
            value = self.request.query_params.get(parameter)
            if value:
                queryset = queryset.filter(**{field: value})
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(location__site_id=site_id)
        if self.request.user.is_superuser:
            return queryset
        return queryset.filter(location__organization_id__in=_scoped_organizations(self.request.user, ("inventory-view", "inventory-manage")))


class MaterialAllocationPermission(BasePermission):
    message = "You do not have permission to access project material allocations."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        if getattr(view, "action", None) == "create":
            project = Project.objects.filter(pk=request.data.get("project")).first()
            if project is None:
                return _organization_grants(request.user, ("inventory-manage",)).exists()
            return _organization_grants(request.user, ("inventory-manage",)).filter(organization_id=project.organization_id).exists()
        if _organization_grants(request.user, ("inventory-view", "inventory-manage")).exists():
            return True
        project_id = request.query_params.get("project")
        site_id = request.query_params.get("site")
        if not project_id and site_id:
            site = Site.objects.filter(pk=site_id).select_related("project").first()
            project_id = site.project_id if site is not None else None
        if getattr(view, "action", None) == "retrieve":
            project_id = MaterialAllocation.objects.filter(
                pk=view.kwargs.get("pk")
            ).values_list("project_id", flat=True).first()
        if not project_id:
            return False
        project = Project.objects.filter(pk=project_id).first()
        if project is None:
            return False
        return RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "materials-consumption-view",
                "materials-consumption-manage",
            ),
        ).filter(Q(project_id__isnull=True) | Q(project_id=project.pk)).exists()

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        has_inventory_access = _organization_grants(
            request.user, ("inventory-view", "inventory-manage")
        ).filter(organization_id=obj.project.organization_id).exists()
        has_consumption_access = RoleAssignment.objects.filter(
            user=request.user,
            organization=obj.project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "materials-consumption-view",
                "materials-consumption-manage",
            ),
        ).filter(Q(project_id__isnull=True) | Q(project_id=obj.project_id)).exists()
        return has_inventory_access or has_consumption_access


class MaterialAllocationViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = MaterialAllocationSerializer
    permission_classes = (MaterialAllocationPermission,)

    def get_queryset(self):
        queryset = MaterialAllocation.objects.select_related(
            "project__organization", "site", "material", "source_location",
            "destination_location", "created_by"
        ).prefetch_related("stock_movements")
        for parameter, field in (("project", "project_id"), ("site", "site_id"), ("material", "material_id"), ("source_location", "source_location_id"), ("destination_location", "destination_location_id")):
            value = self.request.query_params.get(parameter)
            if value:
                queryset = queryset.filter(**{field: value})
        if self.request.user.is_superuser:
            return queryset
        consumption_grants = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "materials-consumption-view",
                "materials-consumption-manage",
            ),
        )
        return queryset.filter(
            Q(
                project__organization_id__in=_scoped_organizations(
                    self.request.user, ("inventory-view", "inventory-manage")
                )
            )
            | Q(
                project__organization_id__in=consumption_grants.filter(
                    project_id__isnull=True
                ).values("organization_id")
            )
            | Q(
                project_id__in=consumption_grants.filter(
                    project_id__isnull=False
                ).values("project_id")
            )
        ).distinct()

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        allocation = serializer.save()
        record_model_change(
            actor=request.user, entity=allocation, action=AuditAction.CREATE,
            organization_id=allocation.project.organization_id, project_id=allocation.project_id,
        )
        movement = allocation.stock_movements.get(movement_type=StockMovement.MovementType.TRANSFER)
        record_model_change(
            actor=request.user, entity=movement, action=AuditAction.CREATE,
            organization_id=allocation.project.organization_id, project_id=allocation.project_id,
        )
        return api_response(self.get_serializer(allocation).data, message="Material allocated to project.", status_code=status.HTTP_201_CREATED)


class StockMovementPermission(BasePermission):
    message = "You do not have permission to access stock movements."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        if getattr(view, "action", None) == "create":
            location_ids = [request.data.get("from_location"), request.data.get("to_location")]
            org_ids = StockLocation.objects.filter(pk__in=[value for value in location_ids if value]).values_list("organization_id", flat=True).distinct()
            return _organization_grants(request.user, ("inventory-manage",)).filter(organization_id__in=org_ids).exists()
        return _organization_grants(request.user, ("inventory-view", "inventory-manage")).exists()

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        return _organization_grants(request.user, ("inventory-view", "inventory-manage")).filter(organization_id=obj.material.organization_id).exists()


class StockMovementViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = StockMovementSerializer
    permission_classes = (StockMovementPermission,)

    def get_queryset(self):
        queryset = StockMovement.objects.select_related("material", "from_location", "to_location", "created_by", "goods_received_line")
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(
                Q(from_location__site_id=site_id)
                | Q(to_location__site_id=site_id)
                | Q(allocation__site_id=site_id)
            ).distinct()
        for parameter, field in (("material", "material_id"), ("location", None), ("movement_type", "movement_type")):
            value = self.request.query_params.get(parameter)
            if value:
                if field is None:
                    queryset = queryset.filter(Q(from_location_id=value) | Q(to_location_id=value))
                else:
                    queryset = queryset.filter(**{field: value})
        if self.request.user.is_superuser:
            return queryset
        return queryset.filter(material__organization_id__in=_scoped_organizations(self.request.user, ("inventory-view", "inventory-manage")))

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        movement = serializer.save()
        record_model_change(actor=request.user, entity=movement, action=AuditAction.CREATE, organization_id=movement.material.organization_id)
        return api_response(self.get_serializer(movement).data, message="Stock movement recorded.", status_code=status.HTTP_201_CREATED)
