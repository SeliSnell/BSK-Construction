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
