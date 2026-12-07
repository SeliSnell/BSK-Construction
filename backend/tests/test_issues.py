from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.issues.models import Issue, Risk
from apps.organizations.models import Organization
from apps.projects.models import Development, DevelopmentPhase, Project, ProjectCategory


class IssueRiskRegisterAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.client = APIClient()
        self.manager = user_model.objects.create_user(
            username="register-manager",
            password="Strong-Password-2026!",
        )
        self.viewer = user_model.objects.create_user(
            username="register-viewer",
            password="Strong-Password-2026!",
        )
        self.assignee = user_model.objects.create_user(
            username="register-assignee",
            password="Strong-Password-2026!",
        )
        self.outsider = user_model.objects.create_user(
            username="register-outsider",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Register Organization",
            code="register-organization",
        )
        self.other_organization = Organization.objects.create(
            name="Other Register Organization",
            code="other-register-organization",
        )
        self.project = self.create_project(self.organization, "Register Project", "register-project")
        self.other_project = self.create_project(self.organization, "Other Project", "other-project")
        self.foreign_project = self.create_project(
            self.other_organization,
            "Foreign Project",
            "foreign-project",
        )
        self.assign(
            self.manager,
            self.organization,
            self.project,
            "issues-manage",
        )
        self.assign(
            self.viewer,
            self.organization,
            self.project,
            "issues-view",
        )
        self.assign(
            self.assignee,
            self.organization,
            self.project,
            "issues-view",
        )
        self.assign(
            self.outsider,
            self.other_organization,
            self.foreign_project,
            "issues-manage",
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

    def test_issue_register_is_project_scoped_and_write_permission_is_separate(self):
        own_issue = Issue.objects.create(
            project=self.project,
            title="Owned project issue",
            description="Visible to the assigned project.",
            category=Issue.Category.SCHEDULE,
            reported_by=self.manager,
        )
        other_issue = Issue.objects.create(
            project=self.other_project,
            title="Other project issue",
            description="Outside the assigned project.",
            category=Issue.Category.QUALITY,
            reported_by=self.manager,
        )

        self.auth(self.viewer)
        response = self.client.get("/api/issues/issues/?page_size=100")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            {row["id"] for row in response.data["data"]["results"]},
            {str(own_issue.pk)},
        )
        self.assertEqual(
            self.client.patch(
                f"/api/issues/issues/{own_issue.pk}/",
                {"title": "Unauthorized edit"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(f"/api/issues/issues/{other_issue.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.manager)
        created = self.client.post(
            "/api/issues/issues/",
            {
                "project": str(self.project.pk),
                "title": "New project issue",
                "description": "A project-scoped issue.",
                "category": Issue.Category.SAFETY,
                "priority": Issue.Rating.HIGH,
                "severity": Issue.Rating.CRITICAL,
                "assigned_to": str(self.assignee.pk),
                "due_date": date.today().isoformat(),
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["data"]["reported_by"], self.manager.pk)
        self.assertEqual(
            self.client.post(
                "/api/issues/issues/",
                {
                    "project": str(self.foreign_project.pk),
                    "title": "Cross-organization issue",
                    "description": "Must remain outside this manager's scope.",
                    "category": Issue.Category.SAFETY,
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/issues/issues/",
                {
                    "project": str(self.project.pk),
                    "title": "Out-of-scope assignee",
                    "description": "An assignee from another organization is invalid.",
                    "category": Issue.Category.SAFETY,
                    "assigned_to": str(self.outsider.pk),
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="issues.issue",
                entity_id=created.data["data"]["id"],
                action=AuditAction.CREATE,
            ).count(),
            1,
        )

    def test_issue_escalation_and_resolution_require_reasons_and_are_audited(self):
        issue = Issue.objects.create(
            project=self.project,
            title="Escalation test issue",
            description="An active register issue.",
            category=Issue.Category.QUALITY,
            reported_by=self.manager,
        )
        self.auth(self.manager)

        missing_escalation_note = self.client.post(
            f"/api/issues/issues/{issue.pk}/escalate/",
            {"reason": "   "},
            format="json",
        )
        self.assertEqual(missing_escalation_note.status_code, status.HTTP_400_BAD_REQUEST)
        escalated = self.client.post(
            f"/api/issues/issues/{issue.pk}/escalate/",
            {"reason": "Requires executive attention."},
            format="json",
        )
        self.assertEqual(escalated.status_code, status.HTTP_200_OK, escalated.data)
        self.assertTrue(escalated.data["data"]["is_escalated"])
        self.assertTrue(escalated.data["data"]["escalated_at"])

        missing_resolution = self.client.patch(
            f"/api/issues/issues/{issue.pk}/",
            {"status": Issue.Status.RESOLVED},
            format="json",
        )
        self.assertEqual(missing_resolution.status_code, status.HTTP_400_BAD_REQUEST)
        resolved = self.client.patch(
            f"/api/issues/issues/{issue.pk}/",
            {
                "status": Issue.Status.RESOLVED,
                "resolution_note": "The project team completed the corrective work.",
            },
            format="json",
        )
        self.assertEqual(resolved.status_code, status.HTTP_200_OK, resolved.data)
        self.assertEqual(resolved.data["data"]["status"], Issue.Status.RESOLVED)
        self.assertTrue(resolved.data["data"]["resolved_at"])
        self.assertEqual(resolved.data["data"]["resolved_by"], self.manager.pk)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="issues.issue",
                entity_id=str(issue.pk),
                action=AuditAction.STATUS_CHANGE,
            ).count(),
            2,
        )

    def test_risk_register_validates_score_and_exposes_project_risk_rating(self):
        self.auth(self.manager)
        created = self.client.post(
            "/api/issues/risks/",
            {
                "project": str(self.project.pk),
                "title": "Uncertain utility relocation",
                "description": "The relocation may delay planned site works.",
                "category": Risk.Category.SCHEDULE,
                "likelihood": 4,
                "impact": 5,
                "status": Risk.Status.MONITORING,
                "mitigation_plan": "Confirm the relocation sequence with the utility provider.",
                "assigned_to": str(self.assignee.pk),
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_400_BAD_REQUEST)

        created = self.client.post(
            "/api/issues/risks/",
            {
                "project": str(self.project.pk),
                "title": "Uncertain utility relocation",
                "description": "The relocation may delay planned site works.",
                "category": Risk.Category.SCHEDULE,
                "likelihood": 4,
                "impact": 5,
                "mitigation_plan": "Confirm the relocation sequence with the utility provider.",
                "assigned_to": str(self.assignee.pk),
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["data"]["risk_score"], 20)
        self.assertEqual(created.data["data"]["risk_level"], "critical")
        self.assertEqual(created.data["data"]["status"], Risk.Status.IDENTIFIED)

        invalid_score = self.client.post(
            "/api/issues/risks/",
            {
                "project": str(self.project.pk),
                "title": "Invalid likelihood",
                "description": "Likelihood must remain between one and five.",
                "category": Risk.Category.COST,
                "likelihood": 6,
                "impact": 2,
            },
            format="json",
        )
        self.assertEqual(invalid_score.status_code, status.HTTP_400_BAD_REQUEST)

        closed_without_note = self.client.patch(
            f"/api/issues/risks/{created.data['data']['id']}/",
            {"status": Risk.Status.CLOSED},
            format="json",
        )
        self.assertEqual(closed_without_note.status_code, status.HTTP_400_BAD_REQUEST)

        closed = self.client.patch(
            f"/api/issues/risks/{created.data['data']['id']}/",
            {
                "status": Risk.Status.CLOSED,
                "resolution_note": "The utility provider confirmed the new date.",
            },
            format="json",
        )
        self.assertEqual(closed.status_code, status.HTTP_200_OK, closed.data)
        self.assertEqual(closed.data["data"]["resolved_by"], self.manager.pk)
        self.assertTrue(closed.data["data"]["resolved_at"])
