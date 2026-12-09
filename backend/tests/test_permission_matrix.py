from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleAssignment
from apps.organizations.models import Organization
from apps.projects.models import Project


SEEDED_ROLE_PERMISSIONS = {
    "executive-management": {
        "projects-view", "planning-view", "procurement-view", "inventory-view",
        "workforce-view", "contractors-view", "finance-view", "payments-approve",
        "budgets-approve", "purchase-requests-approve", "approvals-review", "issues-view",
        "documents-view", "reports-view", "audit-view", "equipment-view",
        "materials-consumption-view",
    },
    "project-manager": {
        "projects-view", "projects-manage", "planning-view", "planning-manage",
        "site-reports-review", "workforce-view", "workforce-manage", "contractors-view",
        "contractors-manage", "procurement-view", "inventory-view", "finance-view",
        "purchase-requests-submit", "payments-submit", "issues-view", "issues-manage",
        "quality-view", "quality-manage", "documents-view", "documents-manage", "reports-view",
        "equipment-view", "equipment-manage", "materials-consumption-view",
        "materials-consumption-manage",
    },
    "site-engineer-supervisor": {
        "projects-view", "planning-view", "site-reports-submit", "workforce-view",
        "workforce-manage", "contractors-view", "materials-request", "issues-view",
        "issues-manage", "quality-view", "quality-manage", "documents-view", "documents-manage",
        "equipment-view", "equipment-manage", "materials-consumption-view",
        "materials-consumption-manage", "goods-receive",
    },
    "procurement-officer": {
        "projects-view", "contractors-view", "suppliers-manage", "procurement-view",
        "procurement-manage", "purchase-requests-submit", "inventory-view", "inventory-manage",
        "materials-request", "documents-view", "documents-manage", "reports-view",
        "goods-receive",
    },
    "finance-officer": {
        "projects-view", "finance-view", "finance-manage", "payments-submit", "payments-approve",
        "budgets-approve", "approvals-review", "documents-view", "documents-manage", "reports-view",
    },
    "contractor-subcontractor": {
        "projects-view", "planning-view", "tasks-progress-submit", "contracts-view", "issues-view",
        "issues-manage", "documents-view", "documents-manage",
        "contractor-progress-submit",
    },
}

SEEDED_USERS = {
    "executive-management": "demo.executive",
    "project-manager": "demo.manager",
    "site-engineer-supervisor": "demo.engineer",
    "procurement-officer": "demo.procurement",
    "finance-officer": "demo.finance",
    "contractor-subcontractor": "demo.contractor",
}


class SeededRolePermissionMatrixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.organization = Organization.objects.get(code="bsk-city-demo")
        cls.users = {
            username: get_user_model().objects.get(username=username)
            for username in SEEDED_USERS.values()
        }
        cls.role_assignments = {
            role_code: RoleAssignment.objects.get(
                user=cls.users[username],
                organization=cls.organization,
                role__code=role_code,
            )
            for role_code, username in SEEDED_USERS.items()
        }
        cls.road_project = Project.objects.get(code="DEMO-RD-001")

    def setUp(self):
        self.client = APIClient()

    def test_each_seeded_role_has_only_its_declared_permission_grants(self):
        for role_code, expected_permissions in SEEDED_ROLE_PERMISSIONS.items():
            with self.subTest(role=role_code):
                assignment = self.role_assignments[role_code]
                actual_permissions = set(
                    assignment.role.permissions.values_list("code", flat=True)
                )
                self.assertEqual(actual_permissions, expected_permissions)

    def test_read_api_access_matches_the_initial_role_matrix(self):
        roles = set(SEEDED_ROLE_PERMISSIONS)
        routes = {
            f"/api/projects/?organization={self.organization.pk}": roles,
            f"/api/projects/{self.road_project.pk}/schedule/": {
                "executive-management", "project-manager", "site-engineer-supervisor",
                "contractor-subcontractor",
            },
            "/api/workforce/workers/": {
                "executive-management", "project-manager", "site-engineer-supervisor",
            },
            "/api/contractors/contracts/": roles,
            "/api/contractors/progress-submissions/": {
                "executive-management", "project-manager", "site-engineer-supervisor",
                "procurement-officer", "contractor-subcontractor",
            },
            "/api/procurement/material-requests/": {
                "executive-management", "project-manager", "site-engineer-supervisor",
                "procurement-officer",
            },
            "/api/procurement/purchase-requests/": {
                "executive-management", "project-manager", "procurement-officer",
            },
            "/api/inventory/stock-locations/": {
                "executive-management", "project-manager", "procurement-officer",
            },
            "/api/finance/expenses/": {
                "executive-management", "project-manager", "finance-officer",
            },
            "/api/finance/approval-requests/": {
                "executive-management", "project-manager", "finance-officer",
            },
            "/api/issues/issues/": {
                "executive-management", "project-manager", "site-engineer-supervisor",
                "contractor-subcontractor",
            },
            "/api/documents/": roles,
            "/api/reports/project-status/": {
                "executive-management", "project-manager", "procurement-officer", "finance-officer",
            },
        }

        for role_code, username in SEEDED_USERS.items():
            self.client.force_authenticate(self.users[username])
            for path, allowed_roles in routes.items():
                with self.subTest(role=role_code, path=path):
                    response = self.client.get(path)
                    expected_status = (
                        status.HTTP_200_OK
                        if role_code in allowed_roles
                        else status.HTTP_403_FORBIDDEN
                    )
                    self.assertEqual(response.status_code, expected_status, response.data)

    def test_contractor_lists_only_assigned_project_and_unauthorized_writes_are_denied(self):
        contractor = self.users["demo.contractor"]
        self.client.force_authenticate(contractor)

        response = self.client.get(
            "/api/projects/",
            {"organization": str(self.organization.pk)},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        visible_ids = {
            row["id"] for row in response.data["data"]["results"]
        }
        self.assertEqual(visible_ids, {str(self.road_project.pk)})

        project_codes = (
            ("demo.engineer", "/api/finance/expenses/"),
            ("demo.finance", "/api/procurement/material-requests/"),
            ("demo.procurement", "/api/finance/expenses/"),
            ("demo.contractor", "/api/inventory/stock-locations/"),
        )
        for username, path in project_codes:
            self.client.force_authenticate(self.users[username])
            with self.subTest(username=username, path=path):
                response = self.client.post(path, {}, format="json")
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
