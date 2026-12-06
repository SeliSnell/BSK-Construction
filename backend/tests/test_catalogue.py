from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.inventory.models import Material
from apps.organizations.models import Organization
from apps.procurement.models import Supplier


class SupplierAndMaterialCatalogueTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.manager = User.objects.create_user(username="catalogue-manager", password="Pass-2026-Strong!")
        self.viewer = User.objects.create_user(username="catalogue-viewer", password="Pass-2026-Strong!")
        self.other = User.objects.create_user(username="catalogue-other", password="Pass-2026-Strong!")
        self.organization = Organization.objects.create(name="Catalogue Org", code="catalogue-org")
        self.other_organization = Organization.objects.create(name="Other Catalogue Org", code="other-catalogue-org")

        manage_role = Role.objects.create(code="catalogue-manage", name="Catalogue Manager")
        manage_role.permissions.add(*AccessPermission.objects.filter(code__in=(
            "suppliers-manage", "procurement-view", "inventory-view", "inventory-manage",
        )))
        RoleAssignment.objects.create(user=self.manager, role=manage_role, organization=self.organization)

        view_role = Role.objects.create(code="catalogue-view", name="Catalogue Viewer")
        view_role.permissions.add(*AccessPermission.objects.filter(code__in=("procurement-view", "inventory-view")))
        RoleAssignment.objects.create(user=self.viewer, role=view_role, organization=self.organization)

        self.supplier = Supplier.objects.create(
            organization=self.organization,
            code="SUP-001",
            name="Kpeve Building Supplies",
            phone="+233 20 555 0101",
        )
        self.material = Material.objects.create(
            organization=self.organization,
            supplier=self.supplier,
            code="CEM-001",
            name="Portland cement",
            category="Cement",
            unit_of_measure="bag",
            unit_cost="95.50",
            reorder_threshold="20.000",
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def test_supplier_list_is_scoped_and_searchable(self):
        Supplier.objects.create(organization=self.other_organization, code="EXT-1", name="External Supplier")
        self.auth(self.viewer)
        response = self.client.get("/api/procurement/suppliers/", {"search": "Kpeve"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        records = response.data["data"]["results"]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], str(self.supplier.pk))

    def test_supplier_requires_manage_permission_to_write_and_audits_changes(self):
        self.auth(self.viewer)
        denied = self.client.post("/api/procurement/suppliers/", {
            "organization": str(self.organization.pk), "name": "Denied Supplier",
        }, format="json")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.auth(self.manager)
        response = self.client.post("/api/procurement/suppliers/", {
            "organization": str(self.organization.pk), "code": "SUP-002",
            "name": "Volta Aggregate Depot", "contact_person": "Ama Mensah",
            "email": "ama@example.test", "status": "active",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created = Supplier.objects.get(code="SUP-002")
        self.assertTrue(AuditLog.objects.filter(
            entity_type="procurement.supplier", entity_id=str(created.pk), action=AuditAction.CREATE,
        ).exists())

    def test_supplier_code_is_unique_per_organization(self):
        self.auth(self.manager)
        response = self.client.post("/api/procurement/suppliers/", {
            "organization": str(self.organization.pk), "code": "SUP-001", "name": "Duplicate",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_material_list_filters_by_category_and_search(self):
        Material.objects.create(
            organization=self.organization,
            code="SAND-1", name="Washed sand", category="Aggregate", unit_of_measure="m3",
        )
        self.auth(self.viewer)
        response = self.client.get("/api/inventory/materials/", {"category": "Cement", "search": "Portland"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data["data"]["results"]], [str(self.material.pk)])

    def test_material_create_validates_supplier_organization_and_audits(self):
        self.auth(self.manager)
        response = self.client.post("/api/inventory/materials/", {
            "organization": str(self.organization.pk), "supplier": str(self.supplier.pk),
            "code": "STEEL-001", "name": "Reinforcement bar", "category": "Steel",
            "unit_of_measure": "tonne", "unit_cost": "6800.00", "reorder_threshold": "2.500",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created = Material.objects.get(code="STEEL-001")
        self.assertEqual(created.supplier, self.supplier)
        self.assertEqual(created.unit_cost, 6800)
        self.assertTrue(AuditLog.objects.filter(
            entity_type="inventory.material", entity_id=str(created.pk), action=AuditAction.CREATE,
        ).exists())

        mismatched = self.client.post("/api/inventory/materials/", {
            "organization": str(self.organization.pk), "supplier": str(
                Supplier.objects.create(organization=self.other_organization, name="External").pk
            ), "name": "Invalid material", "unit_of_measure": "bag",
        }, format="json")
        self.assertEqual(mismatched.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("supplier", mismatched.data["errors"])

    def test_material_rejects_negative_cost_threshold_and_duplicate_code(self):
        self.auth(self.manager)
        payload = {
            "organization": str(self.organization.pk), "code": "CEM-001",
            "name": "Invalid cement", "unit_of_measure": "bag",
            "unit_cost": "-1.00", "reorder_threshold": "-1.000",
        }
        response = self.client.post("/api/inventory/materials/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        payload["unit_cost"] = "100.00"
        payload["reorder_threshold"] = "0.000"
        response = self.client.post("/api/inventory/materials/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unauthorized_user_cannot_view_catalogues(self):
        self.auth(self.other)
        self.assertEqual(self.client.get("/api/procurement/suppliers/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get("/api/inventory/materials/").status_code, status.HTTP_403_FORBIDDEN)

    def test_catalogue_records_are_deleted_with_audit_event(self):
        self.auth(self.manager)
        response = self.client.delete(f"/api/inventory/materials/{self.material.pk}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(AuditLog.objects.filter(
            entity_type="inventory.material", entity_id=str(self.material.pk), action=AuditAction.DELETE,
        ).exists())
