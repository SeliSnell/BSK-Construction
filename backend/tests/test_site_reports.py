from django.contrib.auth import get_user_model
from django.test import TestCase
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
from apps.site_operations.models import (
    AttendanceRecord,
    SiteReport,
    SiteReportActivity,
    WorkforceDeployment,
)


class SiteReportAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="site-engineer",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Site Operations Org",
            code="site-operations-org",
        )
        self.other_organization = Organization.objects.create(
            name="Other Site Org",
            code="other-site-org",
        )
        submit_role = Role.objects.create(
            code="site-report-submit-role",
            name="Site Report Submit Role",
        )
        submit_role.permissions.add(
            AccessPermission.objects.get(code="site-reports-submit"),
            AccessPermission.objects.get(code="workforce-view"),
            AccessPermission.objects.get(code="workforce-manage"),
        )
        RoleAssignment.objects.create(
            user=self.user,
            role=submit_role,
            organization=self.organization,
        )
        self.development = Development.objects.create(
            organization=self.organization,
            name="Site Development",
            code="site-development",
        )
        self.phase = DevelopmentPhase.objects.create(
            development=self.development,
            name="Site Phase",
            code="site-phase",
            sequence=1,
        )
        self.category = ProjectCategory.objects.create(
            organization=self.organization,
            name="Infrastructure",
            code="infrastructure",
        )
        self.project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Site Report Project",
            code="site-report-project",
        )
        self.client.force_authenticate(self.user)

    def test_create_daily_report_and_activity(self):
        response = self.client.post(
            "/api/site/reports/",
            {
                "project": str(self.project.pk),
                "report_type": SiteReport.ReportType.DAILY,
                "report_date": "2027-01-15",
                "weather": "Dry",
                "work_summary": "Survey works completed.",
                "delays": "None",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        report = SiteReport.objects.get(project=self.project)
        self.assertEqual(report.submitted_by, self.user)
        self.assertEqual(report.status, SiteReport.Status.DRAFT)
        event = AuditLog.objects.get(
            entity_type="site_operations.sitereport",
            entity_id=str(report.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)

        work_package = WorkPackage.objects.create(
            project=self.project,
            name="Survey Package",
            code="survey-package",
            sequence=1,
        )
        task = Task.objects.create(
            project=self.project,
            work_package=work_package,
            name="Survey",
            code="survey",
            sequence=1,
        )
        activity_response = self.client.post(
            "/api/site/activities/",
            {
                "report": str(report.pk),
                "work_package": str(work_package.pk),
                "task": str(task.pk),
                "description": "Boundary survey",
                "work_completed": "Northern section completed",
                "quantity": "125.50",
                "unit": "m",
                "sequence": 1,
            },
            format="json",
        )

        self.assertEqual(activity_response.status_code, 201)
        activity = SiteReportActivity.objects.get(report=report)
        self.assertEqual(activity.task, task)

    def test_periodic_report_requires_period_dates(self):
        response = self.client.post(
            "/api/site/reports/",
            {
                "project": str(self.project.pk),
                "report_type": SiteReport.ReportType.WEEKLY,
                "report_date": "2027-01-15",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("period_end", response.data["errors"])

    def test_period_end_cannot_precede_period_start(self):
        response = self.client.post(
            "/api/site/reports/",
            {
                "project": str(self.project.pk),
                "report_type": SiteReport.ReportType.PERIODIC,
                "report_date": "2027-01-31",
                "period_start": "2027-01-31",
                "period_end": "2027-01-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("period_end", response.data["errors"])

    def test_submit_and_review_report_with_status_audit(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-02-01",
            submitted_by=self.user,
        )
        submit_response = self.client.post(
            f"/api/site/reports/{report.pk}/submit/",
        )
        self.assertEqual(submit_response.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.status, SiteReport.Status.SUBMITTED)

        reviewer = get_user_model().objects.create_user(
            username="project-reviewer",
            password="Strong-Password-2026!",
        )
        review_role = Role.objects.create(
            code="site-report-review-role",
            name="Site Report Review Role",
        )
        review_role.permissions.add(
            AccessPermission.objects.get(code="site-reports-review"),
        )
        RoleAssignment.objects.create(
            user=reviewer,
            role=review_role,
            organization=self.organization,
        )
        self.client.force_authenticate(reviewer)

        review_response = self.client.post(
            f"/api/site/reports/{report.pk}/review/",
            {"decision": "approved", "supervisor_comment": "Accepted"},
            format="json",
        )
        self.assertEqual(review_response.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.status, SiteReport.Status.APPROVED)
        self.assertEqual(report.reviewed_by, reviewer)
        event = AuditLog.objects.filter(
            entity_type="site_operations.sitereport",
            entity_id=str(report.pk),
        ).latest("created_at")
        self.assertEqual(event.action, AuditAction.STATUS_CHANGE)

    def test_activity_must_match_report_project(self):
        other_development = Development.objects.create(
            organization=self.other_organization,
            name="Other Site Development",
            code="other-site-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Other Site Phase",
            code="other-site-phase",
            sequence=1,
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_organization,
            name="Other Site Category",
            code="other-site-category",
        )
        other_project = Project.objects.create(
            organization=self.other_organization,
            development_phase=other_phase,
            category=other_category,
            name="Other Site Project",
            code="other-site-project",
        )
        other_report = SiteReport.objects.create(
            project=other_project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-02-02",
            submitted_by=self.user,
        )

        response = self.client.post(
            "/api/site/activities/",
            {
                "report": str(other_report.pk),
                "description": "Cross-project activity",
                "sequence": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_report_list_and_detail_are_project_scoped(self):
        visible = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-03-01",
            submitted_by=self.user,
        )
        other_development = Development.objects.create(
            organization=self.other_organization,
            name="Hidden Site Development",
            code="hidden-site-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Hidden Site Phase",
            code="hidden-site-phase",
            sequence=1,
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_organization,
            name="Hidden Site Category",
            code="hidden-site-category",
        )
        hidden_project = Project.objects.create(
            organization=self.other_organization,
            development_phase=other_phase,
            category=other_category,
            name="Hidden Site Project",
            code="hidden-site-project",
        )
        hidden = SiteReport.objects.create(
            project=hidden_project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-03-02",
            submitted_by=self.user,
        )

        list_response = self.client.get(
            "/api/site/reports/",
            {"project": str(self.project.pk)},
        )
        self.assertEqual(list_response.status_code, 200)
        ids = {
            item["id"]
            for item in list_response.data["data"]["results"]
        }
        self.assertEqual(ids, {str(visible.pk)})

        detail_response = self.client.get(
            f"/api/site/reports/{hidden.pk}/",
        )
        self.assertEqual(detail_response.status_code, 403)

    def test_create_workforce_deployment_and_attendance(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-04-01",
            submitted_by=self.user,
        )
        deployment_response = self.client.post(
            "/api/site/workforce-deployments/",
            {
                "project": str(self.project.pk),
                "report": str(report.pk),
                "user": str(self.user.pk),
                "role_title": "Site Supervisor",
                "shift": "Day",
                "deployment_date": "2027-04-01",
            },
            format="json",
        )

        self.assertEqual(deployment_response.status_code, 201)
        deployment = WorkforceDeployment.objects.get(project=self.project)
        event = AuditLog.objects.get(
            entity_type="site_operations.workforcedeployment",
            entity_id=str(deployment.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.project_id, self.project.pk)

        attendance_response = self.client.post(
            "/api/site/attendance/",
            {
                "deployment": str(deployment.pk),
                "report": str(report.pk),
                "attendance_date": "2027-04-01",
                "status": AttendanceRecord.Status.PRESENT,
                "check_in": "08:00:00",
                "check_out": "17:00:00",
                "hours_worked": "8.50",
            },
            format="json",
        )

        self.assertEqual(attendance_response.status_code, 201)
        attendance = AttendanceRecord.objects.get(deployment=deployment)
        self.assertEqual(attendance.recorded_by, self.user)

    def test_workforce_report_and_attendance_must_match_project(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-04-02",
            submitted_by=self.user,
        )
        deployment_response = self.client.post(
            "/api/site/workforce-deployments/",
            {
                "project": str(self.project.pk),
                "report": str(report.pk),
                "user": str(self.user.pk),
                "deployment_date": "2027-04-02",
            },
            format="json",
        )
        self.assertEqual(deployment_response.status_code, 201)
        deployment = WorkforceDeployment.objects.get(project=self.project)

        other_development = Development.objects.create(
            organization=self.other_organization,
            name="Attendance Other Development",
            code="attendance-other-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Attendance Other Phase",
            code="attendance-other-phase",
            sequence=1,
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_organization,
            name="Attendance Other Category",
            code="attendance-other-category",
        )
        other_project = Project.objects.create(
            organization=self.other_organization,
            development_phase=other_phase,
            category=other_category,
            name="Attendance Other Project",
            code="attendance-other-project",
        )
        other_report = SiteReport.objects.create(
            project=other_project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-04-02",
            submitted_by=self.user,
        )
        response = self.client.post(
            "/api/site/attendance/",
            {
                "deployment": str(deployment.pk),
                "report": str(other_report.pk),
                "attendance_date": "2027-04-02",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("report", response.data["errors"])

    def test_attendance_rejects_invalid_date_and_times(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-04-03",
            submitted_by=self.user,
        )
        deployment = WorkforceDeployment.objects.create(
            project=self.project,
            report=report,
            user=self.user,
            deployment_date="2027-04-03",
        )
        date_response = self.client.post(
            "/api/site/attendance/",
            {
                "deployment": str(deployment.pk),
                "report": str(report.pk),
                "attendance_date": "2027-04-04",
            },
            format="json",
        )
        self.assertEqual(date_response.status_code, 400)
        self.assertIn("attendance_date", date_response.data["errors"])

        time_response = self.client.post(
            "/api/site/attendance/",
            {
                "deployment": str(deployment.pk),
                "report": str(report.pk),
                "attendance_date": "2027-04-03",
                "check_in": "18:00:00",
                "check_out": "08:00:00",
            },
            format="json",
        )
        self.assertEqual(time_response.status_code, 400)
        self.assertIn("check_out", time_response.data["errors"])

    def test_attendance_is_hidden_across_projects(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-04-04",
            submitted_by=self.user,
        )
        deployment = WorkforceDeployment.objects.create(
            project=self.project,
            report=report,
            user=self.user,
            deployment_date="2027-04-04",
        )
        attendance = AttendanceRecord.objects.create(
            deployment=deployment,
            report=report,
            attendance_date="2027-04-04",
            recorded_by=self.user,
        )
        other_role = Role.objects.create(
            code="other-project-workforce",
            name="Other Project Workforce",
        )
        other_role.permissions.add(
            AccessPermission.objects.get(code="workforce-view"),
        )
        other_project_user = get_user_model().objects.create_user(
            username="other-project-workforce",
            password="Strong-Password-2026!",
        )
        other_development = Development.objects.create(
            organization=self.other_organization,
            name="Hidden Workforce Development",
            code="hidden-workforce-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Hidden Workforce Phase",
            code="hidden-workforce-phase",
            sequence=1,
        )
        RoleAssignment.objects.create(
            user=other_project_user,
            role=other_role,
            organization=self.other_organization,
        )
        self.client.force_authenticate(other_project_user)

        response = self.client.get(
            f"/api/site/attendance/{attendance.pk}/",
        )

        self.assertEqual(response.status_code, 403)
