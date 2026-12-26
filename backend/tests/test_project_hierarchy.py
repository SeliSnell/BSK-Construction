import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.organizations.models import Organization
from apps.projects.models import Development, DevelopmentPhase


class ProjectHierarchyAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="hierarchy-manager",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="BSK Development",
            code="bsk-development",
        )
        self.other_organization = Organization.objects.create(
            name="Other Development",
            code="other-development",
        )
        self.role = Role.objects.create(
            code="hierarchy-manager",
            name="Hierarchy Manager",
        )
        self.role.permissions.add(
            AccessPermission.objects.get(code="projects-view"),
            AccessPermission.objects.get(code="projects-manage"),
        )
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
        )
        self.client.force_authenticate(self.user)

    def test_create_development_and_audit_it(self):
        response = self.client.post(
            "/api/projects/developments/",
            {
                "organization": str(self.organization.pk),
                "name": "North City",
                "code": "north-city",
                "description": "Primary development",
                "location": "North district",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        development = Development.objects.get(code="north-city")
        self.assertEqual(development.organization, self.organization)
        event = AuditLog.objects.get(
            entity_type="projects.development",
            entity_id=str(development.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.organization_id, self.organization.pk)

    def test_list_development_is_limited_to_organization_scope(self):
        visible = Development.objects.create(
            organization=self.organization,
            name="Visible Development",
            code="visible-development",
        )
        Development.objects.create(
            organization=self.other_organization,
            name="Hidden Development",
            code="hidden-development",
        )

        response = self.client.get(
            "/api/projects/developments/",
            {"organization": str(self.organization.pk)},
        )

        self.assertEqual(response.status_code, 200)
        result_ids = {
            item["id"]
            for item in response.data["data"]["results"]
        }
        self.assertIn(str(visible.pk), result_ids)
        self.assertEqual(len(result_ids), 1)

    def test_development_names_and_codes_are_unique_per_organization(self):
        Development.objects.create(
            organization=self.organization,
            name="Existing Development",
            code="existing-development",
        )
        response = self.client.post(
            "/api/projects/developments/",
            {
                "organization": str(self.organization.pk),
                "name": "Existing Development",
                "code": "existing-development",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_cross_organization_development_create_is_forbidden(self):
        response = self.client.post(
            "/api/projects/developments/",
            {
                "organization": str(self.other_organization.pk),
                "name": "Cross Organization",
                "code": "cross-org",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(
            Development.objects.filter(code="cross-org").exists()
        )

    def test_create_phase_validates_dates_sequence_and_audits(self):
        development = Development.objects.create(
            organization=self.organization,
            name="Main Development",
            code="main-development",
        )
        response = self.client.post(
            "/api/projects/phases/",
            {
                "development": str(development.pk),
                "name": "Phase One",
                "code": "phase-one",
                "sequence": 1,
                "start_date": "2027-06-30",
                "end_date": "2027-01-01",
                "status": DevelopmentPhase.Status.PLANNED,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("end_date", response.data["errors"])

        response = self.client.post(
            "/api/projects/phases/",
            {
                "development": str(development.pk),
                "name": "Phase One",
                "code": "phase-one",
                "sequence": 1,
                "start_date": "2027-01-01",
                "end_date": "2027-06-30",
                "status": DevelopmentPhase.Status.PLANNED,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        phase = DevelopmentPhase.objects.get(code="phase-one")
        event = AuditLog.objects.get(
            entity_type="projects.developmentphase",
            entity_id=str(phase.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.organization_id, self.organization.pk)

    def test_phase_sequence_is_unique_within_development(self):
        development = Development.objects.create(
            organization=self.organization,
            name="Sequenced Development",
            code="sequenced-development",
        )
        DevelopmentPhase.objects.create(
            development=development,
            name="Existing Phase",
            code="existing-phase",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/phases/",
            {
                "development": str(development.pk),
                "name": "Duplicate Sequence",
                "code": "duplicate-sequence",
                "sequence": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_cross_organization_phase_create_is_forbidden(self):
        development = Development.objects.create(
            organization=self.other_organization,
            name="Hidden Development",
            code="hidden-development",
        )
        response = self.client.post(
            "/api/projects/phases/",
            {
                "development": str(development.pk),
                "name": "Hidden Phase",
                "code": "hidden-phase",
                "sequence": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_executive_management_full_crud_and_phase_filter_without_org_param(self):
        exec_user = get_user_model().objects.create_user(
            username="exec-crud-user",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=exec_user,
            organization=self.organization,
            role=Role.objects.get(code="executive-management"),
        )
        self.client.force_authenticate(user=exec_user)

        dev_res = self.client.post(
            "/api/projects/developments/",
            {
                "organization": str(self.organization.pk),
                "name": "Exec City Development",
                "code": "exec-city-dev",
            },
            format="json",
        )
        self.assertEqual(dev_res.status_code, 201)
        dev_id = dev_res.data["data"]["id"]

        self.assertEqual(
            self.client.patch(
                f"/api/projects/developments/{dev_id}/",
                {"name": "Exec City Development Updated"},
                format="json",
            ).status_code,
            200,
        )

        phase_res = self.client.post(
            "/api/projects/phases/",
            {
                "development": dev_id,
                "name": "Phase One",
                "code": "exec-phase-1",
                "sequence": 1,
            },
            format="json",
        )
        self.assertEqual(phase_res.status_code, 201)
        phase_id = phase_res.data["data"]["id"]

        # Exact request that previously returned 403 when selecting a development
        phases_list = self.client.get(f"/api/projects/phases/?development={dev_id}")
        self.assertEqual(phases_list.status_code, 200)
        self.assertEqual(
            [item["id"] for item in phases_list.data["data"]["results"]],
            [phase_id],
        )

        cat_res = self.client.post(
            "/api/projects/categories/",
            {
                "organization": str(self.organization.pk),
                "name": "Exec Roads",
                "code": "exec-roads",
            },
            format="json",
        )
        self.assertEqual(cat_res.status_code, 201)
        cat_id = cat_res.data["data"]["id"]

        self.assertEqual(
            self.client.patch(
                f"/api/projects/categories/{cat_id}/",
                {"name": "Exec Road Works"},
                format="json",
            ).status_code,
            200,
        )

        proj_res = self.client.post(
            "/api/projects/",
            {
                "organization": str(self.organization.pk),
                "development_phase": phase_id,
                "category": cat_id,
                "name": "Exec Road Project",
                "code": "exec-rd-001",
            },
            format="json",
        )
        self.assertEqual(proj_res.status_code, 201)
        proj_id = proj_res.data["data"]["id"]

        self.assertEqual(
            self.client.patch(
                f"/api/projects/{proj_id}/",
                {"name": "Exec Road Project Updated"},
                format="json",
            ).status_code,
            200,
        )

        site_res = self.client.post(
            "/api/projects/sites/",
            {
                "project": proj_id,
                "name": "Exec North Yard",
                "code": "exec-north",
            },
            format="json",
        )
        self.assertEqual(site_res.status_code, 201)
        site_id = site_res.data["data"]["id"]

        # Deleting a referenced category returns 400 (not 500) and rolls back delete audit
        blocked_cat_delete = self.client.delete(f"/api/projects/categories/{cat_id}/")
        self.assertEqual(blocked_cat_delete.status_code, 400)
        self.assertFalse(
            AuditLog.objects.filter(entity_id=cat_id, action="delete").exists()
        )

        self.assertEqual(
            self.client.delete(f"/api/projects/sites/{site_id}/").status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(f"/api/projects/{proj_id}/").status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(f"/api/projects/categories/{cat_id}/").status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(f"/api/projects/phases/{phase_id}/").status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(f"/api/projects/developments/{dev_id}/").status_code,
            204,
        )
