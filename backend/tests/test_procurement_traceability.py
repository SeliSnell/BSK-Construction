from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.contractors.models import Contract
from apps.inventory.models import Material, MaterialAllocation, StockBalance, StockLocation, StockMovement
from apps.organizations.models import Organization
from apps.projects.models import (
    Contractor,
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
    ProjectContractor,
    Site,
)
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
from apps.site_operations.models import MaterialConsumption, SiteReport


class ProcurementTraceabilityAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.requester = User.objects.create_user(username="trace-requester", password="Pass-2026-Strong!")
        self.reviewer = User.objects.create_user(username="trace-reviewer", password="Pass-2026-Strong!")
        self.procurement = User.objects.create_user(username="trace-procurement", password="Pass-2026-Strong!")
        self.field_user = User.objects.create_user(username="trace-field-user", password="Pass-2026-Strong!")
        self.organization = Organization.objects.create(name="Traceability Org", code="trace-org")
        self.project = self.make_project("Trace Road", "trace-road")
        self.site = Site.objects.create(
            project=self.project, name="Trace Site", code="trace-site"
        )

        self.add_role(self.requester, "trace-request-role", "Trace Requester", "materials-request", "purchase-requests-submit")
        self.add_role(self.reviewer, "trace-review-role", "Trace Reviewer", "procurement-manage", "purchase-requests-approve")
        self.add_role(self.procurement, "trace-procurement-role", "Trace Procurement", "procurement-view", "procurement-manage", "inventory-manage")
        self.add_role(self.field_user, "trace-field-role", "Trace Field User", "materials-consumption-manage")

        self.material = Material.objects.create(
            organization=self.organization,
            code="TRACE-CEM",
            name="Trace Cement",
            unit_of_measure="bag",
            unit_cost="100.00",
        )
        self.supplier = Supplier.objects.create(organization=self.organization, code="TRACE-SUP", name="Trace Supplier")
        self.warehouse = StockLocation.objects.create(
            organization=self.organization, code="TRACE-WH", name="Trace Warehouse"
        )
        self.project_store = StockLocation.objects.create(
            organization=self.organization, project=self.project, code="TRACE-SITE", name="Trace Project Store",
            site=self.site, location_type=StockLocation.LocationType.SITE,
        )
        self.allocation_location = StockLocation.objects.create(
            organization=self.organization, project=self.project, site=self.site,
            code="TRACE-ALLOC", name="Trace Allocation Point",
            location_type=StockLocation.LocationType.SITE,
        )

    def make_project(self, name, code):
        development = Development.objects.create(
            organization=self.organization, name=f"{name} Development", code=f"{code}-dev"
        )
        phase = DevelopmentPhase.objects.create(
            development=development, name="Phase One", code=f"{code}-phase", sequence=1
        )
        category = ProjectCategory.objects.create(
            organization=self.organization, name=f"{name} Category", code=f"{code}-category"
        )
        return Project.objects.create(
            organization=self.organization, development_phase=phase, category=category,
            name=name, code=code,
        )

    def add_role(self, user, role_code, name, *permission_codes):
        role = Role.objects.create(code=role_code, name=name)
        role.permissions.add(*(AccessPermission.objects.get(code=code) for code in permission_codes))
        RoleAssignment.objects.create(user=user, role=role, organization=self.organization)

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def test_material_is_traceable_from_request_to_site_consumption(self):
        self.auth(self.requester)
        request_response = self.client.post(
            "/api/procurement/material-requests/",
            {
                "project": str(self.project.pk),
                "site": str(self.site.pk),
                "purpose": "Cement for the road foundation.",
                "items": [{"material": str(self.material.pk), "quantity": "10.000"}],
            }, format="json",
        )
        self.assertEqual(request_response.status_code, status.HTTP_201_CREATED, request_response.data)
        self.assertEqual(request_response.data["data"]["site"], self.site.pk)
        material_request_id = request_response.data["data"]["id"]
        material_request_line_id = request_response.data["data"]["items"][0]["id"]
        site_requests = self.client.get(
            "/api/procurement/material-requests/", {"site": str(self.site.pk)}
        )
        self.assertEqual(site_requests.status_code, status.HTTP_200_OK)
        self.assertEqual(len(site_requests.data["data"]["results"]), 1)

        self.assertEqual(
            self.client.post(f"/api/procurement/material-requests/{material_request_id}/submit/", {}, format="json").status_code,
            status.HTTP_200_OK,
        )
        self.auth(self.reviewer)
        approved_material_request = self.client.post(
            f"/api/procurement/material-requests/{material_request_id}/review/",
            {"decision": "approved"}, format="json",
        )
        self.assertEqual(approved_material_request.status_code, status.HTTP_200_OK)

        self.auth(self.requester)
        purchase_request_response = self.client.post(
            "/api/procurement/purchase-requests/",
            {"material_request": material_request_id}, format="json",
        )
        self.assertEqual(purchase_request_response.status_code, status.HTTP_201_CREATED, purchase_request_response.data)
        self.assertEqual(purchase_request_response.data["data"]["site"], self.site.pk)
        purchase_request_id = purchase_request_response.data["data"]["id"]
        purchase_request_line_id = purchase_request_response.data["data"]["items"][0]["id"]
        purchase_request_line = PurchaseRequestLine.objects.get(pk=purchase_request_line_id)
        self.assertEqual(str(purchase_request_line.material_request_line_id), material_request_line_id)

        self.assertEqual(
            self.client.post(f"/api/procurement/purchase-requests/{purchase_request_id}/submit/", {}, format="json").status_code,
            status.HTTP_200_OK,
        )
        self.auth(self.reviewer)
        approved_purchase_request = self.client.post(
            f"/api/procurement/purchase-requests/{purchase_request_id}/review/",
            {"decision": "approved"}, format="json",
        )
        self.assertEqual(approved_purchase_request.status_code, status.HTTP_200_OK)

        self.auth(self.procurement)
        order_response = self.client.post(
            "/api/procurement/purchase-orders/",
            {
                "purchase_request": purchase_request_id,
                "supplier": str(self.supplier.pk),
                "order_number": "TRACE-PO-001",
                "order_date": "2026-12-01",
                "items": [{
                    "purchase_request_line": purchase_request_line_id,
                    "quantity": "8.000",
                    "unit_price": "105.00",
                }],
            }, format="json",
        )
        self.assertEqual(order_response.status_code, status.HTTP_201_CREATED, order_response.data)
        self.assertEqual(order_response.data["data"]["site"], self.site.pk)
        order_id = order_response.data["data"]["id"]
        order_line_id = order_response.data["data"]["items"][0]["id"]
        self.assertEqual(
            self.client.post(f"/api/procurement/purchase-orders/{order_id}/issue/", {}, format="json").status_code,
            status.HTTP_200_OK,
        )

        delivery_response = self.client.post(
            "/api/procurement/deliveries/",
            {
                "purchase_order": order_id,
                "delivery_note_number": "TRACE-DN-001",
                "delivery_date": "2026-12-03",
                "items": [{
                    "purchase_order_line": order_line_id,
                    "accepted_quantity": "7.000",
                    "rejected_quantity": "1.000",
                }],
            }, format="json",
        )
        self.assertEqual(delivery_response.status_code, status.HTTP_201_CREATED, delivery_response.data)
        self.assertEqual(delivery_response.data["data"]["site"], self.site.pk)
        delivery_id = delivery_response.data["data"]["id"]
        received = self.client.post(
            f"/api/procurement/deliveries/{delivery_id}/confirm/",
            {"stock_location": str(self.project_store.pk)}, format="json",
        )
        self.assertEqual(received.status_code, status.HTTP_200_OK, received.data)
        self.assertEqual(received.data["data"]["receiving_site"], self.site.pk)
        self.assertEqual(
            self.client.get(
                "/api/procurement/deliveries/", {"receiving_site": str(self.site.pk)}
            ).status_code,
            status.HTTP_200_OK,
        )

        allocation_response = self.client.post(
            "/api/inventory/material-allocations/",
            {
                "project": str(self.project.pk),
                "material": str(self.material.pk),
                "source_location": str(self.project_store.pk),
                "destination_location": str(self.allocation_location.pk),
                "purchase_request_line": purchase_request_line_id,
                "allocated_quantity": "5.000",
                "notes": "Road foundation allocation.",
            }, format="json",
        )
        self.assertEqual(allocation_response.status_code, status.HTTP_201_CREATED, allocation_response.data)
        self.assertEqual(allocation_response.data["data"]["site"], self.site.pk)
        allocation_id = allocation_response.data["data"]["id"]
        self.auth(self.field_user)

        other_site = Site.objects.create(
            project=self.project, name="Other Trace Site", code="other-trace-site"
        )
        wrong_site_report = SiteReport.objects.create(
            project=self.project,
            site=other_site,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2026-12-04",
            submitted_by=self.requester,
        )
        wrong_site_consumption = self.client.post(
            "/api/site/material-consumption/",
            {
                "project": str(self.project.pk),
                "allocation": allocation_id,
                "report": str(wrong_site_report.pk),
                "consumption_date": "2026-12-04",
                "quantity": "1.000",
            },
            format="json",
        )
        self.assertEqual(wrong_site_consumption.status_code, status.HTTP_400_BAD_REQUEST)

        allocation_list = self.client.get(
            "/api/inventory/material-allocations/",
            {"project": str(self.project.pk)},
        )
        self.assertEqual(allocation_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item["id"] for item in allocation_list.data["data"]["results"]},
            {allocation_id},
        )
        site_allocations = self.client.get(
            "/api/inventory/material-allocations/", {"site": str(self.site.pk)}
        )
        self.assertEqual(len(site_allocations.data["data"]["results"]), 1)
        self.assertEqual(
            self.client.get("/api/inventory/material-allocations/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        consumption_response = self.client.post(
            "/api/site/material-consumption/",
            {
                "project": str(self.project.pk),
                "allocation": allocation_id,
                "consumption_date": "2026-12-04",
                "quantity": "3.000",
                "notes": "Cement used in foundation pour.",
            }, format="json",
        )
        self.assertEqual(consumption_response.status_code, status.HTTP_201_CREATED, consumption_response.data)
        self.assertEqual(consumption_response.data["data"]["site"], self.site.pk)
        site_consumption = self.client.get(
            "/api/site/material-consumption/", {"site": str(self.site.pk)}
        )
        self.assertEqual(site_consumption.status_code, status.HTTP_200_OK)
        self.assertEqual(len(site_consumption.data["data"]["results"]), 1)

        material_request = MaterialRequest.objects.get(pk=material_request_id)
        purchase_request = PurchaseRequest.objects.get(pk=purchase_request_id)
        order = PurchaseOrder.objects.get(pk=order_id)
        delivery = Delivery.objects.get(pk=delivery_id)
        allocation = MaterialAllocation.objects.get(pk=allocation_id)
        consumption = MaterialConsumption.objects.get(pk=consumption_response.data["data"]["id"])
        receipt_line = GoodsReceivedLine.objects.get(delivery=delivery)
        receipt_movement = StockMovement.objects.get(goods_received_line=receipt_line)
        allocation_movement = StockMovement.objects.get(allocation=allocation, movement_type=StockMovement.MovementType.TRANSFER)

        self.assertEqual(purchase_request.material_request_id, material_request.pk)
        self.assertEqual(order.purchase_request_id, purchase_request.pk)
        self.assertEqual(receipt_line.purchase_order_line.purchase_order_id, order.pk)
        self.assertEqual(receipt_movement.to_location_id, self.project_store.pk)
        self.assertEqual(receipt_movement.quantity, 7)
        self.assertEqual(allocation.purchase_request_line_id, purchase_request_line.pk)
        self.assertEqual(allocation_movement.from_location_id, receipt_movement.to_location_id)
        self.assertEqual(consumption.allocation_id, allocation.pk)
        self.assertEqual(consumption.stock_movement.allocation_id, allocation.pk)
        self.assertEqual(consumption.stock_movement.from_location_id, self.allocation_location.pk)
        self.assertEqual(allocation.remaining_quantity, 2)
        self.assertEqual(StockBalance.objects.get(material=self.material, location=self.project_store).quantity_on_hand, 2)
        self.assertEqual(StockBalance.objects.get(material=self.material, location=self.allocation_location).quantity_on_hand, 2)
        self.assertFalse(
            StockBalance.objects.filter(
                material=self.material, location=self.warehouse
            ).exists()
        )

    def test_material_site_links_cannot_cross_project_boundaries(self):
        other_project = self.make_project("Other Trace Project", "other-trace-project")
        other_site = Site.objects.create(
            project=other_project,
            name="Foreign Trace Site",
            code="foreign-trace-site",
        )
        self.auth(self.requester)
        request_response = self.client.post(
            "/api/procurement/material-requests/",
            {
                "project": str(self.project.pk),
                "site": str(other_site.pk),
                "items": [{"material": str(self.material.pk), "quantity": "1.000"}],
            },
            format="json",
        )
        self.assertEqual(request_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("site", request_response.data["errors"])

        self.auth(self.procurement)
        location_response = self.client.post(
            "/api/inventory/stock-locations/",
            {
                "organization": str(self.organization.pk),
                "project": str(self.project.pk),
                "site": str(other_site.pk),
                "code": "FOREIGN-SITE-LOCATION",
                "name": "Invalid Site Location",
            },
            format="json",
        )
        self.assertEqual(location_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("site", location_response.data["errors"])

        allocation_response = self.client.post(
            "/api/inventory/material-allocations/",
            {
                "project": str(self.project.pk),
                "site": str(other_site.pk),
                "material": str(self.material.pk),
                "source_location": str(self.warehouse.pk),
                "destination_location": str(self.project_store.pk),
                "allocated_quantity": "1.000",
            },
            format="json",
        )
        self.assertEqual(allocation_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("site", allocation_response.data["errors"])


class ContractorProcurementRestrictionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.contractor_user = get_user_model().objects.create_user(
            username="scope-contractor", password="Pass-2026-Strong!"
        )
        self.organization = Organization.objects.create(name="Contractor Scope Org", code="contractor-scope-org")
        self.project = self.make_project("Assigned Project", "assigned-project")
        self.other_project = self.make_project("Unassigned Project", "unassigned-project")
        contractor_role = Role.objects.get(code="contractor-subcontractor")
        RoleAssignment.objects.create(
            user=self.contractor_user,
            role=contractor_role,
            organization=self.organization,
            project_id=self.project.pk,
        )
        company = Contractor.objects.create(
            organization=self.organization, name="Scope Contractor", code="scope-contractor"
        )
        self.assignment = ProjectContractor.objects.create(project=self.project, contractor=company)
        other_assignment = ProjectContractor.objects.create(
            project=self.other_project, contractor=company, role_title="Different project"
        )
        self.assigned_contract = Contract.objects.create(
            assignment=self.assignment, contract_number="SCOPE-001", value="1000.00"
        )
        self.other_contract = Contract.objects.create(
            assignment=other_assignment, contract_number="SCOPE-002", value="2000.00"
        )

    def make_project(self, name, code):
        development = Development.objects.create(
            organization=self.organization, name=f"{name} Development", code=f"{code}-dev"
        )
        phase = DevelopmentPhase.objects.create(
            development=development, name="Phase", code=f"{code}-phase", sequence=1
        )
        category = ProjectCategory.objects.create(
            organization=self.organization, name=f"{name} Category", code=f"{code}-category"
        )
        return Project.objects.create(
            organization=self.organization, development_phase=phase, category=category,
            name=name, code=code,
        )

    def test_contractor_sees_assigned_contract_only_and_cannot_access_procurement_or_inventory(self):
        self.client.force_authenticate(self.contractor_user)
        contracts = self.client.get("/api/contractors/contracts/")
        self.assertEqual(contracts.status_code, status.HTTP_200_OK)
        contract_ids = {item["id"] for item in contracts.data["data"]["results"]}
        self.assertEqual(contract_ids, {str(self.assigned_contract.pk)})
        self.assertEqual(
            self.client.get(f"/api/contractors/contracts/{self.other_contract.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/procurement/material-requests/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/procurement/purchase-orders/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/inventory/materials/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/inventory/material-allocations/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/site/material-consumption/", {"project": str(self.project.pk)}).status_code,
            status.HTTP_403_FORBIDDEN,
        )
