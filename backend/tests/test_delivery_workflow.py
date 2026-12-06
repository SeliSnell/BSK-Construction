from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.inventory.models import Material, StockBalance, StockLocation, StockMovement
from apps.organizations.models import Organization
from apps.projects.models import Development, DevelopmentPhase, Project, ProjectCategory
from apps.procurement.models import (
    Delivery,
    GoodsReceivedLine,
    MaterialRequest,
    MaterialRequestLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequest,
    PurchaseRequestLine,
    Supplier,
)


class DeliveryWorkflowAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.receiver = User.objects.create_user(username="goods-receiver", password="Pass-2026-Strong!")
        self.viewer = User.objects.create_user(username="goods-viewer", password="Pass-2026-Strong!")
        self.outsider = User.objects.create_user(username="goods-outsider", password="Pass-2026-Strong!")
        self.organization = Organization.objects.create(name="Delivery Org", code="delivery-org")
        self.other_organization = Organization.objects.create(name="Other Delivery Org", code="other-delivery-org")
        self.project = self.make_project(self.organization, "delivery")
        self.other_project = self.make_project(self.other_organization, "other-delivery")
        receive_role = Role.objects.create(code="delivery-receiver-role", name="Delivery Receiver")
        receive_role.permissions.add(AccessPermission.objects.get(code="goods-receive"))
        RoleAssignment.objects.create(user=self.receiver, role=receive_role, organization=self.organization)
        view_role = Role.objects.create(code="delivery-viewer-role", name="Delivery Viewer")
        view_role.permissions.add(AccessPermission.objects.get(code="procurement-view"))
        RoleAssignment.objects.create(user=self.viewer, role=view_role, organization=self.organization)
        self.material = Material.objects.create(
            organization=self.organization, code="DEL-CEM", name="Cement",
            unit_of_measure="bag", unit_cost="10.00",
        )
        self.supplier = Supplier.objects.create(organization=self.organization, name="Delivery Supplier")
        self.stock_location = StockLocation.objects.create(
            organization=self.organization, code="MAIN", name="Main warehouse"
        )
        self.order, self.order_line = self.make_order(self.project, self.material, self.supplier, "10.000")

    def make_project(self, organization, prefix):
        development = Development.objects.create(
            organization=organization, name=f"{prefix} development", code=f"{prefix}-dev"
        )
        phase = DevelopmentPhase.objects.create(
            development=development, name="Phase", code=f"{prefix}-phase", sequence=1
        )
        category = ProjectCategory.objects.create(
            organization=organization, name="Infrastructure", code=f"{prefix}-infra"
        )
        return Project.objects.create(
            organization=organization, development_phase=phase, category=category,
            name=f"{prefix} project", code=f"{prefix}-project",
        )

    def make_order(self, project, material, supplier, quantity):
        requester = self.receiver
        material_request = MaterialRequest.objects.create(
            project=project, requested_by=requester, status=MaterialRequest.Status.APPROVED
        )
        material_request_line = MaterialRequestLine.objects.create(
            request=material_request, material=material, material_name=material.name,
            unit_of_measure=material.unit_of_measure, quantity=quantity,
        )
        purchase_request = PurchaseRequest.objects.create(
            material_request=material_request, created_by=requester,
            status=PurchaseRequest.Status.APPROVED,
        )
        request_line = PurchaseRequestLine.objects.create(
            purchase_request=purchase_request, material_request_line=material_request_line,
            material=material, material_name=material.name,
            unit_of_measure=material.unit_of_measure, quantity=quantity,
            estimated_unit_cost=material.unit_cost,
        )
        order = PurchaseOrder.objects.create(
            purchase_request=purchase_request, supplier=supplier,
            order_number=f"PO-{project.code}", order_date="2026-12-01",
            status=PurchaseOrder.Status.ISSUED, created_by=requester,
        )
        order_line = PurchaseOrderLine.objects.create(
            purchase_order=order, purchase_request_line=request_line, material=material,
            material_name=material.name, unit_of_measure=material.unit_of_measure,
            quantity=quantity, unit_price=material.unit_cost,
        )
        return order, order_line

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def create_delivery(self, quantity="6.000", rejected="0.000", order=None, line=None):
        order = order or self.order
        line = line or self.order_line
        self.auth(self.receiver)
        return self.client.post(
            "/api/procurement/deliveries/",
            {
                "purchase_order": str(order.pk),
                "delivery_note_number": "DN-100",
                "delivery_date": "2026-12-04",
                "items": [{
                    "purchase_order_line": str(line.pk),
                    "accepted_quantity": quantity,
                    "rejected_quantity": rejected,
                    "notes": "Counted at site",
                }],
            }, format="json",
        )

    def confirm(self, delivery_id):
        self.auth(self.receiver)
        return self.client.post(
            f"/api/procurement/deliveries/{delivery_id}/confirm/",
            {"stock_location": str(self.stock_location.pk)}, format="json",
        )

    def test_partial_deliveries_are_traceable_and_receipt_is_audited(self):
        first = self.create_delivery("6.000", "1.000")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.data)
        first_id = first.data["data"]["id"]
        self.assertEqual(first.data["data"]["items"][0]["received_quantity"], "7.000")
        self.assertEqual(self.confirm(first_id).status_code, status.HTTP_200_OK)

        second = self.create_delivery("3.000", "0.000")
        self.assertEqual(second.status_code, status.HTTP_201_CREATED, second.data)
        self.assertEqual(self.confirm(second.data["data"]["id"]).status_code, status.HTTP_200_OK)
        self.assertEqual(GoodsReceivedLine.objects.filter(delivery__status=Delivery.Status.RECEIVED).count(), 2)
        balance = StockBalance.objects.get(location=self.stock_location, material=self.material)
        self.assertEqual(balance.quantity_on_hand, 9)
        self.assertEqual(StockMovement.objects.filter(movement_type=StockMovement.MovementType.RECEIPT).count(), 2)
        receipt = Delivery.objects.get(pk=first_id)
        self.assertEqual(receipt.received_by, self.receiver)
        self.assertTrue(AuditLog.objects.filter(
            entity_type="procurement.delivery", entity_id=str(receipt.pk), action=AuditAction.STATUS_CHANGE
        ).exists())

    def test_receipt_cannot_exceed_remaining_order_quantity(self):
        delivery = self.create_delivery("8.000")
        self.assertEqual(delivery.status_code, status.HTTP_201_CREATED)
        self.assertEqual(self.confirm(delivery.data["data"]["id"]).status_code, status.HTTP_200_OK)
        excess = self.create_delivery("3.000")
        self.assertEqual(excess.status_code, status.HTTP_400_BAD_REQUEST)

    def test_receipt_requires_valid_location_for_accepted_goods(self):
        created = self.create_delivery("2.000")
        self.auth(self.receiver)
        missing_location = self.client.post(
            f"/api/procurement/deliveries/{created.data['data']['id']}/confirm/", {}, format="json"
        )
        self.assertEqual(missing_location.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_delivery_requires_issued_order_and_order_line_membership(self):
        self.order.status = PurchaseOrder.Status.DRAFT
        self.order.save(update_fields=("status",))
        response = self.create_delivery()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order.status = PurchaseOrder.Status.ISSUED
        self.order.save(update_fields=("status",))
        other_order, other_line = self.make_order(
            self.other_project, self.material, Supplier.objects.create(organization=self.other_organization, name="Other supplier"), "5.000"
        )
        mismatch = self.create_delivery("1.000", order=self.order, line=other_line)
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)

    def test_receiving_permission_is_scoped_and_viewers_cannot_confirm(self):
        self.auth(self.outsider)
        self.assertEqual(self.client.get("/api/procurement/deliveries/").status_code, status.HTTP_403_FORBIDDEN)
        created = self.create_delivery()
        self.auth(self.viewer)
        self.assertEqual(self.client.get("/api/procurement/deliveries/").status_code, status.HTTP_200_OK)
        denied = self.client.post(
            f"/api/procurement/deliveries/{created.data['data']['id']}/confirm/", {}, format="json"
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

    def test_received_delivery_is_immutable_and_draft_can_be_cancelled(self):
        created = self.create_delivery()
        delivery_id = created.data["data"]["id"]
        self.assertEqual(self.confirm(delivery_id).status_code, status.HTTP_200_OK)
        self.auth(self.receiver)
        updated = self.client.patch(
            f"/api/procurement/deliveries/{delivery_id}/",
            {"notes": "Edited after receipt"}, format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_403_FORBIDDEN)
        draft = self.create_delivery("1.000")
        cancelled = self.client.post(
            f"/api/procurement/deliveries/{draft.data['data']['id']}/cancel/", {}, format="json"
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled.data["data"]["status"], Delivery.Status.CANCELLED)
