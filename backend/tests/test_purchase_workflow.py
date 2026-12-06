from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.inventory.models import Material
from apps.organizations.models import Organization
from apps.projects.models import Development, DevelopmentPhase, Project, ProjectCategory
from apps.procurement.models import (
    MaterialRequest,
    MaterialRequestLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequest,
    Supplier,
)


class PurchaseWorkflowAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.requester = User.objects.create_user(username="purchase-requester", password="Pass-2026-Strong!")
        self.approver = User.objects.create_user(username="purchase-approver", password="Pass-2026-Strong!")
        self.procurement = User.objects.create_user(username="purchase-procurement", password="Pass-2026-Strong!")
        self.organization = Organization.objects.create(name="Purchase Org", code="purchase-org")
        self.other_organization = Organization.objects.create(name="Other Purchase Org", code="other-purchase-org")
        self.development = Development.objects.create(
            organization=self.organization, name="Development", code="purchase-dev"
        )
        self.phase = DevelopmentPhase.objects.create(
            development=self.development, name="Phase One", code="purchase-phase", sequence=1
        )
        self.category = ProjectCategory.objects.create(
            organization=self.organization, name="Infrastructure", code="purchase-infra"
        )
        self.project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Road Project",
            code="purchase-road",
        )
        other_development = Development.objects.create(
            organization=self.other_organization, name="Other Development", code="other-purchase-dev"
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development, name="Other Phase", code="other-purchase-phase", sequence=1
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_organization, name="Infrastructure", code="other-purchase-infra"
        )
        self.other_project = Project.objects.create(
            organization=self.other_organization,
            development_phase=other_phase,
            category=other_category,
            name="External Road Project",
            code="external-road",
        )

        self.request_role = Role.objects.create(code="purchase-submit-role", name="Purchase Request Submitter")
        self.request_role.permissions.add(AccessPermission.objects.get(code="purchase-requests-submit"))
        self.request_assignment = RoleAssignment.objects.create(
            user=self.requester, role=self.request_role, organization=self.organization
        )
        approve_role = Role.objects.create(code="purchase-approve-role", name="Purchase Request Approver")
        approve_role.permissions.add(AccessPermission.objects.get(code="purchase-requests-approve"))
        RoleAssignment.objects.create(user=self.approver, role=approve_role, organization=self.organization)
        procurement_role = Role.objects.create(code="purchase-procurement-role", name="Purchase Order Buyer")
        procurement_role.permissions.add(
            AccessPermission.objects.get(code="procurement-manage"),
            AccessPermission.objects.get(code="procurement-view"),
        )
        RoleAssignment.objects.create(user=self.procurement, role=procurement_role, organization=self.organization)

        self.material = Material.objects.create(
            organization=self.organization,
            code="CEMENT-1",
            name="Portland cement",
            unit_of_measure="bag",
            unit_cost="98.25",
        )
        self.supplier = Supplier.objects.create(
            organization=self.organization, code="SUP-1", name="Volta Building Supplies"
        )
        self.other_supplier = Supplier.objects.create(
            organization=self.other_organization, code="EXT-SUP-1", name="External Supplier"
        )
        self.material_request = MaterialRequest.objects.create(
            project=self.project,
            requested_by=self.requester,
            need_by="2027-07-10",
            status=MaterialRequest.Status.APPROVED,
        )
        self.material_request_line = MaterialRequestLine.objects.create(
            request=self.material_request,
            material=self.material,
            material_name=self.material.name,
            unit_of_measure=self.material.unit_of_measure,
            quantity="10.000",
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def create_purchase_request(self):
        self.auth(self.requester)
        response = self.client.post(
            "/api/procurement/purchase-requests/",
            {"material_request": str(self.material_request.pk), "notes": "Procure the approved cement quantity."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["data"]

    def approve_purchase_request(self):
        request_data = self.create_purchase_request()
        purchase_request_id = request_data["id"]
        self.auth(self.requester)
        submitted = self.client.post(
            f"/api/procurement/purchase-requests/{purchase_request_id}/submit/", {}, format="json"
        )
        self.assertEqual(submitted.status_code, status.HTTP_200_OK)
        self.auth(self.approver)
        approved = self.client.post(
            f"/api/procurement/purchase-requests/{purchase_request_id}/review/",
            {"decision": "approved"},
            format="json",
        )
        self.assertEqual(approved.status_code, status.HTTP_200_OK)
        return approved.data["data"]

    def test_purchase_request_is_created_from_approved_material_request(self):
        response_data = self.create_purchase_request()
        self.assertEqual(response_data["status"], PurchaseRequest.Status.DRAFT)
        self.assertEqual(response_data["created_by"], self.requester.pk)
        self.assertEqual(len(response_data["items"]), 1)
        self.assertEqual(response_data["items"][0]["quantity"], "10.000")
        self.assertEqual(response_data["items"][0]["estimated_unit_cost"], "98.25")
        purchase_request = PurchaseRequest.objects.get(pk=response_data["id"])
        self.assertTrue(AuditLog.objects.filter(
            entity_type="procurement.purchaserequest",
            entity_id=str(purchase_request.pk),
            action=AuditAction.CREATE,
        ).exists())

    def test_purchase_request_requires_approved_source_and_cannot_be_duplicated(self):
        self.auth(self.requester)
        self.material_request.status = MaterialRequest.Status.SUBMITTED
        self.material_request.save(update_fields=("status",))
        rejected = self.client.post(
            "/api/procurement/purchase-requests/",
            {"material_request": str(self.material_request.pk)},
            format="json",
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.material_request.status = MaterialRequest.Status.APPROVED
        self.material_request.save(update_fields=("status",))
        self.create_purchase_request()
        duplicate = self.client.post(
            "/api/procurement/purchase-requests/",
            {"material_request": str(self.material_request.pk)},
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

    def test_purchase_request_approval_return_and_self_approval_restrictions(self):
        request_data = self.create_purchase_request()
        request_id = request_data["id"]
        self.auth(self.requester)
        self.client.post(f"/api/procurement/purchase-requests/{request_id}/submit/", {}, format="json")
        self.assertEqual(
            self.client.post(
                f"/api/procurement/purchase-requests/{request_id}/review/",
                {"decision": "approved"}, format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.auth(self.approver)
        returned = self.client.post(
            f"/api/procurement/purchase-requests/{request_id}/review/",
            {"decision": "returned", "reviewer_comment": "Add a delivery date."},
            format="json",
        )
        self.assertEqual(returned.status_code, status.HTTP_200_OK)
        self.assertEqual(returned.data["data"]["status"], PurchaseRequest.Status.RETURNED)
        self.assertEqual(returned.data["data"]["reviewer_comment"], "Add a delivery date.")
        self.auth(self.requester)
        self.assertEqual(
            self.client.patch(
                f"/api/procurement/purchase-requests/{request_id}/",
                {"notes": "Delivery date confirmed."}, format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.client.post(f"/api/procurement/purchase-requests/{request_id}/submit/", {}, format="json")
        self.auth(self.approver)
        approved = self.client.post(
            f"/api/procurement/purchase-requests/{request_id}/review/",
            {"decision": "approved"}, format="json",
        )
        self.assertEqual(approved.data["data"]["status"], PurchaseRequest.Status.APPROVED)

    def test_purchase_order_requires_approved_request_matching_supplier_and_request_lines(self):
        purchase_request = self.approve_purchase_request()
        request_line_id = purchase_request["items"][0]["id"]
        self.auth(self.procurement)
        payload = {
            "purchase_request": purchase_request["id"],
            "supplier": str(self.supplier.pk),
            "order_number": "PO-2027-001",
            "order_date": "2027-07-01",
            "expected_delivery_date": "2027-07-08",
            "items": [{
                "purchase_request_line": request_line_id,
                "quantity": "8.000",
                "unit_price": "102.50",
            }],
        }
        response = self.client.post("/api/procurement/purchase-orders/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = PurchaseOrder.objects.get(pk=response.data["data"]["id"])
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(response.data["data"]["items"][0]["line_total"], "820.00")

        over_order = {**payload, "order_number": "PO-2027-002", "items": [{
            "purchase_request_line": request_line_id,
            "quantity": "3.000",
            "unit_price": "102.50",
        }]}
        rejected = self.client.post("/api/procurement/purchase-orders/", over_order, format="json")
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("items", rejected.data["errors"])

        wrong_supplier = {**payload, "order_number": "PO-2027-003", "supplier": str(self.other_supplier.pk)}
        rejected = self.client.post("/api/procurement/purchase-orders/", wrong_supplier, format="json")
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)

    def test_purchase_order_can_split_approved_quantity_and_issue(self):
        purchase_request = self.approve_purchase_request()
        line_id = purchase_request["items"][0]["id"]
        self.auth(self.procurement)
        first_payload = {
            "purchase_request": purchase_request["id"],
            "supplier": str(self.supplier.pk),
            "order_number": "PO-SPLIT-001",
            "order_date": "2027-07-01",
            "items": [{"purchase_request_line": line_id, "quantity": "6.000", "unit_price": "100.00"}],
        }
        first = self.client.post("/api/procurement/purchase-orders/", first_payload, format="json")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second_payload = {
            **first_payload,
            "order_number": "PO-SPLIT-002",
            "items": [{"purchase_request_line": line_id, "quantity": "4.000", "unit_price": "101.00"}],
        }
        second = self.client.post("/api/procurement/purchase-orders/", second_payload, format="json")
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        issue = self.client.post(
            f"/api/procurement/purchase-orders/{first.data['data']['id']}/issue/", {}, format="json"
        )
        self.assertEqual(issue.status_code, status.HTTP_200_OK)
        self.assertEqual(issue.data["data"]["status"], PurchaseOrder.Status.ISSUED)
        self.assertIsNotNone(issue.data["data"]["issued_at"])
        self.assertTrue(AuditLog.objects.filter(
            entity_type="procurement.purchaseorder",
            entity_id=first.data["data"]["id"],
            action=AuditAction.STATUS_CHANGE,
        ).exists())

    def test_purchase_order_validates_dates_positive_quantities_and_prices(self):
        purchase_request = self.approve_purchase_request()
        line_id = purchase_request["items"][0]["id"]
        self.auth(self.procurement)
        payload = {
            "purchase_request": purchase_request["id"],
            "supplier": str(self.supplier.pk),
            "order_number": "PO-BAD-001",
            "order_date": "2027-07-10",
            "expected_delivery_date": "2027-07-09",
            "items": [{"purchase_request_line": line_id, "quantity": "1.000", "unit_price": "-2.00"}],
        }
        response = self.client.post("/api/procurement/purchase-orders/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_purchase_order_requires_procurement_manage_and_is_project_scoped(self):
        purchase_request = self.approve_purchase_request()
        foreign_material_request = MaterialRequest.objects.create(
            project=self.other_project,
            requested_by=self.requester,
            status=MaterialRequest.Status.APPROVED,
        )
        PurchaseRequest.objects.create(
            material_request=foreign_material_request,
            created_by=self.requester,
        )
        self.auth(self.requester)
        self.assertEqual(self.client.get("/api/procurement/purchase-orders/").status_code, status.HTTP_200_OK)
        denied = self.client.post(
            "/api/procurement/purchase-orders/",
            {"purchase_request": purchase_request["id"]}, format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
        self.request_assignment.project_id = self.other_project.pk
        self.request_assignment.save(update_fields=("project_id",))
        self.assertEqual(
            self.client.get("/api/procurement/purchase-requests/").data["data"]["count"], 0
        )

