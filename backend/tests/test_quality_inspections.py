from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.organizations.models import Organization
from apps.projects.models import (
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
    Task,
    WorkPackage,
)
from apps.quality.models import QualityInspection


class QualityInspectionAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.client = APIClient()
        self.manager = user_model.objects.create_user(
            username="inspection-manager",
            password="Strong-Password-2026!",
        )
        self.viewer = user_model.objects.create_user(
            username="inspection-viewer",
            password="Strong-Password-2026!",
        )
        self.outsider = user_model.objects.create_user(
            username="inspection-outsider",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Inspection Organization",
            code="inspection-organization",
        )
        self.other_organization = Organization.objects.create(
            name="Other Inspection Organization",
            code="other-inspection-organization",
        )
        self.project = self.create_project(
            self.organization,
            "Inspection Project",
            "inspection-project",
        )
        self.other_project = self.create_project(
            self.organization,
            "Other Inspection Project",
            "other-inspection-project",
        )
        self.foreign_project = self.create_project(
            self.other_organization,
            "Foreign Inspection Project",
            "foreign-inspection-project",
        )
        self.assign(
            self.manager,
            self.organization,
            self.project,
            "quality-manage",
        )
        self.assign(
            self.viewer,
            self.organization,
            self.project,
            "quality-view",
        )
        self.assign(
            self.outsider,
            self.other_organization,
            self.foreign_project,
            "quality-manage",
        )

    def create_project(self, organization, name, code):
        development = Development.objects.create(
            organization=organization,
            name=f"{name} Development",
            code=f"{code}-development",
        )
        phase = DevelopmentPhase.objects.create(
            development=development,
            name=f"{name} Phase",
            code=f"{code}-phase",
            sequence=1,
        )
        category = ProjectCategory.objects.create(
            organization=organization,
            name=f"{name} Category",
            code=f"{code}-category",
        )
        return Project.objects.create(
            organization=organization,
            development_phase=phase,
            category=category,
            name=name,
            code=code,
        )

    def assign(self, user, organization, project, permission_code):
        role = Role.objects.create(
            code=f"{user.username}-{permission_code}",
            name=f"{user.username} {permission_code}",
        )
        role.permissions.add(AccessPermission.objects.get(code=permission_code))
        RoleAssignment.objects.create(
            user=user,
            role=role,
            organization=organization,
            project_id=project.pk,
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def payload(self, project=None, **overrides):
        data = {
            "project": str((project or self.project).pk),
            "inspection_type": QualityInspection.InspectionType.QUALITY,
            "title": "Concrete surface inspection",
            "inspection_date": "2026-12-01",
            "location": "Road section A",
            "scope": "Inspect the completed concrete pour.",
            "findings": "Surface is level with no visible voids.",
            "outcome": QualityInspection.Outcome.PASS,
        }
        data.update(overrides)
        return data

    def test_quality_inspections_are_project_scoped_and_read_write_permissions_are_separate(self):
        own_inspection = QualityInspection.objects.create(
            project=self.project,
            inspection_type=QualityInspection.InspectionType.QUALITY,
            title="Owned project inspection",
            inspection_date="2026-12-01",
            findings="No visible defects.",
            outcome=QualityInspection.Outcome.PASS,
            inspected_by=self.manager,
        )
        other_inspection = QualityInspection.objects.create(
            project=self.other_project,
            inspection_type=QualityInspection.InspectionType.SAFETY,
            title="Other project inspection",
            inspection_date="2026-12-02",
            findings="Guardrails are in place.",
            outcome=QualityInspection.Outcome.PASS,
            inspected_by=self.manager,
        )

        self.auth(self.viewer)
        response = self.client.get("/api/quality/inspections/?page_size=100")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            {row["id"] for row in response.data["data"]["results"]},
            {str(own_inspection.pk)},
        )
        self.assertEqual(
            self.client.patch(
                f"/api/quality/inspections/{own_inspection.pk}/",
                {"title": "Unauthorized edit"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/quality/inspections/",
                self.payload(),
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(
                f"/api/quality/inspections/{other_inspection.pk}/"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.manager)
        created = self.client.post(
            "/api/quality/inspections/",
            self.payload(
                inspection_type=QualityInspection.InspectionType.SAFETY,
                outcome=QualityInspection.Outcome.FOLLOW_UP,
                findings="Temporary edge protection needs a follow-up check.",
            ),
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["data"]["inspected_by"], self.manager.pk)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="quality.qualityinspection",
                entity_id=created.data["data"]["id"],
                action=AuditAction.CREATE,
            ).count(),
            1,
        )
        self.assertEqual(
            self.client.post(
                "/api/quality/inspections/",
                self.payload(project=self.foreign_project),
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.get(
                f"/api/quality/inspections/{own_inspection.pk}/"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_inspection_work_package_and_task_must_match_project_and_each_other(self):
        own_package = WorkPackage.objects.create(
            project=self.project,
            name="Owned inspection package",
            code="owned-inspection-package",
            sequence=1,
        )
        own_task = Task.objects.create(
            project=self.project,
            work_package=own_package,
            name="Owned inspection task",
            code="owned-inspection-task",
            sequence=1,
        )
        other_package = WorkPackage.objects.create(
            project=self.other_project,
            name="Other inspection package",
            code="other-inspection-package",
            sequence=1,
        )
        other_task = Task.objects.create(
            project=self.other_project,
            work_package=other_package,
            name="Other inspection task",
            code="other-inspection-task",
            sequence=1,
        )
        self.auth(self.manager)

        cross_project_package = self.client.post(
            "/api/quality/inspections/",
            self.payload(work_package=str(other_package.pk)),
            format="json",
        )
        self.assertEqual(
            cross_project_package.status_code,
            status.HTTP_400_BAD_REQUEST,
            cross_project_package.data,
        )
        self.assertIn("work_package", cross_project_package.data["errors"])

        mismatched_task = self.client.post(
            "/api/quality/inspections/",
            self.payload(
                work_package=str(own_package.pk),
                task=str(other_task.pk),
            ),
            format="json",
        )
        self.assertEqual(
            mismatched_task.status_code,
            status.HTTP_400_BAD_REQUEST,
            mismatched_task.data,
        )
        self.assertIn("task", mismatched_task.data["errors"])

        valid = self.client.post(
            "/api/quality/inspections/",
            self.payload(
                work_package=str(own_package.pk),
                task=str(own_task.pk),
            ),
            format="json",
        )
        self.assertEqual(valid.status_code, status.HTTP_201_CREATED, valid.data)

    def test_inspection_type_and_outcome_reject_unsupported_values(self):
        self.auth(self.manager)
        unsupported_type = self.client.post(
            "/api/quality/inspections/",
            self.payload(inspection_type="environment"),
            format="json",
        )
        self.assertEqual(
            unsupported_type.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("inspection_type", unsupported_type.data["errors"])

        unsupported_outcome = self.client.post(
            "/api/quality/inspections/",
            self.payload(outcome="unknown"),
            format="json",
        )
        self.assertEqual(
            unsupported_outcome.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("outcome", unsupported_outcome.data["errors"])
