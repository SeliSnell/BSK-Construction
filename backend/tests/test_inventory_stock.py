from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.inventory.models import Material, MaterialAllocation, StockBalance, StockLocation, StockMovement
from apps.organizations.models import Organization
from apps.projects.models import Development, DevelopmentPhase, Project, ProjectCategory


class InventoryStockAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.manager = User.objects.create_user(username="stock-manager", password="Pass-2026-Strong!")
        self.viewer = User.objects.create_user(username="stock-viewer", password="Pass-2026-Strong!")
        self.outsider = User.objects.create_user(username="stock-outsider", password="Pass-2026-Strong!")
        self.organization = Organization.objects.create(name="Stock Org", code="stock-org")
        self.other_organization = Organization.objects.create(name="Other Stock Org", code="other-stock-org")
        self.project = self.make_project(self.organization, "stock")
        self.other_project = self.make_project(self.other_organization, "other-stock")
        manage_role = Role.objects.create(code="stock-manage-role", name="Stock Manager")
        manage_role.permissions.add(
            AccessPermission.objects.get(code="inventory-manage"),
            AccessPermission.objects.get(code="materials-consumption-manage"),
        )
        RoleAssignment.objects.create(user=self.manager, role=manage_role, organization=self.organization)
        view_role = Role.objects.create(code="stock-view-role", name="Stock Viewer")
        view_role.permissions.add(AccessPermission.objects.get(code="inventory-view"))
        RoleAssignment.objects.create(user=self.viewer, role=view_role, organization=self.organization)
        self.material = Material.objects.create(
            organization=self.organization, code="STOCK-CEM", name="Cement", unit_of_measure="bag"
        )
        self.main = StockLocation.objects.create(
            organization=self.organization, code="MAIN", name="Main warehouse"
        )
        self.secondary = StockLocation.objects.create(
            organization=self.organization, code="SECONDARY", name="Secondary warehouse"
        )
        self.site = StockLocation.objects.create(
            organization=self.organization, project=self.project, code="SITE", name="Road site",
            location_type=StockLocation.LocationType.SITE,
        )

    def make_project(self, organization, prefix):
        development = Development.objects.create(organization=organization, name=f"{prefix} dev", code=f"{prefix}-dev")
        phase = DevelopmentPhase.objects.create(development=development, name="Phase", code=f"{prefix}-phase", sequence=1)
        category = ProjectCategory.objects.create(organization=organization, name="Infrastructure", code=f"{prefix}-infra")
        return Project.objects.create(organization=organization, development_phase=phase, category=category, name=f"{prefix} project", code=f"{prefix}-project")

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def movement(self, movement_type, quantity, source=None, destination=None):
        self.auth(self.manager)
        return self.client.post(
            "/api/inventory/stock-movements/",
            {
                "movement_type": movement_type,
                "material": str(self.material.pk),
                "from_location": str(source.pk) if source else None,
                "to_location": str(destination.pk) if destination else None,
                "quantity": quantity,
                "reference": "COUNT-01",
                "notes": "Verified against site records",
            }, format="json",
        )

    def test_locations_are_organization_scoped_and_project_consistent(self):
        self.auth(self.manager)
        response = self.client.post(
            "/api/inventory/stock-locations/",
            {"organization": str(self.organization.pk), "project": str(self.other_project.pk), "code": "BAD", "name": "Wrong project"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.auth(self.outsider)
        self.assertEqual(self.client.get("/api/inventory/stock-locations/").status_code, status.HTTP_403_FORBIDDEN)
        self.auth(self.viewer)
        self.assertEqual(self.client.get("/api/inventory/stock-locations/").status_code, status.HTTP_200_OK)

    def test_goods_receiver_can_read_shared_and_assigned_project_locations_only(self):
        receiver = get_user_model().objects.create_user(
            username="project-goods-receiver", password="Pass-2026-Strong!"
        )
        role = Role.objects.create(code="project-goods-receiver", name="Project Goods Receiver")
        role.permissions.add(AccessPermission.objects.get(code="goods-receive"))
        RoleAssignment.objects.create(
            user=receiver,
            role=role,
            organization=self.organization,
            project_id=self.project.pk,
        )
        development = Development.objects.create(
            organization=self.organization,
            name="Unassigned development",
            code="unassigned-stock-dev",
        )
        phase = DevelopmentPhase.objects.create(
            development=development,
            name="Unassigned phase",
            code="unassigned-stock-phase",
            sequence=1,
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=phase,
            category=self.project.category,
            name="Unassigned project",
            code="unassigned-stock-project",
        )
        other_site = StockLocation.objects.create(
            organization=self.organization,
            project=other_project,
            code="OTHER-SITE",
            name="Unassigned project site",
            location_type=StockLocation.LocationType.SITE,
        )

        self.auth(receiver)
        response = self.client.get(
            "/api/inventory/stock-locations/",
            {"organization": str(self.organization.pk), "project": str(self.project.pk)},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        location_ids = {row["id"] for row in response.data["data"]["results"]}
        self.assertEqual(
            location_ids,
            {str(self.main.pk), str(self.secondary.pk), str(self.site.pk)},
        )
        self.assertNotIn(str(other_site.pk), location_ids)
        self.assertEqual(
            self.client.get(
                "/api/inventory/stock-locations/",
                {"organization": str(self.organization.pk)},
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(
                "/api/inventory/stock-locations/",
                {"organization": str(self.organization.pk), "project": str(other_project.pk)},
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/inventory/stock-locations/",
                {"organization": str(self.organization.pk), "code": "NEW", "name": "New location"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_adjustment_and_transfer_update_balances_and_create_immutable_ledger(self):
        adjustment = self.movement(StockMovement.MovementType.ADJUSTMENT_IN, "10.000", destination=self.main)
        self.assertEqual(adjustment.status_code, status.HTTP_201_CREATED, adjustment.data)
        transfer = self.movement(StockMovement.MovementType.TRANSFER, "4.000", source=self.main, destination=self.secondary)
        self.assertEqual(transfer.status_code, status.HTTP_201_CREATED, transfer.data)
        self.assertEqual(StockBalance.objects.get(material=self.material, location=self.main).quantity_on_hand, 6)
        self.assertEqual(StockBalance.objects.get(material=self.material, location=self.secondary).quantity_on_hand, 4)
        self.assertEqual(StockMovement.objects.count(), 2)
        self.assertTrue(AuditLog.objects.filter(entity_type="inventory.stockmovement", action=AuditAction.CREATE).exists())
        self.auth(self.manager)
        immutable = self.client.patch(
            f"/api/inventory/stock-movements/{transfer.data['data']['id']}/", {"quantity": "3.000"}, format="json"
        )
        self.assertEqual(immutable.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_insufficient_stock_invalid_receipt_and_cross_org_locations_are_rejected(self):
        shortage = self.movement(StockMovement.MovementType.ADJUSTMENT_OUT, "1.000", source=self.main)
        self.assertEqual(shortage.status_code, status.HTTP_400_BAD_REQUEST)
        receipt = self.movement(StockMovement.MovementType.RECEIPT, "1.000", destination=self.main)
        self.assertEqual(receipt.status_code, status.HTTP_400_BAD_REQUEST)
        other = StockLocation.objects.create(organization=self.other_organization, name="External")
        cross_org = self.movement(StockMovement.MovementType.TRANSFER, "1.000", source=self.main, destination=other)
        self.assertEqual(cross_org.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_transfer_accepts_a_project_linked_warehouse_and_rejects_a_project_site(self):
        yard = StockLocation.objects.create(
            organization=self.organization, project=self.project, code="YARD",
            name="Yard warehouse", location_type=StockLocation.LocationType.WAREHOUSE,
        )
        opening = self.movement(StockMovement.MovementType.ADJUSTMENT_IN, "5.000", destination=self.main)
        self.assertEqual(opening.status_code, status.HTTP_201_CREATED, opening.data)
        transfer = self.movement(StockMovement.MovementType.TRANSFER, "2.000", source=self.main, destination=yard)
        self.assertEqual(transfer.status_code, status.HTTP_201_CREATED, transfer.data)
        self.assertEqual(StockBalance.objects.get(material=self.material, location=yard).quantity_on_hand, 2)
        site_transfer = self.movement(StockMovement.MovementType.TRANSFER, "1.000", source=self.main, destination=self.site)
        self.assertEqual(site_transfer.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project site", str(site_transfer.data).lower())

    def test_deactivation_is_blocked_while_stock_is_on_hand(self):
        self.movement(StockMovement.MovementType.ADJUSTMENT_IN, "3.000", destination=self.main)
        self.auth(self.manager)
        response = self.client.patch(
            f"/api/inventory/stock-locations/{self.main.pk}/", {"is_active": False}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_balance_endpoint_is_read_only_and_scoped(self):
        self.movement(StockMovement.MovementType.ADJUSTMENT_IN, "5.000", destination=self.main)
        self.auth(self.viewer)
        response = self.client.get("/api/inventory/stock-balances/", {"organization": str(self.organization.pk)})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["results"][0]["quantity_on_hand"], "5.000")

    def test_project_allocation_transfers_stock_and_consumption_decrements_it(self):
        initial = self.movement(StockMovement.MovementType.ADJUSTMENT_IN, "12.000", destination=self.main)
        self.assertEqual(initial.status_code, status.HTTP_201_CREATED)
        self.auth(self.manager)
        allocation_response = self.client.post(
            "/api/inventory/material-allocations/",
            {
                "project": str(self.project.pk),
                "material": str(self.material.pk),
                "source_location": str(self.main.pk),
                "destination_location": str(self.site.pk),
                "allocated_quantity": "10.000",
                "notes": "Foundation work allocation",
            }, format="json",
        )
        self.assertEqual(allocation_response.status_code, status.HTTP_201_CREATED, allocation_response.data)
        allocation_id = allocation_response.data["data"]["id"]
        allocation = MaterialAllocation.objects.get(pk=allocation_id)
        self.assertEqual(allocation.remaining_quantity, 10)
        self.assertEqual(StockBalance.objects.get(location=self.main, material=self.material).quantity_on_hand, 2)
        self.assertEqual(StockBalance.objects.get(location=self.site, material=self.material).quantity_on_hand, 10)
        self.assertEqual(allocation_response.data["data"]["transfer_movement"], str(allocation.stock_movements.get().pk))

        consumption_response = self.client.post(
            "/api/site/material-consumption/",
            {
                "project": str(self.project.pk),
                "allocation": allocation_id,
                "material_name": "Incorrect client label",
                "consumption_date": "2026-12-05",
                "quantity": "3.000",
                "unit": "incorrect unit",
                "notes": "Concrete footing pour",
            }, format="json",
        )
        self.assertEqual(consumption_response.status_code, status.HTTP_201_CREATED, consumption_response.data)
        allocation.refresh_from_db()
        self.assertEqual(allocation.remaining_quantity, 7)
        self.assertEqual(StockBalance.objects.get(location=self.site, material=self.material).quantity_on_hand, 7)
        self.assertEqual(consumption_response.data["data"]["material_name"], self.material.name)
        self.assertEqual(consumption_response.data["data"]["unit"], self.material.unit_of_measure)

        excess = self.client.post(
            "/api/site/material-consumption/",
            {
                "project": str(self.project.pk), "allocation": allocation_id,
                "material_name": self.material.name, "consumption_date": "2026-12-05",
                "quantity": "8.000", "unit": self.material.unit_of_measure,
            }, format="json",
        )
        self.assertEqual(excess.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(StockBalance.objects.get(location=self.site, material=self.material).quantity_on_hand, 7)

    def test_project_allocation_rejects_another_project_location(self):
        other_site = StockLocation.objects.create(
            organization=self.organization, project=self.other_project,
            code="OTHER-SITE", name="Other project site",
        )
        self.auth(self.manager)
        response = self.client.post(
            "/api/inventory/material-allocations/",
            {
                "project": str(self.project.pk), "material": str(self.material.pk),
                "source_location": str(self.main.pk), "destination_location": str(other_site.pk),
                "allocated_quantity": "1.000",
            }, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
