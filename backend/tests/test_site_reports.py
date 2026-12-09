from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.organizations.models import Organization
from apps.inventory.models import Material, MaterialAllocation, StockBalance, StockLocation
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
    EquipmentUsage,
    MaterialConsumption,
    SiteObservation,
    SiteReport,
    SiteReportAttachment,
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
            AccessPermission.objects.get(code="equipment-view"),
            AccessPermission.objects.get(code="equipment-manage"),
            AccessPermission.objects.get(code="materials-consumption-view"),
            AccessPermission.objects.get(code="materials-consumption-manage"),
            AccessPermission.objects.get(code="issues-view"),
            AccessPermission.objects.get(code="issues-manage"),
            AccessPermission.objects.get(code="quality-view"),
            AccessPermission.objects.get(code="quality-manage"),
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
        submitter_review_response = self.client.post(
            f"/api/site/reports/{report.pk}/review/",
            {"decision": "approved"},
            format="json",
        )
        self.assertEqual(submitter_review_response.status_code, 403)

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

        reviewer_read_response = self.client.get(
            f"/api/site/reports/{report.pk}/",
        )
        self.assertEqual(reviewer_read_response.status_code, 200)
        reviewer_create_response = self.client.post(
            "/api/site/reports/",
            {"project": str(self.project.pk)},
            format="json",
        )
        self.assertEqual(reviewer_create_response.status_code, 403)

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

    def test_returned_report_can_be_corrected_and_resubmitted(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-02-02",
            submitted_by=self.user,
        )
        self.client.post(f"/api/site/reports/{report.pk}/submit/")
        reviewer = get_user_model().objects.create_user(
            username="returning-reviewer",
            password="Strong-Password-2026!",
        )
        review_role = Role.objects.create(
            code="returning-reviewer-role",
            name="Returning Reviewer Role",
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
            {"decision": "returned", "supervisor_comment": "Add the inspection result."},
            format="json",
        )
        self.assertEqual(review_response.status_code, 200)

        self.client.force_authenticate(self.user)
        update_response = self.client.patch(
            f"/api/site/reports/{report.pk}/",
            {"work_summary": "Inspection result added."},
            format="json",
        )
        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(
            update_response.data["data"]["work_summary"],
            "Inspection result added.",
        )
        submit_response = self.client.post(
            f"/api/site/reports/{report.pk}/submit/",
        )
        self.assertEqual(submit_response.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.work_summary, "Inspection result added.")
        self.assertEqual(report.status, SiteReport.Status.SUBMITTED)
        self.assertIsNone(report.reviewed_by)
        self.assertIsNone(report.reviewed_at)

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

    def test_create_equipment_usage_and_record_audit(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-05-01",
            submitted_by=self.user,
        )

        response = self.client.post(
            "/api/site/equipment-usage/",
            {
                "project": str(self.project.pk),
                "report": str(report.pk),
                "equipment_name": "Excavator",
                "equipment_identifier": "EX-014",
                "usage_date": "2027-05-01",
                "hours_used": "6.50",
                "operator": str(self.user.pk),
                "notes": "Trenching, north section.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        usage = EquipmentUsage.objects.get(project=self.project)
        self.assertEqual(usage.recorded_by, self.user)
        self.assertEqual(usage.report, report)
        event = AuditLog.objects.get(
            entity_type="site_operations.equipmentusage",
            entity_id=str(usage.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.project_id, self.project.pk)

        list_response = self.client.get(
            "/api/site/equipment-usage/",
            {"project": str(self.project.pk), "report": str(report.pk)},
        )
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(
            {
                item["id"]
                for item in list_response.data["data"]["results"]
            },
            {str(usage.pk)},
        )

    def test_equipment_usage_requires_matching_draft_report_date(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-05-02",
            submitted_by=self.user,
        )
        payload = {
            "project": str(self.project.pk),
            "report": str(report.pk),
            "equipment_name": "Concrete mixer",
            "usage_date": "2027-05-03",
            "hours_used": "2.00",
        }

        date_response = self.client.post(
            "/api/site/equipment-usage/",
            payload,
            format="json",
        )
        self.assertEqual(date_response.status_code, 400)
        self.assertIn("report", date_response.data["errors"])

        report.report_date = "2027-05-03"
        report.save(update_fields=("report_date",))
        report.status = SiteReport.Status.SUBMITTED
        report.save(update_fields=("status",))
        payload["usage_date"] = "2027-05-03"
        submitted_response = self.client.post(
            "/api/site/equipment-usage/",
            payload,
            format="json",
        )
        self.assertEqual(submitted_response.status_code, 400)
        self.assertIn("report", submitted_response.data["errors"])

        usage = EquipmentUsage.objects.create(
            project=self.project,
            report=report,
            equipment_name="Concrete mixer",
            usage_date=report.report_date,
            hours_used="2.00",
            recorded_by=self.user,
        )
        update_response = self.client.patch(
            f"/api/site/equipment-usage/{usage.pk}/",
            {"report": None, "notes": "Attempt to edit submitted usage."},
            format="json",
        )
        delete_response = self.client.delete(
            f"/api/site/equipment-usage/{usage.pk}/",
        )
        self.assertEqual(update_response.status_code, 400)
        self.assertIn("report", update_response.data["errors"])
        self.assertEqual(delete_response.status_code, 400)

    def test_equipment_usage_is_hidden_without_project_permission(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-05-04",
            submitted_by=self.user,
        )
        usage = EquipmentUsage.objects.create(
            project=self.project,
            report=report,
            equipment_name="Tower crane",
            usage_date=report.report_date,
            hours_used="4.00",
            recorded_by=self.user,
        )
        viewer = get_user_model().objects.create_user(
            username="equipment-unassigned",
            password="Strong-Password-2026!",
        )
        viewer_role = Role.objects.create(
            code="equipment-unassigned-viewer",
            name="Equipment Unassigned Viewer",
        )
        RoleAssignment.objects.create(
            user=viewer,
            role=viewer_role,
            organization=self.organization,
        )
        self.client.force_authenticate(viewer)

        detail_response = self.client.get(
            f"/api/site/equipment-usage/{usage.pk}/",
        )
        list_response = self.client.get(
            "/api/site/equipment-usage/",
            {"project": str(self.project.pk)},
        )

        self.assertEqual(detail_response.status_code, 403)
        self.assertEqual(list_response.status_code, 403)

    def test_create_material_consumption_and_record_audit(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-06-01",
            submitted_by=self.user,
        )
        work_package = WorkPackage.objects.create(
            project=self.project,
            name="Foundation Package",
            code="foundation-package",
            sequence=1,
        )
        task = Task.objects.create(
            project=self.project,
            work_package=work_package,
            name="Pour footing",
            code="pour-footing",
            sequence=1,
        )
        allocation = self.make_material_allocation("CEM-42.5", "bags", "20.000")

        response = self.client.post(
            "/api/site/material-consumption/",
            {
                "project": str(self.project.pk),
                "report": str(report.pk),
                "work_package": str(work_package.pk),
                "task": str(task.pk),
                "allocation": str(allocation.pk),
                "material_name": "Cement",
                "material_identifier": "CEM-42.5",
                "consumption_date": "2027-06-01",
                "quantity": "12.375",
                "unit": "bags",
                "notes": "Footing pour, north section.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        consumption = MaterialConsumption.objects.get(project=self.project)
        self.assertEqual(consumption.recorded_by, self.user)
        self.assertEqual(consumption.report, report)
        self.assertEqual(consumption.work_package, work_package)
        self.assertEqual(consumption.task, task)
        self.assertEqual(consumption.allocation, allocation)
        self.assertEqual(consumption.stock_movement.quantity, consumption.quantity)
        allocation.refresh_from_db()
        self.assertEqual(allocation.remaining_quantity, 7.625)
        self.assertEqual(
            StockBalance.objects.get(location=allocation.destination_location, material=allocation.material).quantity_on_hand,
            7.625,
        )
        event = AuditLog.objects.get(
            entity_type="site_operations.materialconsumption",
            entity_id=str(consumption.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.project_id, self.project.pk)

        list_response = self.client.get(
            "/api/site/material-consumption/",
            {
                "project": str(self.project.pk),
                "work_package": str(work_package.pk),
            },
        )
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(
            {
                item["id"]
                for item in list_response.data["data"]["results"]
            },
            {str(consumption.pk)},
        )

    def test_material_consumption_validates_project_report_and_quantity(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-06-02",
            submitted_by=self.user,
        )
        work_package = WorkPackage.objects.create(
            project=self.project,
            name="Road Package",
            code="road-package",
            sequence=1,
        )
        task = Task.objects.create(
            project=self.project,
            work_package=work_package,
            name="Grade road",
            code="grade-road",
            sequence=1,
        )
        other_work_package = WorkPackage.objects.create(
            project=self.project,
            name="Drainage Package",
            code="drainage-package",
            sequence=2,
        )
        payload = {
            "project": str(self.project.pk),
            "report": str(report.pk),
            "work_package": str(other_work_package.pk),
            "task": str(task.pk),
            "material_name": "Aggregate",
            "consumption_date": "2027-06-02",
            "quantity": "1.00",
            "unit": "m3",
        }
        allocation = self.make_material_allocation("AGG", "m3", "10.000")
        payload["allocation"] = str(allocation.pk)
        task_response = self.client.post(
            "/api/site/material-consumption/",
            payload,
            format="json",
        )
        self.assertEqual(task_response.status_code, 400)
        self.assertIn("task", task_response.data["errors"])

        payload["work_package"] = str(work_package.pk)
        payload["quantity"] = "0"
        quantity_response = self.client.post(
            "/api/site/material-consumption/",
            payload,
            format="json",
        )
        self.assertEqual(quantity_response.status_code, 400)
        self.assertIn("quantity", quantity_response.data["errors"])

        payload["quantity"] = "1.00"
        payload["consumption_date"] = "2027-06-03"
        date_response = self.client.post(
            "/api/site/material-consumption/",
            payload,
            format="json",
        )
        self.assertEqual(date_response.status_code, 400)
        self.assertIn("report", date_response.data["errors"])

    def make_material_allocation(self, code, unit, quantity):
        material = Material.objects.create(
            organization=self.organization, code=code, name=code,
            unit_of_measure=unit,
        )
        source = StockLocation.objects.create(
            organization=self.organization, code=f"{code}-source", name=f"{code} warehouse"
        )
        destination = StockLocation.objects.create(
            organization=self.organization, project=self.project, code=f"{code}-site", name=f"{code} site"
        )
        allocation = MaterialAllocation.objects.create(
            project=self.project, material=material, source_location=source,
            destination_location=destination, allocated_quantity=quantity,
            remaining_quantity=quantity, created_by=self.user,
        )
        StockBalance.objects.create(location=destination, material=material, quantity_on_hand=quantity)
        return allocation

    def test_material_consumption_linked_to_submitted_report_is_locked(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-06-03",
            status=SiteReport.Status.SUBMITTED,
            submitted_by=self.user,
        )
        consumption = MaterialConsumption.objects.create(
            project=self.project,
            report=report,
            material_name="Sand",
            consumption_date=report.report_date,
            quantity="3.000",
            unit="m3",
            recorded_by=self.user,
        )
        update_response = self.client.patch(
            f"/api/site/material-consumption/{consumption.pk}/",
            {"report": None, "notes": "Attempt to edit submitted consumption."},
            format="json",
        )
        delete_response = self.client.delete(
            f"/api/site/material-consumption/{consumption.pk}/",
        )

        self.assertEqual(update_response.status_code, 400)
        self.assertIn("report", update_response.data["errors"])
        self.assertEqual(delete_response.status_code, 400)

    def test_material_consumption_is_hidden_without_project_permission(self):
        consumption = MaterialConsumption.objects.create(
            project=self.project,
            material_name="Rebar",
            consumption_date="2027-06-04",
            quantity="0.250",
            unit="tonne",
            recorded_by=self.user,
        )
        viewer = get_user_model().objects.create_user(
            username="materials-unassigned",
            password="Strong-Password-2026!",
        )
        viewer_role = Role.objects.create(
            code="materials-unassigned-viewer",
            name="Materials Unassigned Viewer",
        )
        RoleAssignment.objects.create(
            user=viewer,
            role=viewer_role,
            organization=self.organization,
        )
        self.client.force_authenticate(viewer)

        detail_response = self.client.get(
            f"/api/site/material-consumption/{consumption.pk}/",
        )
        list_response = self.client.get(
            "/api/site/material-consumption/",
            {"project": str(self.project.pk)},
        )

        self.assertEqual(detail_response.status_code, 403)
        self.assertEqual(list_response.status_code, 403)

    @override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        }
    )
    def test_upload_and_download_site_report_photo(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-07-01",
            submitted_by=self.user,
        )
        response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.PHOTO,
                "file": SimpleUploadedFile(
                    r"..\private\site-photo.jpg",
                    b"\xff\xd8\xff\xe0sample-photo",
                    content_type="image/jpeg",
                ),
                "description": "Completed footing excavation.",
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        attachment = SiteReportAttachment.objects.get(report=report)
        self.assertEqual(attachment.uploaded_by, self.user)
        self.assertEqual(attachment.file_name, "site-photo.jpg")
        self.assertNotIn("storage_name", response.data["data"])
        self.assertNotIn("file", response.data["data"])
        self.assertTrue(default_storage.exists(attachment.storage_name))
        event = AuditLog.objects.get(
            entity_type="site_operations.sitereportattachment",
            entity_id=str(attachment.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)

        download_response = self.client.get(
            f"/api/site/attachments/{attachment.pk}/download/",
        )
        self.assertEqual(download_response.status_code, 200)
        self.assertEqual(
            b"".join(download_response.streaming_content),
            b"\xff\xd8\xff\xe0sample-photo",
        )
        self.assertEqual(
            download_response["Content-Disposition"],
            'attachment; filename="site-photo.jpg"',
        )
        self.assertEqual(download_response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(download_response["Cache-Control"], "private, no-store")
        default_storage.delete(attachment.storage_name)
        missing_file_response = self.client.get(
            f"/api/site/attachments/{attachment.pk}/download/",
        )
        self.assertEqual(missing_file_response.status_code, 404)

    @override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        }
    )
    def test_site_report_attachment_validates_file_kind_and_report_status(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-07-02",
            submitted_by=self.user,
        )
        upload_response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.PHOTO,
                "file": SimpleUploadedFile(
                    "site-photo.png",
                    b"\x89PNG\r\n\x1a\nsample-image",
                    content_type="image/png",
                ),
            },
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, 201)
        attachment = SiteReportAttachment.objects.get(report=report)
        pdf_photo_response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.PHOTO,
                "file": SimpleUploadedFile(
                    "site-photo.pdf",
                    b"%PDF-1.7\nsample",
                    content_type="application/pdf",
                ),
            },
            format="multipart",
        )
        invalid_signature_response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.DOCUMENT,
                "file": SimpleUploadedFile(
                    "report.pdf",
                    b"\x89PNG\r\n\x1a\nnot-a-pdf",
                    content_type="application/pdf",
                ),
            },
            format="multipart",
        )
        self.assertEqual(pdf_photo_response.status_code, 400)
        self.assertIn("file", pdf_photo_response.data["errors"])
        self.assertEqual(invalid_signature_response.status_code, 400)
        self.assertIn("file", invalid_signature_response.data["errors"])

        report.status = SiteReport.Status.SUBMITTED
        report.save(update_fields=("status",))
        submitted_response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.PHOTO,
                "file": SimpleUploadedFile(
                    "site-photo.png",
                    b"\x89PNG\r\n\x1a\nsample-image",
                    content_type="image/png",
                ),
            },
            format="multipart",
        )
        self.assertEqual(submitted_response.status_code, 400)
        self.assertIn("report", submitted_response.data["errors"])
        delete_response = self.client.delete(
            f"/api/site/attachments/{attachment.pk}/",
        )
        self.assertEqual(delete_response.status_code, 400)

    @override_settings(
        MAX_UPLOAD_SIZE_BYTES=32,
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        },
    )
    def test_attachment_upload_enforces_size_and_protects_storage_access(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-07-04",
            submitted_by=self.user,
        )
        pdf_at_size = lambda size: b"%PDF-1.7\n" + b"x" * (size - 9)
        rejected = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.DOCUMENT,
                "file": SimpleUploadedFile("oversized.pdf", pdf_at_size(33)),
            },
            format="multipart",
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertIn("file", rejected.data["errors"])
        self.assertFalse(SiteReportAttachment.objects.exists())

        uploaded = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.DOCUMENT,
                "file": SimpleUploadedFile("limit.pdf", pdf_at_size(32)),
            },
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.data)
        attachment = SiteReportAttachment.objects.get(pk=uploaded.data["data"]["id"])
        self.assertEqual(attachment.file_size, 32)
        self.assertTrue(default_storage.exists(attachment.storage_name))

        anonymous_client = APIClient()
        self.assertEqual(
            anonymous_client.get(
                f"/api/site/attachments/{attachment.pk}/download/",
            ).status_code,
            401,
        )
        self.assertEqual(
            anonymous_client.get(f"/media/{attachment.storage_name}").status_code,
            404,
        )
        download = self.client.get(
            f"/api/site/attachments/{attachment.pk}/download/",
        )
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download["X-Content-Type-Options"], "nosniff")
        self.assertEqual(download["Cache-Control"], "private, no-store")
        self.assertEqual(b"".join(download.streaming_content), pdf_at_size(32))

        with self.captureOnCommitCallbacks(execute=True):
            deleted = self.client.delete(f"/api/site/attachments/{attachment.pk}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(default_storage.exists(attachment.storage_name))

    @override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        }
    )
    def test_site_attachment_upload_rolls_back_storage_when_audit_fails(self):
        from unittest.mock import patch

        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-07-05",
            submitted_by=self.user,
        )
        self.client.raise_request_exception = False
        with patch(
            "apps.site_operations.views.record_model_change",
            side_effect=RuntimeError("synthetic audit failure"),
        ):
            response = self.client.post(
                "/api/site/attachments/",
                {
                    "report": str(report.pk),
                    "kind": SiteReportAttachment.Kind.DOCUMENT,
                    "file": SimpleUploadedFile(
                        "rollback.pdf",
                        b"%PDF-1.7\nrollback test",
                    ),
                },
                format="multipart",
            )

        self.assertEqual(response.status_code, 500)
        self.assertFalse(SiteReportAttachment.objects.exists())
        self.assertEqual(default_storage.listdir("uploads")[1], [])

    @override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        }
    )
    def test_site_report_attachment_permissions_and_draft_deletion(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-07-03",
            submitted_by=self.user,
        )
        upload_response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.DOCUMENT,
                "file": SimpleUploadedFile(
                    "daily-note.pdf",
                    b"%PDF-1.7\nsite-note",
                    content_type="application/pdf",
                ),
            },
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, 201)
        attachment = SiteReportAttachment.objects.get(report=report)
        storage_name = attachment.storage_name
        self.assertTrue(default_storage.exists(storage_name))

        reviewer = get_user_model().objects.create_user(
            username="attachments-reviewer",
            password="Strong-Password-2026!",
        )
        reviewer_role = Role.objects.create(
            code="attachments-reviewer",
            name="Attachments Reviewer",
        )
        reviewer_role.permissions.add(
            AccessPermission.objects.get(code="site-reports-review"),
        )
        RoleAssignment.objects.create(
            user=reviewer,
            role=reviewer_role,
            organization=self.organization,
        )
        self.client.force_authenticate(reviewer)
        reviewer_list_response = self.client.get(
            "/api/site/attachments/",
            {"project": str(self.project.pk)},
        )
        reviewer_detail_response = self.client.get(
            f"/api/site/attachments/{attachment.pk}/",
        )
        reviewer_download_response = self.client.get(
            f"/api/site/attachments/{attachment.pk}/download/",
        )
        reviewer_upload_response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.DOCUMENT,
                "file": SimpleUploadedFile(
                    "reviewer-note.pdf",
                    b"%PDF-1.7\nreviewer-note",
                    content_type="application/pdf",
                ),
            },
            format="multipart",
        )
        reviewer_delete_response = self.client.delete(
            f"/api/site/attachments/{attachment.pk}/",
        )
        self.assertEqual(reviewer_list_response.status_code, 200)
        self.assertEqual(reviewer_detail_response.status_code, 200)
        self.assertEqual(reviewer_download_response.status_code, 200)
        self.assertEqual(reviewer_upload_response.status_code, 403)
        self.assertEqual(reviewer_delete_response.status_code, 403)

        viewer = get_user_model().objects.create_user(
            username="attachments-unassigned",
            password="Strong-Password-2026!",
        )
        viewer_role = Role.objects.create(
            code="attachments-unassigned-viewer",
            name="Attachments Unassigned Viewer",
        )
        RoleAssignment.objects.create(
            user=viewer,
            role=viewer_role,
            organization=self.organization,
        )
        self.client.force_authenticate(viewer)
        denied_report_list_response = self.client.get(
            "/api/site/reports/",
            {"project": str(self.project.pk)},
        )
        denied_report_detail_response = self.client.get(
            f"/api/site/reports/{report.pk}/",
        )
        denied_list_response = self.client.get(
            "/api/site/attachments/",
            {"project": str(self.project.pk)},
        )
        denied_detail_response = self.client.get(
            f"/api/site/attachments/{attachment.pk}/",
        )
        denied_response = self.client.get(
            f"/api/site/attachments/{attachment.pk}/download/",
        )
        denied_upload_response = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(report.pk),
                "kind": SiteReportAttachment.Kind.DOCUMENT,
                "file": SimpleUploadedFile(
                    "unauthorized-note.pdf",
                    b"%PDF-1.7\nunauthorized-note",
                    content_type="application/pdf",
                ),
            },
            format="multipart",
        )
        denied_delete_response = self.client.delete(
            f"/api/site/attachments/{attachment.pk}/",
        )
        self.assertEqual(denied_report_list_response.status_code, 403)
        self.assertEqual(denied_report_detail_response.status_code, 403)
        self.assertEqual(denied_list_response.status_code, 403)
        self.assertEqual(denied_detail_response.status_code, 403)
        self.assertEqual(denied_response.status_code, 403)
        self.assertEqual(denied_upload_response.status_code, 403)
        self.assertEqual(denied_delete_response.status_code, 403)
        self.assertEqual(SiteReportAttachment.objects.count(), 1)

        self.client.force_authenticate(self.user)
        with self.captureOnCommitCallbacks(execute=True):
            delete_response = self.client.delete(
                f"/api/site/attachments/{attachment.pk}/",
            )
        self.assertEqual(delete_response.status_code, 204)
        self.assertFalse(default_storage.exists(storage_name))

    @override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        }
    )
    def test_site_report_and_attachment_permissions_are_project_scoped(self):
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Other Site Report Project",
            code="other-site-report-project",
        )
        visible_report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-07-04",
            submitted_by=self.user,
        )
        hidden_report = SiteReport.objects.create(
            project=other_project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-07-04",
            submitted_by=self.user,
        )

        def upload_attachment(report, file_name):
            response = self.client.post(
                "/api/site/attachments/",
                {
                    "report": str(report.pk),
                    "kind": SiteReportAttachment.Kind.DOCUMENT,
                    "file": SimpleUploadedFile(
                        file_name,
                        b"%PDF-1.7\nsite-note",
                        content_type="application/pdf",
                    ),
                },
                format="multipart",
            )
            self.assertEqual(response.status_code, 201)
            return SiteReportAttachment.objects.get(report=report)

        visible_attachment = upload_attachment(visible_report, "visible-note.pdf")
        hidden_attachment = upload_attachment(hidden_report, "hidden-note.pdf")

        scoped_user = get_user_model().objects.create_user(
            username="site-report-project-scoped",
            password="Strong-Password-2026!",
        )
        scoped_role = Role.objects.create(
            code="site-report-project-scoped",
            name="Site Report Project Scoped",
        )
        scoped_role.permissions.add(
            AccessPermission.objects.get(code="site-reports-submit"),
        )
        RoleAssignment.objects.create(
            user=scoped_user,
            role=scoped_role,
            organization=self.organization,
            project_id=self.project.pk,
        )
        self.client.force_authenticate(scoped_user)

        visible_report_list = self.client.get(
            "/api/site/reports/",
            {"project": str(self.project.pk)},
        )
        hidden_report_list = self.client.get(
            "/api/site/reports/",
            {"project": str(other_project.pk)},
        )
        hidden_report_detail = self.client.get(
            f"/api/site/reports/{hidden_report.pk}/",
        )
        visible_attachment_list = self.client.get(
            "/api/site/attachments/",
            {"project": str(self.project.pk)},
        )
        hidden_attachment_list = self.client.get(
            "/api/site/attachments/",
            {"project": str(other_project.pk)},
        )
        hidden_attachment_detail = self.client.get(
            f"/api/site/attachments/{hidden_attachment.pk}/",
        )
        hidden_attachment_download = self.client.get(
            f"/api/site/attachments/{hidden_attachment.pk}/download/",
        )
        hidden_attachment_upload = self.client.post(
            "/api/site/attachments/",
            {
                "report": str(hidden_report.pk),
                "kind": SiteReportAttachment.Kind.DOCUMENT,
                "file": SimpleUploadedFile(
                    "unauthorized-project-note.pdf",
                    b"%PDF-1.7\nunauthorized",
                    content_type="application/pdf",
                ),
            },
            format="multipart",
        )
        hidden_attachment_delete = self.client.delete(
            f"/api/site/attachments/{hidden_attachment.pk}/",
        )

        self.assertEqual(visible_report_list.status_code, 200)
        self.assertEqual(
            {
                item["id"]
                for item in visible_report_list.data["data"]["results"]
            },
            {str(visible_report.pk)},
        )
        self.assertEqual(hidden_report_list.status_code, 403)
        self.assertEqual(hidden_report_detail.status_code, 403)
        self.assertEqual(visible_attachment_list.status_code, 200)
        self.assertEqual(
            {
                item["id"]
                for item in visible_attachment_list.data["data"]["results"]
            },
            {str(visible_attachment.pk)},
        )
        self.assertEqual(hidden_attachment_list.status_code, 403)
        self.assertEqual(hidden_attachment_detail.status_code, 403)
        self.assertEqual(hidden_attachment_download.status_code, 403)
        self.assertEqual(hidden_attachment_upload.status_code, 403)
        self.assertEqual(hidden_attachment_delete.status_code, 403)

    def test_create_site_issue_observation_and_audit(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-08-01",
            submitted_by=self.user,
        )
        response = self.client.post(
            "/api/site/observations/",
            {
                "report": str(report.pk),
                "category": SiteObservation.Category.ISSUE,
                "severity": SiteObservation.Severity.HIGH,
                "title": "Unprotected excavation edge",
                "description": "Open trench lacks barriers at the east access.",
                "location": "East access road",
                "due_date": "2027-08-02",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        observation = SiteObservation.objects.get(report=report)
        self.assertEqual(observation.reported_by, self.user)
        self.assertEqual(observation.status, SiteObservation.Status.OPEN)
        event = AuditLog.objects.get(
            entity_type="site_operations.siteobservation",
            entity_id=str(observation.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.project_id, self.project.pk)

    def test_site_observation_category_permissions_and_project_links(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-08-02",
            submitted_by=self.user,
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Other Observation Project",
            code="other-observation-project",
        )
        other_work_package = WorkPackage.objects.create(
            project=other_project,
            name="Other Project Package",
            code="other-project-package",
            sequence=1,
        )
        invalid_link_response = self.client.post(
            "/api/site/observations/",
            {
                "report": str(report.pk),
                "work_package": str(other_work_package.pk),
                "category": SiteObservation.Category.QUALITY,
                "title": "Cross-project observation",
                "description": "Invalid work package reference.",
            },
            format="json",
        )
        self.assertEqual(invalid_link_response.status_code, 400)
        self.assertIn("work_package", invalid_link_response.data["errors"])

        quality_viewer = get_user_model().objects.create_user(
            username="quality-only-viewer",
            password="Strong-Password-2026!",
        )
        quality_role = Role.objects.create(
            code="quality-only-viewer",
            name="Quality Only Viewer",
        )
        quality_role.permissions.add(
            AccessPermission.objects.get(code="quality-view"),
            AccessPermission.objects.get(code="quality-manage"),
        )
        RoleAssignment.objects.create(
            user=quality_viewer,
            role=quality_role,
            organization=self.organization,
        )
        self.client.force_authenticate(quality_viewer)
        issue_response = self.client.post(
            "/api/site/observations/",
            {
                "report": str(report.pk),
                "category": SiteObservation.Category.ISSUE,
                "title": "Unauthorized issue",
                "description": "Quality access should not grant issue creation.",
            },
            format="json",
        )
        quality_response = self.client.post(
            "/api/site/observations/",
            {
                "report": str(report.pk),
                "category": SiteObservation.Category.QUALITY,
                "title": "Concrete finish defect",
                "description": "Surface has visible voids.",
            },
            format="json",
        )
        self.assertEqual(issue_response.status_code, 403)
        self.assertEqual(quality_response.status_code, 201)
        list_response = self.client.get(
            "/api/site/observations/",
            {"report": str(report.pk)},
        )
        self.assertEqual(list_response.status_code, 200)
        result_ids = {
            item["id"]
            for item in list_response.data["data"]["results"]
        }
        self.assertEqual(
            result_ids,
            {quality_response.data["data"]["id"]},
        )

    def test_site_observation_follow_up_after_report_submission(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-08-03",
            submitted_by=self.user,
        )
        create_response = self.client.post(
            "/api/site/observations/",
            {
                "report": str(report.pk),
                "category": SiteObservation.Category.SAFETY,
                "severity": SiteObservation.Severity.CRITICAL,
                "title": "Missing edge protection",
                "description": "Guardrail is missing from the upper platform.",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, 201)
        observation = SiteObservation.objects.get(report=report)

        report.status = SiteReport.Status.SUBMITTED
        report.save(update_fields=("status",))
        missing_resolution_response = self.client.patch(
            f"/api/site/observations/{observation.pk}/",
            {"status": SiteObservation.Status.RESOLVED},
            format="json",
        )
        self.assertEqual(missing_resolution_response.status_code, 400)
        self.assertIn("resolution", missing_resolution_response.data["errors"])

        resolve_response = self.client.patch(
            f"/api/site/observations/{observation.pk}/",
            {
                "status": SiteObservation.Status.RESOLVED,
                "resolution": "Guardrail installed and inspected.",
            },
            format="json",
        )
        self.assertEqual(resolve_response.status_code, 200)
        observation.refresh_from_db()
        self.assertEqual(observation.status, SiteObservation.Status.RESOLVED)
        self.assertIsNotNone(observation.resolved_at)
        status_event = AuditLog.objects.filter(
            entity_type="site_operations.siteobservation",
            entity_id=str(observation.pk),
            action=AuditAction.STATUS_CHANGE,
        ).latest("created_at")
        self.assertEqual(status_event.project_id, self.project.pk)

        edit_response = self.client.patch(
            f"/api/site/observations/{observation.pk}/",
            {"title": "Changing submitted evidence"},
            format="json",
        )
        delete_response = self.client.delete(
            f"/api/site/observations/{observation.pk}/",
        )
        self.assertEqual(edit_response.status_code, 400)
        self.assertEqual(delete_response.status_code, 400)
