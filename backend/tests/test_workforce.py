from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.organizations.models import Department, Organization
from apps.projects.models import (
    Contractor,
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
    ProjectContractor,
    Task,
    WorkPackage,
)
from apps.site_operations.models import (
    AttendanceRecord,
    SiteReport,
    WorkforceDeployment,
)
from apps.workforce.models import Worker


class WorkerAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User = get_user_model()

        # Manager user: workforce-view + workforce-manage
        self.manager = User.objects.create_user(
            username="workforce-manager",
            password="Strong-Password-2026!",
        )
        # Read-only user: workforce-view only
        self.viewer = User.objects.create_user(
            username="workforce-viewer",
            password="Strong-Password-2026!",
        )
        # User with no workforce permissions
        self.unauthorized = User.objects.create_user(
            username="no-access-user",
            password="Strong-Password-2026!",
        )

        self.organization = Organization.objects.create(
            name="BSK Construction Ltd",
            code="bsk-construction",
        )
        self.other_org = Organization.objects.create(
            name="Other Corp",
            code="other-corp",
        )
        self.department = Department.objects.create(
            organization=self.organization,
            name="Civil Works",
            code="civil-works",
        )

        manage_role = Role.objects.create(
            code="workforce-manage-role",
            name="Workforce Manage Role",
        )
        manage_role.permissions.add(
            AccessPermission.objects.get(code="workforce-view"),
            AccessPermission.objects.get(code="workforce-manage"),
        )
        RoleAssignment.objects.create(
            user=self.manager,
            role=manage_role,
            organization=self.organization,
        )

        view_role = Role.objects.create(
            code="workforce-view-role",
            name="Workforce View Role",
        )
        view_role.permissions.add(
            AccessPermission.objects.get(code="workforce-view"),
        )
        RoleAssignment.objects.create(
            user=self.viewer,
            role=view_role,
            organization=self.organization,
        )

        # A worker belonging to this organization
        self.worker = Worker.objects.create(
            organization=self.organization,
            department=self.department,
            employee_id="W001",
            first_name="Kwame",
            last_name="Mensah",
            job_title="Mason",
            employment_type=Worker.EmploymentType.PERMANENT,
            status=Worker.Status.ACTIVE,
            phone="0244000001",
        )

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    # ------------------------------------------------------------------ #
    # List
    # ------------------------------------------------------------------ #

    def test_manager_can_list_workers(self):
        self._auth(self.manager)
        response = self.client.get(
            "/api/workforce/workers/",
            {"organization": str(self.organization.pk)},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [w["id"] for w in response.data["data"]["results"]]
        self.assertIn(str(self.worker.pk), ids)

    def test_viewer_can_list_workers(self):
        self._auth(self.viewer)
        response = self.client.get(
            "/api/workforce/workers/",
            {"organization": str(self.organization.pk)},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unauthorized_cannot_list_workers(self):
        self._auth(self.unauthorized)
        # With organization param — no workforce permission, should 403
        response = self.client.get(
            "/api/workforce/workers/",
            {"organization": str(self.organization.pk)},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_cannot_list_workers(self):
        response = self.client.get("/api/workforce/workers/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # ------------------------------------------------------------------ #
    # Queryset scoping: manager sees only their organization's workers
    # ------------------------------------------------------------------ #

    def test_list_scoped_to_manager_organization(self):
        # Worker in the other org should not appear in manager's list
        Worker.objects.create(
            organization=self.other_org,
            first_name="Ama",
            last_name="Boateng",
        )
        self._auth(self.manager)
        response = self.client.get("/api/workforce/workers/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [w["id"] for w in response.data["data"]["results"]]
        self.assertEqual(len(ids), 1)
        self.assertEqual(ids[0], str(self.worker.pk))

    # ------------------------------------------------------------------ #
    # Retrieve
    # ------------------------------------------------------------------ #

    def test_manager_can_retrieve_worker(self):
        self._auth(self.manager)
        response = self.client.get(f"/api/workforce/workers/{self.worker.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["employee_id"], "W001")
        self.assertEqual(response.data["data"]["full_name"], "Kwame Mensah")

    def test_viewer_can_retrieve_worker(self):
        self._auth(self.viewer)
        response = self.client.get(f"/api/workforce/workers/{self.worker.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unauthorized_cannot_retrieve_worker(self):
        self._auth(self.unauthorized)
        response = self.client.get(f"/api/workforce/workers/{self.worker.pk}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------ #
    # Create
    # ------------------------------------------------------------------ #

    def test_manager_can_create_worker(self):
        self._auth(self.manager)
        payload = {
            "organization": str(self.organization.pk),
            "department": str(self.department.pk),
            "employee_id": "W002",
            "first_name": "Efua",
            "last_name": "Asante",
            "job_title": "Carpenter",
            "employment_type": "contract",
            "status": "active",
            "phone": "0244000002",
        }
        response = self.client.post("/api/workforce/workers/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["employee_id"], "W002")
        self.assertEqual(response.data["data"]["full_name"], "Efua Asante")

    def test_create_audits_the_event(self):
        self._auth(self.manager)
        payload = {
            "organization": str(self.organization.pk),
            "first_name": "Kofi",
            "last_name": "Boateng",
        }
        response = self.client.post("/api/workforce/workers/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        worker_id = response.data["data"]["id"]
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="workforce.worker",
                entity_id=worker_id,
                action=AuditAction.CREATE,
                organization_id=self.organization.pk,
            ).exists()
        )

    def test_viewer_cannot_create_worker(self):
        self._auth(self.viewer)
        payload = {
            "organization": str(self.organization.pk),
            "first_name": "Test",
            "last_name": "User",
        }
        response = self.client.post("/api/workforce/workers/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_duplicate_employee_id_rejected(self):
        self._auth(self.manager)
        payload = {
            "organization": str(self.organization.pk),
            "employee_id": "W001",  # already exists
            "first_name": "Duplicate",
            "last_name": "Worker",
        }
        response = self.client.post("/api/workforce/workers/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_department_from_wrong_org_rejected(self):
        other_dept = Department.objects.create(
            organization=self.other_org,
            name="Other Dept",
            code="other-dept",
        )
        self._auth(self.manager)
        payload = {
            "organization": str(self.organization.pk),
            "department": str(other_dept.pk),
            "first_name": "Bad",
            "last_name": "Dept",
        }
        response = self.client.post("/api/workforce/workers/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # ------------------------------------------------------------------ #
    # Update
    # ------------------------------------------------------------------ #

    def test_manager_can_update_worker(self):
        self._auth(self.manager)
        response = self.client.patch(
            f"/api/workforce/workers/{self.worker.pk}/",
            {"job_title": "Senior Mason"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.worker.refresh_from_db()
        self.assertEqual(self.worker.job_title, "Senior Mason")

    def test_update_audits_the_event(self):
        self._auth(self.manager)
        self.client.patch(
            f"/api/workforce/workers/{self.worker.pk}/",
            {"status": "inactive"},
            format="json",
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="workforce.worker",
                entity_id=str(self.worker.pk),
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_viewer_cannot_update_worker(self):
        self._auth(self.viewer)
        response = self.client.patch(
            f"/api/workforce/workers/{self.worker.pk}/",
            {"job_title": "Should Fail"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------ #
    # Delete
    # ------------------------------------------------------------------ #

    def test_manager_can_delete_worker(self):
        self._auth(self.manager)
        response = self.client.delete(f"/api/workforce/workers/{self.worker.pk}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Worker.objects.filter(pk=self.worker.pk).exists())

    def test_delete_audits_the_event(self):
        worker_id = str(self.worker.pk)
        self._auth(self.manager)
        self.client.delete(f"/api/workforce/workers/{self.worker.pk}/")
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="workforce.worker",
                entity_id=worker_id,
                action=AuditAction.DELETE,
            ).exists()
        )

    def test_viewer_cannot_delete_worker(self):
        self._auth(self.viewer)
        response = self.client.delete(f"/api/workforce/workers/{self.worker.pk}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------ #
    # Cross-organization isolation
    # ------------------------------------------------------------------ #

    def test_manager_cannot_access_other_org_worker(self):
        other_worker = Worker.objects.create(
            organization=self.other_org,
            first_name="Ama",
            last_name="Cross",
        )
        self._auth(self.manager)
        response = self.client.get(f"/api/workforce/workers/{other_worker.pk}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_manager_cannot_delete_other_org_worker(self):
        other_worker = Worker.objects.create(
            organization=self.other_org,
            first_name="Kojo",
            last_name="Cross",
        )
        self._auth(self.manager)
        response = self.client.delete(f"/api/workforce/workers/{other_worker.pk}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------ #
    # Filtering and search
    # ------------------------------------------------------------------ #

    def test_search_by_name(self):
        Worker.objects.create(
            organization=self.organization,
            first_name="Abena",
            last_name="Amoah",
            employee_id="W003",
        )
        self._auth(self.manager)
        response = self.client.get("/api/workforce/workers/", {"search": "Abena"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [w["first_name"] for w in response.data["data"]["results"]]
        self.assertIn("Abena", names)
        self.assertNotIn("Kwame", names)

    def test_filter_by_status(self):
        Worker.objects.create(
            organization=self.organization,
            first_name="Inactive",
            last_name="Worker",
            employee_id="W004",
            status=Worker.Status.INACTIVE,
        )
        self._auth(self.manager)
        response = self.client.get(
            "/api/workforce/workers/",
            {"status": "inactive"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        statuses = [w["status"] for w in response.data["data"]["results"]]
        self.assertTrue(all(s == "inactive" for s in statuses))

    def test_filter_by_employment_type(self):
        self._auth(self.manager)
        response = self.client.get(
            "/api/workforce/workers/",
            {"employment_type": "permanent"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        types = [w["employment_type"] for w in response.data["data"]["results"]]
        self.assertTrue(all(t == "permanent" for t in types))


class LabourDeploymentAndAttendanceAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User = get_user_model()

        self.manager = User.objects.create_user(
            username="labour-manager",
            password="Strong-Password-2026!",
        )
        self.viewer = User.objects.create_user(
            username="labour-viewer",
            password="Strong-Password-2026!",
        )
        self.scoped_manager = User.objects.create_user(
            username="labour-scoped-manager",
            password="Strong-Password-2026!",
        )

        self.organization = Organization.objects.create(
            name="BSK Labour Org",
            code="bsk-labour-org",
        )
        self.other_org = Organization.objects.create(
            name="Other Labour Org",
            code="other-labour-org",
        )

        development = Development.objects.create(
            organization=self.organization,
            name="BSK Phase One",
            code="bsk-labour-dev",
        )
        phase = DevelopmentPhase.objects.create(
            development=development,
            name="Phase One",
            code="labour-phase-1",
            sequence=1,
        )
        category = ProjectCategory.objects.create(
            organization=self.organization,
            name="Civil Works",
            code="labour-civil",
        )
        self.project = Project.objects.create(
            organization=self.organization,
            development_phase=phase,
            category=category,
            name="Drainage Works",
            code="drainage-works",
        )
        self.second_project = Project.objects.create(
            organization=self.organization,
            development_phase=phase,
            category=category,
            name="Culvert Works",
            code="culvert-works",
        )
        self.work_package = WorkPackage.objects.create(
            project=self.project,
            name="Excavation",
            code="excavation",
            sequence=1,
        )
        self.task = Task.objects.create(
            project=self.project,
            work_package=self.work_package,
            name="Trenching",
            code="trenching",
            sequence=1,
        )
        self.other_work_package = WorkPackage.objects.create(
            project=self.second_project,
            name="Culvert Base",
            code="culvert-base",
            sequence=1,
        )
        self.contractor = Contractor.objects.create(
            organization=self.organization,
            name="Volta Civil Ltd",
            code="volta-civil",
        )
        self.contractor_assignment = ProjectContractor.objects.create(
            project=self.project,
            contractor=self.contractor,
            role_title="Drainage Subcontractor",
        )
        self.second_contractor_assignment = ProjectContractor.objects.create(
            project=self.second_project,
            contractor=self.contractor,
            role_title="Culvert Subcontractor",
        )

        manage_role = Role.objects.create(
            code="labour-manage-role",
            name="Labour Manage Role",
        )
        manage_role.permissions.add(
            AccessPermission.objects.get(code="workforce-view"),
            AccessPermission.objects.get(code="workforce-manage"),
        )
        view_role = Role.objects.create(
            code="labour-view-role",
            name="Labour View Role",
        )
        view_role.permissions.add(
            AccessPermission.objects.get(code="workforce-view"),
        )

        RoleAssignment.objects.create(
            user=self.manager,
            role=manage_role,
            organization=self.organization,
        )
        RoleAssignment.objects.create(
            user=self.viewer,
            role=view_role,
            organization=self.organization,
        )
        RoleAssignment.objects.create(
            user=self.scoped_manager,
            role=manage_role,
            organization=self.organization,
            project_id=self.project.pk,
        )

        self.worker = Worker.objects.create(
            organization=self.organization,
            employee_id="W-101",
            first_name="Kofi",
            last_name="Adjei",
            job_title="Steel Bender",
            employment_type=Worker.EmploymentType.CONTRACT,
            status=Worker.Status.ACTIVE,
        )
        self.inactive_worker = Worker.objects.create(
            organization=self.organization,
            employee_id="W-102",
            first_name="Yaw",
            last_name="Osei",
            status=Worker.Status.INACTIVE,
        )
        self.other_org_worker = Worker.objects.create(
            organization=self.other_org,
            employee_id="EXT-1",
            first_name="External",
            last_name="Worker",
        )

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    def test_deploy_worker_without_user_and_record_standalone_attendance(self):
        self._auth(self.manager)
        deploy_res = self.client.post(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "worker": str(self.worker.pk),
                "work_package": str(self.work_package.pk),
                "task": str(self.task.pk),
                "contractor_assignment": str(self.contractor_assignment.pk),
                "role_title": "Lead Steel Bender",
                "shift": "Day",
                "deployment_date": "2027-06-01",
            },
            format="json",
        )
        self.assertEqual(deploy_res.status_code, status.HTTP_201_CREATED)
        deployment_data = deploy_res.data["data"]
        self.assertIsNone(deployment_data["user"])
        self.assertEqual(deployment_data["worker"], self.worker.pk)
        self.assertEqual(deployment_data["work_package"], self.work_package.pk)
        self.assertEqual(deployment_data["task"], self.task.pk)
        self.assertEqual(
            deployment_data["contractor_assignment"],
            self.contractor_assignment.pk,
        )
        self.assertIn("Kofi Adjei", deployment_data["assignee_display"])

        # Standalone attendance (no report), date defaulted from deployment, hours auto-calculated
        att_res = self.client.post(
            "/api/workforce/attendance/",
            {
                "deployment": deployment_data["id"],
                "status": AttendanceRecord.Status.PRESENT,
                "check_in": "07:30:00",
                "check_out": "16:00:00",
            },
            format="json",
        )
        self.assertEqual(att_res.status_code, status.HTTP_201_CREATED)
        att_data = att_res.data["data"]
        self.assertIsNone(att_data["report"])
        self.assertEqual(att_data["attendance_date"], "2027-06-01")
        self.assertEqual(att_data["hours_worked"], "8.50")
        self.assertIn("Kofi Adjei", att_data["assignee_display"])

        # Duplicate standalone attendance for the same deployment & date is rejected
        dup_res = self.client.post(
            "/api/workforce/attendance/",
            {
                "deployment": deployment_data["id"],
                "status": AttendanceRecord.Status.LATE,
            },
            format="json",
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_deployment_rejects_missing_or_both_assignees(self):
        self._auth(self.manager)
        neither_res = self.client.post(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "deployment_date": "2027-06-02",
            },
            format="json",
        )
        self.assertEqual(neither_res.status_code, status.HTTP_400_BAD_REQUEST)

        both_res = self.client.post(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "user": str(self.manager.pk),
                "worker": str(self.worker.pk),
                "deployment_date": "2027-06-02",
            },
            format="json",
        )
        self.assertEqual(both_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("worker", both_res.data["errors"])

    def test_deployment_validates_worker_org_status_and_project_links(self):
        self._auth(self.manager)
        wrong_org_res = self.client.post(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "worker": str(self.other_org_worker.pk),
                "deployment_date": "2027-06-03",
            },
            format="json",
        )
        self.assertEqual(wrong_org_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("worker", wrong_org_res.data["errors"])

        inactive_res = self.client.post(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "worker": str(self.inactive_worker.pk),
                "deployment_date": "2027-06-03",
            },
            format="json",
        )
        self.assertEqual(inactive_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("worker", inactive_res.data["errors"])

        wrong_wp_res = self.client.post(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "worker": str(self.worker.pk),
                "work_package": str(self.other_work_package.pk),
                "deployment_date": "2027-06-03",
            },
            format="json",
        )
        self.assertEqual(wrong_wp_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("work_package", wrong_wp_res.data["errors"])

        wrong_contractor_res = self.client.post(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "worker": str(self.worker.pk),
                "contractor_assignment": str(self.second_contractor_assignment.pk),
                "deployment_date": "2027-06-03",
            },
            format="json",
        )
        self.assertEqual(wrong_contractor_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("contractor_assignment", wrong_contractor_res.data["errors"])

    def test_duplicate_worker_deployment_same_project_and_date_rejected(self):
        self._auth(self.manager)
        payload = {
            "project": str(self.project.pk),
            "worker": str(self.worker.pk),
            "deployment_date": "2027-06-04",
        }
        first = self.client.post("/api/workforce/deployments/", payload, format="json")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self.client.post("/api/workforce/deployments/", payload, format="json")
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)

    def test_submitted_report_locks_linked_deployment_and_attendance(self):
        report = SiteReport.objects.create(
            project=self.project,
            report_type=SiteReport.ReportType.DAILY,
            report_date="2027-06-05",
            submitted_by=self.manager,
            status=SiteReport.Status.DRAFT,
        )
        deployment = WorkforceDeployment.objects.create(
            project=self.project,
            report=report,
            worker=self.worker,
            deployment_date="2027-06-05",
        )
        attendance = AttendanceRecord.objects.create(
            deployment=deployment,
            report=report,
            attendance_date="2027-06-05",
            status=AttendanceRecord.Status.PRESENT,
            hours_worked="8.00",
            recorded_by=self.manager,
        )
        report.status = SiteReport.Status.SUBMITTED
        report.save(update_fields=("status",))

        self._auth(self.manager)
        dep_patch = self.client.patch(
            f"/api/workforce/deployments/{deployment.pk}/",
            {"role_title": "Changed"},
            format="json",
        )
        dep_delete = self.client.delete(
            f"/api/workforce/deployments/{deployment.pk}/",
        )
        att_patch = self.client.patch(
            f"/api/workforce/attendance/{attendance.pk}/",
            {"hours_worked": "4.00"},
            format="json",
        )
        att_delete = self.client.delete(
            f"/api/workforce/attendance/{attendance.pk}/",
        )

        self.assertEqual(dep_patch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(dep_delete.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(att_patch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(att_delete.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_filtering_and_summary_endpoints(self):
        d1 = WorkforceDeployment.objects.create(
            project=self.project,
            worker=self.worker,
            work_package=self.work_package,
            contractor_assignment=self.contractor_assignment,
            deployment_date="2027-06-06",
        )
        d2 = WorkforceDeployment.objects.create(
            project=self.project,
            user=self.manager,
            deployment_date="2027-06-07",
        )
        d_other = WorkforceDeployment.objects.create(
            project=self.second_project,
            worker=self.worker,
            deployment_date="2027-06-06",
        )
        AttendanceRecord.objects.create(
            deployment=d1,
            attendance_date="2027-06-06",
            status=AttendanceRecord.Status.PRESENT,
            hours_worked="8.00",
            recorded_by=self.manager,
        )
        AttendanceRecord.objects.create(
            deployment=d2,
            attendance_date="2027-06-07",
            status=AttendanceRecord.Status.LATE,
            hours_worked="6.50",
            recorded_by=self.manager,
        )
        AttendanceRecord.objects.create(
            deployment=d_other,
            attendance_date="2027-06-06",
            status=AttendanceRecord.Status.ABSENT,
            hours_worked="0.00",
            recorded_by=self.manager,
        )

        self._auth(self.viewer)
        dep_list = self.client.get(
            "/api/workforce/deployments/",
            {
                "project": str(self.project.pk),
                "worker": str(self.worker.pk),
                "work_package": str(self.work_package.pk),
            },
        )
        self.assertEqual(dep_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in dep_list.data["data"]["results"]],
            [str(d1.pk)],
        )

        dep_summary = self.client.get(
            "/api/workforce/deployments/summary/",
            {"project": str(self.project.pk)},
        )
        self.assertEqual(dep_summary.status_code, status.HTTP_200_OK)
        summary_data = dep_summary.data["data"]
        self.assertEqual(summary_data["total_deployments"], 2)
        self.assertEqual(summary_data["worker_deployments"], 1)
        self.assertEqual(summary_data["user_deployments"], 1)
        self.assertEqual(summary_data["contractor_linked_deployments"], 1)
        self.assertEqual(summary_data["attendance"]["total_records"], 2)
        self.assertEqual(summary_data["attendance"]["total_hours_worked"], "14.50")
        self.assertEqual(summary_data["attendance"]["status_counts"]["present"], 1)
        self.assertEqual(summary_data["attendance"]["status_counts"]["late"], 1)

        att_summary = self.client.get(
            "/api/workforce/attendance/summary/",
            {"project": str(self.project.pk), "date_from": "2027-06-07"},
        )
        self.assertEqual(att_summary.status_code, status.HTTP_200_OK)
        self.assertEqual(att_summary.data["data"]["total_records"], 1)
        self.assertEqual(att_summary.data["data"]["total_hours_worked"], "6.50")

    def test_project_scoped_user_only_sees_assigned_project_deployments_and_attendance(self):
        visible_dep = WorkforceDeployment.objects.create(
            project=self.project,
            worker=self.worker,
            deployment_date="2027-06-08",
        )
        hidden_dep = WorkforceDeployment.objects.create(
            project=self.second_project,
            worker=self.worker,
            deployment_date="2027-06-08",
        )
        visible_att = AttendanceRecord.objects.create(
            deployment=visible_dep,
            attendance_date="2027-06-08",
            status=AttendanceRecord.Status.PRESENT,
            hours_worked="8.00",
            recorded_by=self.manager,
        )
        hidden_att = AttendanceRecord.objects.create(
            deployment=hidden_dep,
            attendance_date="2027-06-08",
            status=AttendanceRecord.Status.PRESENT,
            hours_worked="8.00",
            recorded_by=self.manager,
        )

        self._auth(self.scoped_manager)
        # Unscoped list returns only self.project records
        dep_list = self.client.get("/api/workforce/deployments/")
        self.assertEqual(dep_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in dep_list.data["data"]["results"]],
            [str(visible_dep.pk)],
        )

        att_list = self.client.get("/api/workforce/attendance/")
        self.assertEqual(att_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in att_list.data["data"]["results"]],
            [str(visible_att.pk)],
        )

        # Explicit access to second_project is denied
        self.assertEqual(
            self.client.get(
                "/api/workforce/deployments/",
                {"project": str(self.second_project.pk)},
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(f"/api/workforce/deployments/{hidden_dep.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(f"/api/workforce/attendance/{hidden_att.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                "/api/workforce/deployments/",
                {
                    "project": str(self.second_project.pk),
                    "worker": str(self.worker.pk),
                    "deployment_date": "2027-06-09",
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
