from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.issues.models import Issue
from apps.organizations.models import Organization
from apps.projects.models import Development, DevelopmentPhase, Project, ProjectCategory
from apps.quality.models import CorrectiveAction, QualityInspection
from apps.site_operations.models import SiteObservation, SiteReport


class CorrectiveActionAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.client = APIClient()
        self.manager = user_model.objects.create_user(
            username="action-manager",
            password="Strong-Password-2026!",
        )
        self.viewer = user_model.objects.create_user(
            username="action-viewer",
            password="Strong-Password-2026!",
        )
        self.assignee = user_model.objects.create_user(
            username="action-assignee",
            password="Strong-Password-2026!",
        )
        self.outsider = user_model.objects.create_user(
            username="action-outsider",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Corrective Action Organization",
            code="corrective-action-organization",
        )
        self.other_organization = Organization.objects.create(
            name="Other Corrective Action Organization",
            code="other-corrective-action-organization",
        )
        self.project = self.create_project(
            self.organization,
            "Corrective Action Project",
            "corrective-action-project",
        )
        self.other_project = self.create_project(
            self.organization,
            "Other Corrective Action Project",
            "other-corrective-action-project",
        )
        self.foreign_project = self.create_project(
            self.other_organization,
            "Foreign Corrective Action Project",
            "foreign-corrective-action-project",
        )
        self.assign(
            self.manager,
            self.organization,
            self.project,
            "quality-manage",
        )
        self.assign(
            self.manager,
            self.organization,
            self.project,
            "issues-manage",
        )
        self.assign(
            self.manager,
            self.organization,
            self.project,
            "site-reports-submit",
        )
        self.assign(
            self.viewer,
            self.organization,
            self.project,
            "quality-view",
        )
        self.assign(
            self.assignee,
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

        self.issue = Issue.objects.create(
            project=self.project,
            title="Cracked concrete edge",
            description="A concrete edge requires repair.",
            category=Issue.Category.QUALITY,
            reported_by=self.manager,
        )
        self.inspection = self.create_inspection(
            self.project,
            "Concrete inspection",
            self.manager,
        )
        self.site_observation = self.create_site_observation(
            self.project,
            "Cracked concrete field observation",
            self.manager,
            "2026-12-01",
        )
        self.other_project_inspection = self.create_inspection(
            self.other_project,
            "Other project inspection",
            self.manager,
        )
        self.foreign_project_inspection = self.create_inspection(
            self.foreign_project,
            "Foreign project inspection",
            self.outsider,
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

    def create_inspection(self, project, title, inspector):
        return QualityInspection.objects.create(
            project=project,
            inspection_type=QualityInspection.InspectionType.QUALITY,
            title=title,
            inspection_date="2026-12-01",
            findings="Repair is required.",
            outcome=QualityInspection.Outcome.FOLLOW_UP,
            inspected_by=inspector,
        )

    def create_site_observation(self, project, title, reporter, report_date):
        report = SiteReport.objects.create(
            project=project,
            report_type=SiteReport.ReportType.DAILY,
            report_date=report_date,
            submitted_by=reporter,
        )
        return SiteObservation.objects.create(
            report=report,
            category=SiteObservation.Category.QUALITY,
            title=title,
            description="Repair is required.",
            reported_by=reporter,
        )

    def action_payload(self, source_field, source, **overrides):
        payload = {
            "project": str(self.project.pk),
            "title": "Repair cracked concrete edge",
            "description": "Remove loose material and repair the damaged edge.",
            "assigned_to": str(self.assignee.pk),
            "due_date": "2026-12-12",
            source_field: str(source.pk),
        }
        payload.update(overrides)
        return payload

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def test_corrective_actions_link_to_exactly_one_supported_source(self):
        self.auth(self.manager)
        sources = (
            ("issue", self.issue),
            ("quality_inspection", self.inspection),
            ("site_observation", self.site_observation),
        )
        created_ids = set()
        for source_field, source in sources:
            response = self.client.post(
                "/api/quality/corrective-actions/",
                self.action_payload(source_field, source),
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
            self.assertEqual(
                str(response.data["data"][source_field]),
                str(source.pk),
            )
            self.assertEqual(response.data["data"]["reported_by"], self.manager.pk)
            created_ids.add(response.data["data"]["id"])

        missing_source = self.client.post(
            "/api/quality/corrective-actions/",
            {
                "project": str(self.project.pk),
                "title": "Unlinked action",
                "description": "This corrective action has no source record.",
            },
            format="json",
        )
        self.assertEqual(missing_source.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("source", missing_source.data["errors"])

        multiple_sources = self.client.post(
            "/api/quality/corrective-actions/",
            self.action_payload(
                "issue",
                self.issue,
                quality_inspection=str(self.inspection.pk),
            ),
            format="json",
        )
        self.assertEqual(multiple_sources.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("source", multiple_sources.data["errors"])
        self.assertEqual(CorrectiveAction.objects.filter(pk__in=created_ids).count(), 3)

    def test_corrective_action_permissions_and_project_scope(self):
        own_action = CorrectiveAction.objects.create(
            project=self.project,
            issue=self.issue,
            title="Owned project corrective action",
            description="Repair the concrete edge.",
            reported_by=self.manager,
        )
        other_action = CorrectiveAction.objects.create(
            project=self.other_project,
            quality_inspection=self.other_project_inspection,
            title="Other project corrective action",
            description="Repair the other project's defect.",
            reported_by=self.manager,
        )

        self.auth(self.viewer)
        response = self.client.get(
            "/api/quality/corrective-actions/?page_size=100"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            {row["id"] for row in response.data["data"]["results"]},
            {str(own_action.pk)},
        )
        self.assertEqual(
            self.client.patch(
                f"/api/quality/corrective-actions/{own_action.pk}/",
                {"title": "Unauthorized edit"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/quality/corrective-actions/",
                self.action_payload("issue", self.issue),
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(
                f"/api/quality/corrective-actions/{other_action.pk}/"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.manager)
        cross_project_source = self.client.post(
            "/api/quality/corrective-actions/",
            self.action_payload("quality_inspection", self.other_project_inspection),
            format="json",
        )
        self.assertEqual(
            cross_project_source.status_code,
            status.HTTP_400_BAD_REQUEST,
            cross_project_source.data,
        )
        self.assertIn("quality_inspection", cross_project_source.data["errors"])
        self.assertEqual(
            self.client.post(
                "/api/quality/corrective-actions/",
                self.action_payload(
                    "quality_inspection",
                    self.inspection,
                    assigned_to=str(self.outsider.pk),
                ),
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.get(
                f"/api/quality/corrective-actions/{own_action.pk}/"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        foreign_action = self.client.post(
            "/api/quality/corrective-actions/",
            self.action_payload(
                "quality_inspection",
                self.foreign_project_inspection,
            ),
            format="json",
        )
        self.assertEqual(foreign_action.status_code, status.HTTP_403_FORBIDDEN)

    def test_corrective_action_resolution_requires_note_and_is_audited(self):
        self.auth(self.manager)
        created = self.client.post(
            "/api/quality/corrective-actions/",
            self.action_payload("issue", self.issue),
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        action_id = created.data["data"]["id"]

        missing_note = self.client.patch(
            f"/api/quality/corrective-actions/{action_id}/",
            {"status": CorrectiveAction.Status.RESOLVED},
            format="json",
        )
        self.assertEqual(missing_note.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("resolution_note", missing_note.data["errors"])

        resolved = self.client.patch(
            f"/api/quality/corrective-actions/{action_id}/",
            {
                "status": CorrectiveAction.Status.RESOLVED,
                "resolution_note": "The concrete edge was repaired and inspected.",
            },
            format="json",
        )
        self.assertEqual(resolved.status_code, status.HTTP_200_OK, resolved.data)
        self.assertEqual(resolved.data["data"]["resolved_by"], self.manager.pk)
        self.assertTrue(resolved.data["data"]["resolved_at"])

        reopened = self.client.patch(
            f"/api/quality/corrective-actions/{action_id}/",
            {"status": CorrectiveAction.Status.IN_PROGRESS},
            format="json",
        )
        self.assertEqual(reopened.status_code, status.HTTP_200_OK, reopened.data)
        self.assertIsNone(reopened.data["data"]["resolved_by"])
        self.assertIsNone(reopened.data["data"]["resolved_at"])

        stale_note = self.client.patch(
            f"/api/quality/corrective-actions/{action_id}/",
            {"status": CorrectiveAction.Status.RESOLVED},
            format="json",
        )
        self.assertEqual(stale_note.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="quality.correctiveaction",
                entity_id=action_id,
                action=AuditAction.STATUS_CHANGE,
            ).count(),
            2,
        )

    def test_linked_source_records_cannot_be_deleted_without_auditing_false_deletes(self):
        self.auth(self.manager)
        source_records = (
            ("issue", self.issue, "issue"),
            ("quality_inspection", self.inspection, "inspection"),
            ("site_observation", self.site_observation, "observation"),
        )
        for source_field, source, _ in source_records:
            response = self.client.post(
                "/api/quality/corrective-actions/",
                self.action_payload(source_field, source),
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        issue_delete = self.client.delete(f"/api/issues/issues/{self.issue.pk}/")
        inspection_delete = self.client.delete(
            f"/api/quality/inspections/{self.inspection.pk}/"
        )
        observation_delete = self.client.delete(
            f"/api/site/observations/{self.site_observation.pk}/"
        )
        report_delete = self.client.delete(
            f"/api/site/reports/{self.site_observation.report_id}/"
        )
        for response in (
            issue_delete,
            inspection_delete,
            observation_delete,
            report_delete,
        ):
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("corrective_actions", response.data["errors"])

        self.assertTrue(Issue.objects.filter(pk=self.issue.pk).exists())
        self.assertTrue(
            QualityInspection.objects.filter(pk=self.inspection.pk).exists()
        )
        self.assertTrue(
            SiteObservation.objects.filter(pk=self.site_observation.pk).exists()
        )
        self.assertTrue(
            SiteReport.objects.filter(pk=self.site_observation.report_id).exists()
        )
        self.assertEqual(
            AuditLog.objects.filter(
                action=AuditAction.DELETE,
                entity_type__in=(
                    "issues.issue",
                    "quality.qualityinspection",
                    "site_operations.siteobservation",
                    "site_operations.sitereport",
                ),
            ).count(),
            0,
        )
