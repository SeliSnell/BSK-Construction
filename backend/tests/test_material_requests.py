from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.inventory.models import Material
from apps.organizations.models import Organization
from apps.projects.models import (
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
    Task,
    WorkPackage,
)
from apps.procurement.models import MaterialRequest


class MaterialRequestAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.requester = User.objects.create_user(username="material-requester", password="Pass-2026-Strong!")
        self.reviewer = User.objects.create_user(username="material-reviewer", password="Pass-2026-Strong!")
        self.other_user = User.objects.create_user(username="material-other", password="Pass-2026-Strong!")
        self.organization = Organization.objects.create(name="Request Org", code="request-org")
        self.other_organization = Organization.objects.create(name="Other Request Org", code="other-request-org")

        request_role = Role.objects.create(code="material-requester-role", name="Material Requester")
        request_role.permissions.add(AccessPermission.objects.get(code="materials-request"))
        RoleAssignment.objects.create(
            user=self.requester,
            role=request_role,
            organization=self.organization,
        )
        review_role = Role.objects.create(code="material-reviewer-role", name="Material Request Reviewer")
        review_role.permissions.add(
            AccessPermission.objects.get(code="procurement-view"),
            AccessPermission.objects.get(code="procurement-manage"),
        )
        RoleAssignment.objects.create(
            user=self.reviewer,
            role=review_role,
            organization=self.organization,
        )

        self.development = Development.objects.create(
            organization=self.organization, name="Development", code="request-dev"
        )
        self.phase = DevelopmentPhase.objects.create(
            development=self.development, name="Phase One", code="request-phase", sequence=1
        )
        self.category = ProjectCategory.objects.create(
            organization=self.organization, name="Infrastructure", code="request-infra"
        )
        self.project = self.make_project("Road Works", "request-road")
        self.other_project = self.make_project("Drainage Works", "request-drainage")
        self.other_org_project = self.make_project(
            "External Works", "external-works", organization=self.other_organization
        )
        self.work_package = WorkPackage.objects.create(
            project=self.project, name="Earthworks", code="earthworks", sequence=1
        )
        self.task = Task.objects.create(
            project=self.project,
            work_package=self.work_package,
            name="Excavate road base",
            code="excavate-base",
            sequence=1,
        )
        self.other_work_package = WorkPackage.objects.create(
            project=self.other_project, name="Drainage", code="drainage", sequence=1
        )
        self.other_task = Task.objects.create(
            project=self.other_project,
            work_package=self.other_work_package,
            name="Dig trench",
            code="dig-trench",
            sequence=1,
        )
        self.material = Material.objects.create(
            organization=self.organization,
            code="CEMENT-1",
            name="Portland cement",
            unit_of_measure="bag",
        )
        self.external_material = Material.objects.create(
            organization=self.other_organization,
            code="EXT-1",
            name="External blocks",
            unit_of_measure="piece",
        )

    def make_project(self, name, code, organization=None):
        organization = organization or self.organization
        development = self.development
        phase = self.phase
        category = self.category
        if organization != self.organization:
            development = Development.objects.create(
                organization=organization, name=f"{name} Development", code=f"{code}-dev"
            )
            phase = DevelopmentPhase.objects.create(
                development=development, name="Phase", code=f"{code}-phase", sequence=1
            )
            category = ProjectCategory.objects.create(
                organization=organization, name="Infrastructure", code=f"{code}-category"
            )
        return Project.objects.create(
            organization=organization,
            development_phase=phase,
            category=category,
            name=name,
            code=code,
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def payload(self, **overrides):
        payload = {
            "project": str(self.project.pk),
            "work_package": str(self.work_package.pk),
            "task": str(self.task.pk),
            "need_by": "2027-07-10",
            "priority": "high",
            "purpose": "Prepare the road base works.",
            "items": [
                {"material": str(self.material.pk), "quantity": "24.000", "notes": "Deliver in covered truck."}
            ],
        }
        payload.update(overrides)
        return payload

    def test_requester_creates_draft_with_material_snapshots_and_audit(self):
        self.auth(self.requester)
        response = self.client.post(
            "/api/procurement/material-requests/", self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        self.assertEqual(data["status"], MaterialRequest.Status.DRAFT)
        self.assertEqual(data["requested_by"], self.requester.pk)
        self.assertEqual(data["items"][0]["material_name"], "Portland cement")
        self.assertEqual(data["items"][0]["unit_of_measure"], "bag")
        request_record = MaterialRequest.objects.get(pk=data["id"])
        self.assertTrue(AuditLog.objects.filter(
            entity_type="procurement.materialrequest",
            entity_id=str(request_record.pk),
            action=AuditAction.CREATE,
        ).exists())

    def test_submit_review_return_edit_resubmit_and_approve(self):
        self.auth(self.requester)
        created = self.client.post(
            "/api/procurement/material-requests/", self.payload(), format="json"
        )
        request_id = created.data["data"]["id"]
        submitted = self.client.post(
            f"/api/procurement/material-requests/{request_id}/submit/", {}, format="json"
        )
        self.assertEqual(submitted.status_code, status.HTTP_200_OK)
        self.assertEqual(submitted.data["data"]["status"], MaterialRequest.Status.SUBMITTED)
        self.assertIsNotNone(submitted.data["data"]["submitted_at"])
        self.assertEqual(
            self.client.patch(
                f"/api/procurement/material-requests/{request_id}/",
                {"purpose": "Cannot edit while submitted."},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.reviewer)
        returned = self.client.post(
            f"/api/procurement/material-requests/{request_id}/review/",
            {"decision": "returned", "reviewer_comment": "Confirm the quantity."},
            format="json",
        )
        self.assertEqual(returned.status_code, status.HTTP_200_OK)
        self.assertEqual(returned.data["data"]["status"], MaterialRequest.Status.RETURNED)
        self.assertEqual(returned.data["data"]["reviewer_comment"], "Confirm the quantity.")

        self.auth(self.requester)
        updated = self.client.patch(
            f"/api/procurement/material-requests/{request_id}/",
            {
                "purpose": "Quantity confirmed.",
                "items": [{"material": str(self.material.pk), "quantity": "18.000"}],
            },
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["data"]["items"][0]["quantity"], "18.000")
        self.client.post(f"/api/procurement/material-requests/{request_id}/submit/", {}, format="json")

        self.auth(self.reviewer)
        approved = self.client.post(
            f"/api/procurement/material-requests/{request_id}/review/",
            {"decision": "approved"},
            format="json",
        )
        self.assertEqual(approved.status_code, status.HTTP_200_OK)
        self.assertEqual(approved.data["data"]["status"], MaterialRequest.Status.APPROVED)
        self.assertEqual(approved.data["data"]["reviewed_by"], self.reviewer.pk)

    def test_material_request_rejects_empty_items_bad_quantity_and_cross_org_material(self):
        self.auth(self.requester)
        empty_items = self.client.post(
            "/api/procurement/material-requests/", self.payload(items=[]), format="json"
        )
        self.assertEqual(empty_items.status_code, status.HTTP_400_BAD_REQUEST)

        bad_quantity = self.client.post(
            "/api/procurement/material-requests/",
            self.payload(items=[{"material": str(self.material.pk), "quantity": "0"}]),
            format="json",
        )
        self.assertEqual(bad_quantity.status_code, status.HTTP_400_BAD_REQUEST)

        wrong_material = self.client.post(
            "/api/procurement/material-requests/",
            self.payload(items=[{"material": str(self.external_material.pk), "quantity": "1"}]),
            format="json",
        )
        self.assertEqual(wrong_material.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("items", wrong_material.data["errors"])

    def test_request_rejects_work_package_and_task_from_other_project(self):
        self.auth(self.requester)
        wrong_package = self.client.post(
            "/api/procurement/material-requests/",
            self.payload(work_package=str(self.other_work_package.pk)),
            format="json",
        )
        self.assertEqual(wrong_package.status_code, status.HTTP_400_BAD_REQUEST)

        wrong_task = self.client.post(
            "/api/procurement/material-requests/",
            self.payload(task=str(self.other_task.pk)),
            format="json",
        )
        self.assertEqual(wrong_task.status_code, status.HTTP_400_BAD_REQUEST)

    def test_project_scoped_requester_cannot_access_other_project(self):
        assignment = self.requester.role_assignments.first()
        assignment.project_id = self.project.pk
        assignment.save(update_fields=("project_id",))
        self.auth(self.requester)

        denied = self.client.post(
            "/api/procurement/material-requests/",
            {**self.payload(), "project": str(self.other_project.pk)},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(
                "/api/procurement/material-requests/",
                {"project": str(self.other_project.pk)},
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get("/api/procurement/material-requests/").data["data"]["count"],
            0,
        )

    def test_only_procurement_manager_can_review_and_reviewer_cannot_edit(self):
        self.auth(self.requester)
        created = self.client.post(
            "/api/procurement/material-requests/", self.payload(), format="json"
        )
        request_id = created.data["data"]["id"]
        self.client.post(f"/api/procurement/material-requests/{request_id}/submit/", {}, format="json")
        denied = self.client.post(
            f"/api/procurement/material-requests/{request_id}/review/",
            {"decision": "approved"},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.auth(self.reviewer)
        response = self.client.patch(
            f"/api/procurement/material-requests/{request_id}/",
            {"purpose": "Reviewer cannot edit request."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthorized_user_cannot_list_or_create_requests(self):
        self.auth(self.other_user)
        self.assertEqual(
            self.client.get("/api/procurement/material-requests/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/procurement/material-requests/", self.payload(), format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_request_status_changes_are_audited(self):
        self.auth(self.requester)
        created = self.client.post(
            "/api/procurement/material-requests/", self.payload(), format="json"
        )
        request_id = created.data["data"]["id"]
        self.client.post(f"/api/procurement/material-requests/{request_id}/submit/", {}, format="json")
        self.auth(self.reviewer)
        self.client.post(
            f"/api/procurement/material-requests/{request_id}/review/",
            {"decision": "approved"}, format="json",
        )
        self.assertGreaterEqual(
            AuditLog.objects.filter(
                entity_type="procurement.materialrequest",
                entity_id=request_id,
                action=AuditAction.STATUS_CHANGE,
            ).count(),
            2,
        )
