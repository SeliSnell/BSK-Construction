import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.organizations.models import Organization
from apps.projects.models import (
    Contractor,
    Development,
    DevelopmentPhase,
    Milestone,
    ProjectContractor,
    ProjectTeamMember,
    Project,
    ProjectCategory,
    Site,
    Task,
    TaskDependency,
    WorkPackage,
)
from apps.site_operations.models import SiteReport


class ProjectManagementAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="project-admin",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Project Org",
            code="project-org",
        )
        self.other_organization = Organization.objects.create(
            name="Other Project Org",
            code="other-project-org",
        )
        self.role = Role.objects.create(
            code="project-admin",
            name="Project Admin",
        )
        self.role.permissions.add(
            AccessPermission.objects.get(code="projects-view"),
            AccessPermission.objects.get(code="projects-manage"),
            AccessPermission.objects.get(code="planning-view"),
            AccessPermission.objects.get(code="planning-manage"),
            AccessPermission.objects.get(code="workforce-view"),
            AccessPermission.objects.get(code="workforce-manage"),
            AccessPermission.objects.get(code="contractors-view"),
            AccessPermission.objects.get(code="contractors-manage"),
            AccessPermission.objects.get(code="audit-view"),
        )
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
        )
        self.development = Development.objects.create(
            organization=self.organization,
            name="City Development",
            code="city-development",
        )
        self.phase = DevelopmentPhase.objects.create(
            development=self.development,
            name="Phase One",
            code="phase-one",
            sequence=1,
        )
        self.category = ProjectCategory.objects.create(
            organization=self.organization,
            name="Infrastructure",
            code="infrastructure",
        )
        self.client.force_authenticate(self.user)

    def project_payload(self, **overrides):
        payload = {
            "organization": str(self.organization.pk),
            "development_phase": str(self.phase.pk),
            "category": str(self.category.pk),
            "name": "Road Expansion",
            "code": "road-expansion",
            "description": "Expand the main road.",
            "objectives": "Improve traffic flow.",
            "location": "North corridor",
            "start_date": "2027-01-01",
            "planned_completion_date": "2027-12-31",
            "status": Project.Status.PLANNING,
            "priority": Project.Priority.HIGH,
            "approved_budget": "125000.00",
        }
        payload.update(overrides)
        return payload

    def test_create_project_with_hierarchy_and_audit_event(self):
        response = self.client.post(
            "/api/projects/",
            self.project_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        project = Project.objects.get(code="road-expansion")
        self.assertEqual(project.organization, self.organization)
        self.assertEqual(project.development_phase, self.phase)
        self.assertEqual(project.category, self.category)
        event = AuditLog.objects.get(
            entity_type="projects.project",
            entity_id=str(project.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.organization_id, self.organization.pk)
        self.assertEqual(event.project_id, project.pk)

    def test_project_rejects_phase_and_category_from_other_organizations(self):
        other_development = Development.objects.create(
            organization=self.other_organization,
            name="Other Development",
            code="other-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Other Phase",
            code="other-phase",
            sequence=1,
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_organization,
            name="Utilities",
            code="utilities",
        )

        response = self.client.post(
            "/api/projects/",
            self.project_payload(
                development_phase=str(other_phase.pk),
                category=str(other_category.pk),
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("development_phase", response.data["errors"])
        self.assertIn("category", response.data["errors"])

    def test_project_rejects_completion_before_start(self):
        response = self.client.post(
            "/api/projects/",
            self.project_payload(
                start_date="2027-12-31",
                planned_completion_date="2027-01-01",
                actual_completion_date="2026-12-31",
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("planned_completion_date", response.data["errors"])

    def test_project_status_update_records_status_change_audit(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Status Project",
            code="status-project",
        )
        response = self.client.patch(
            f"/api/projects/{project.pk}/",
            {"status": Project.Status.AT_RISK},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        project.refresh_from_db()
        self.assertEqual(project.status, Project.Status.AT_RISK)
        event = AuditLog.objects.filter(
            entity_type="projects.project",
            entity_id=str(project.pk),
        ).latest("created_at")
        self.assertEqual(event.action, AuditAction.STATUS_CHANGE)

    def test_project_list_supports_search_and_filters(self):
        visible = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Filtered Road",
            code="filtered-road",
            status=Project.Status.IN_PROGRESS,
            priority=Project.Priority.CRITICAL,
        )
        Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Planning Bridge",
            code="planning-bridge",
            status=Project.Status.PLANNING,
        )

        response = self.client.get(
            "/api/projects/",
            {
                "organization": str(self.organization.pk),
                "search": "road",
                "status": Project.Status.IN_PROGRESS,
                "priority": Project.Priority.CRITICAL,
            },
        )

        self.assertEqual(response.status_code, 200)
        result_ids = {
            item["id"]
            for item in response.data["data"]["results"]
        }
        self.assertEqual(result_ids, {str(visible.pk)})

    def test_project_is_hidden_from_another_organization(self):
        other_development = Development.objects.create(
            organization=self.other_organization,
            name="Hidden Development",
            code="hidden-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Hidden Phase",
            code="hidden-phase",
            sequence=1,
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_organization,
            name="Hidden Category",
            code="hidden-category",
        )
        hidden = Project.objects.create(
            organization=self.other_organization,
            development_phase=other_phase,
            category=other_category,
            name="Hidden Project",
            code="hidden-project",
        )

        response = self.client.get(
            f"/api/projects/{hidden.pk}/",
            {"organization": str(self.organization.pk)},
        )

        self.assertEqual(response.status_code, 403)

    def _create_site_project(self, name, code):
        return Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name=name,
            code=code,
        )

    def test_site_create_list_and_audit_are_project_scoped(self):
        project = self._create_site_project("Site API Project", "site-api-project")
        response = self.client.post(
            "/api/projects/sites/",
            {
                "project": str(project.pk),
                "name": "North Work Area",
                "code": "north-work-area",
                "location": "North section",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        site = Site.objects.get(project=project, code="north-work-area")
        self.assertEqual(response.data["data"]["project"], project.pk)
        event = AuditLog.objects.get(entity_type="projects.site", entity_id=str(site.pk))
        self.assertEqual(event.project_id, project.pk)

        list_response = self.client.get(
            "/api/projects/sites/",
            {"project": str(project.pk)},
        )
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(
            [row["id"] for row in list_response.data["data"]["results"]],
            [str(site.pk)],
        )

    def test_project_scoped_site_user_cannot_list_or_retrieve_other_project_site(self):
        visible_project = self._create_site_project("Visible Site Project", "visible-site-project")
        hidden_project = self._create_site_project("Hidden Site Project", "hidden-site-project")
        visible_site = Site.objects.create(
            project=visible_project,
            name="Visible Site",
            code="visible-site",
        )
        hidden_site = Site.objects.create(
            project=hidden_project,
            name="Hidden Site",
            code="hidden-site",
        )
        scoped_user = get_user_model().objects.create_user(
            username="site-scoped-viewer",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=scoped_user,
            role=self.role,
            organization=self.organization,
            project_id=visible_project.pk,
        )
        self.client.force_authenticate(scoped_user)

        list_response = self.client.get("/api/projects/sites/")
        self.assertEqual(list_response.status_code, 200)
        listed_ids = {row["id"] for row in list_response.data["data"]["results"]}
        self.assertEqual(listed_ids, {str(visible_site.pk)})
        hidden_response = self.client.get(f"/api/projects/sites/{hidden_site.pk}/")
        self.assertEqual(hidden_response.status_code, 403)

    def test_site_cannot_be_moved_between_projects(self):
        project = self._create_site_project("Original Site Project", "original-site-project")
        other_project = self._create_site_project("Other Site Project", "other-site-project")
        site = Site.objects.create(
            project=project,
            name="Fixed Project Site",
            code="fixed-project-site",
        )

        response = self.client.patch(
            f"/api/projects/sites/{site.pk}/",
            {"project": str(other_project.pk)},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("project", response.data["errors"])
        site.refresh_from_db()
        self.assertEqual(site.project_id, project.pk)

    def test_project_supports_multiple_sites_without_changing_legacy_report(self):
        project = self._create_site_project("Multi Site Project", "multi-site-project")
        report = SiteReport.objects.create(
            project=project,
            report_date="2027-02-10",
            submitted_by=self.user,
            work_summary="Legacy project-level report.",
        )

        first = Site.objects.create(
            project=project,
            name="East Work Area",
            code="east-work-area",
        )
        second = Site.objects.create(
            project=project,
            name="West Work Area",
            code="west-work-area",
        )

        self.assertEqual(project.sites.count(), 2)
        report.refresh_from_db()
        self.assertEqual(report.project_id, project.pk)
        self.assertEqual(report.work_summary, "Legacy project-level report.")
        self.assertEqual({first.project_id, second.project_id}, {project.pk})

    def test_project_scoped_user_cannot_access_another_project(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Scoped Allowed Project",
            code="scoped-allowed-project",
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Scoped Denied Project",
            code="scoped-denied-project",
        )
        user = get_user_model().objects.create_user(
            username="project-scoped-user",
            password="Strong-Password-2026!",
        )
        role = Role.objects.get(code="project-manager")
        RoleAssignment.objects.create(
            user=user,
            role=role,
            organization=self.organization,
            project_id=project.pk,
        )
        self.client.force_authenticate(user)

        allowed = self.client.get(
            f"/api/projects/{project.pk}/schedule/",
        )
        denied = self.client.get(
            f"/api/projects/{other_project.pk}/schedule/",
        )
        detail_denied = self.client.get(
            f"/api/projects/{other_project.pk}/",
        )

        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(detail_denied.status_code, 403)

    def test_project_scoped_planning_role_can_view_schedule_but_not_projects_detail(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Planning Scoped Project",
            code="planning-scoped-project",
        )
        user = get_user_model().objects.create_user(
            username="planning-scoped-user",
            password="Strong-Password-2026!",
        )
        role = Role.objects.create(
            code="planning-only-scoped",
            name="Planning Only Scoped",
        )
        role.permissions.add(
            AccessPermission.objects.get(code="planning-view"),
        )
        RoleAssignment.objects.create(
            user=user,
            role=role,
            organization=self.organization,
            project_id=project.pk,
        )
        self.client.force_authenticate(user)

        schedule = self.client.get(
            f"/api/projects/{project.pk}/schedule/",
        )
        progress = self.client.get(
            f"/api/projects/{project.pk}/progress/",
        )
        detail = self.client.get(
            f"/api/projects/{project.pk}/",
        )

        self.assertEqual(schedule.status_code, 200)
        self.assertEqual(progress.status_code, 403)
        self.assertEqual(detail.status_code, 403)

    def test_project_scoped_user_can_list_only_assigned_project_and_planning_records(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Assigned Project",
            code="assigned-project",
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Unassigned Project",
            code="unassigned-project",
        )
        package = WorkPackage.objects.create(
            project=project,
            name="Assigned Package",
            code="assigned-package",
            sequence=1,
        )
        predecessor = Task.objects.create(
            project=project,
            work_package=package,
            name="Assigned Predecessor",
            code="assigned-predecessor",
            sequence=1,
        )
        successor = Task.objects.create(
            project=project,
            work_package=package,
            name="Assigned Successor",
            code="assigned-successor",
            sequence=2,
        )
        TaskDependency.objects.create(
            predecessor=predecessor,
            successor=successor,
        )
        Milestone.objects.create(
            project=project,
            name="Assigned Milestone",
            code="assigned-milestone",
            target_date="2027-06-01",
        )
        WorkPackage.objects.create(
            project=other_project,
            name="Other Package",
            code="other-package",
            sequence=1,
        )

        scoped_user = get_user_model().objects.create_user(
            username="project-scoped-list-user",
            password="Strong-Password-2026!",
        )
        scoped_role = Role.objects.create(
            code="project-scoped-list-role",
            name="Project Scoped List Role",
        )
        scoped_role.permissions.add(
            AccessPermission.objects.get(code="projects-view"),
            AccessPermission.objects.get(code="planning-view"),
        )
        RoleAssignment.objects.create(
            user=scoped_user,
            role=scoped_role,
            organization=self.organization,
            project_id=project.pk,
        )
        self.client.force_authenticate(scoped_user)

        project_list = self.client.get(
            f"/api/projects/?organization={self.organization.pk}",
        )
        self.assertEqual(project_list.status_code, 200)
        self.assertEqual(
            [row["id"] for row in project_list.data["data"]["results"]],
            [str(project.pk)],
        )
        endpoint_counts = {
            "work-packages": 1,
            "tasks": 2,
            "task-dependencies": 1,
            "milestones": 1,
        }
        for endpoint, expected_count in endpoint_counts.items():
            with self.subTest(endpoint=endpoint):
                response = self.client.get(
                    f"/api/projects/{endpoint}/?project={project.pk}",
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["data"]["count"], expected_count)

        denied = self.client.get(f"/api/projects/{other_project.pk}/")
        self.assertEqual(denied.status_code, 403)

    def test_inactive_project_role_assignment_revokes_project_access(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Inactive Scope Project",
            code="inactive-scope-project",
        )
        user = get_user_model().objects.create_user(
            username="inactive-scope-user",
            password="Strong-Password-2026!",
        )
        role = Role.objects.get(code="project-manager")
        assignment = RoleAssignment.objects.create(
            user=user,
            role=role,
            organization=self.organization,
            project_id=project.pk,
        )
        self.client.force_authenticate(user)

        before = self.client.get(
            f"/api/projects/{project.pk}/",
        )
        role.is_active = False
        role.save(update_fields=("is_active",))
        after = self.client.get(
            f"/api/projects/{project.pk}/",
        )

        self.assertEqual(before.status_code, 200)
        self.assertEqual(after.status_code, 403)
        self.assertTrue(RoleAssignment.objects.filter(pk=assignment.pk).exists())

    def test_project_activity_returns_only_matching_project_events(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Activity Project",
            code="activity-project",
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Other Activity Project",
            code="other-activity-project",
        )
        matching = AuditLog.objects.create(
            actor=self.user,
            actor_identifier=self.user.username,
            action=AuditAction.STATUS_CHANGE,
            entity_type="projects.project",
            entity_id=str(project.pk),
            organization_id=self.organization.pk,
            project_id=project.pk,
            summary="Changed project status.",
            metadata={"changed_fields": ["status"]},
        )
        AuditLog.objects.create(
            actor=self.user,
            actor_identifier=self.user.username,
            action=AuditAction.UPDATE,
            entity_type="projects.project",
            entity_id=str(other_project.pk),
            organization_id=self.organization.pk,
            project_id=other_project.pk,
            summary="Changed other project.",
        )

        response = self.client.get(
            f"/api/projects/{project.pk}/activity/",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.data["data"]
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["id"], str(matching.pk))
        self.assertEqual(payload["results"][0]["action"], AuditAction.STATUS_CHANGE)
        self.assertEqual(payload["results"][0]["entity_type"], "projects.project")

    def test_project_activity_supports_action_and_entity_filters(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Filtered Activity Project",
            code="filtered-activity-project",
        )
        AuditLog.objects.create(
            action=AuditAction.CREATE,
            entity_type="projects.task",
            entity_id=str(uuid.uuid4()),
            organization_id=self.organization.pk,
            project_id=project.pk,
            summary="Created task.",
        )
        AuditLog.objects.create(
            action=AuditAction.UPDATE,
            entity_type="projects.project",
            entity_id=str(project.pk),
            organization_id=self.organization.pk,
            project_id=project.pk,
            summary="Updated project.",
        )

        response = self.client.get(
            f"/api/projects/{project.pk}/activity/",
            {"action": AuditAction.CREATE, "entity_type": "projects.task"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.data["data"]
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["entity_type"], "projects.task")

    def test_project_activity_requires_audit_permission(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Audit Permission Project",
            code="audit-permission-project",
        )
        role = Role.objects.create(
            code="project-only-role",
            name="Project Only Role",
        )
        role.permissions.add(
            AccessPermission.objects.get(code="projects-view"),
        )
        user = get_user_model().objects.create_user(
            username="no-audit-user",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=user,
            role=role,
            organization=self.organization,
        )
        self.client.force_authenticate(user)

        response = self.client.get(
            f"/api/projects/{project.pk}/activity/",
        )

        self.assertEqual(response.status_code, 403)

    def test_project_progress_is_derived_from_active_tasks(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Progress Project",
            code="progress-project",
        )
        package = WorkPackage.objects.create(
            project=project,
            name="Progress Package",
            code="progress-package",
            sequence=1,
        )
        Task.objects.create(
            project=project,
            work_package=package,
            name="Task 25",
            code="task-25",
            sequence=1,
            progress_percent=25,
            status=Task.Status.IN_PROGRESS,
        )
        Task.objects.create(
            project=project,
            work_package=package,
            name="Task 75",
            code="task-75",
            sequence=2,
            progress_percent=75,
            status=Task.Status.COMPLETED,
        )
        Task.objects.create(
            project=project,
            work_package=package,
            name="Inactive Task",
            code="inactive-task",
            sequence=3,
            progress_percent=100,
            is_active=False,
        )
        Milestone.objects.create(
            project=project,
            work_package=package,
            name="Progress Milestone",
            code="progress-milestone",
            target_date="2027-06-30",
            status=Milestone.Status.ACHIEVED,
        )

        response = self.client.get(
            f"/api/projects/{project.pk}/progress/",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.data["data"]
        self.assertEqual(payload["progress_percent"], 50)
        self.assertEqual(payload["task_count"], 2)
        self.assertEqual(payload["completed_task_count"], 1)
        self.assertEqual(payload["milestone_count"], 1)
        self.assertEqual(payload["achieved_milestone_count"], 1)
        self.assertEqual(payload["work_packages"][0]["progress_percent"], 50)

    def test_project_progress_returns_zero_without_tasks(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Empty Progress Project",
            code="empty-progress-project",
        )

        response = self.client.get(
            f"/api/projects/{project.pk}/progress/",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.data["data"]
        self.assertEqual(payload["progress_percent"], 0)
        self.assertEqual(payload["task_count"], 0)
        self.assertEqual(payload["work_packages"], [])
        self.assertEqual(payload["milestone_count"], 0)

    def test_project_progress_is_hidden_across_organizations(self):
        other_project = Project.objects.create(
            organization=self.other_organization,
            development_phase=DevelopmentPhase.objects.create(
                development=Development.objects.create(
                    organization=self.other_organization,
                    name="Hidden Progress Development",
                    code="hidden-progress-development",
                ),
                name="Hidden Progress Phase",
                code="hidden-progress-phase",
                sequence=1,
            ),
            category=ProjectCategory.objects.create(
                organization=self.other_organization,
                name="Hidden Progress Category",
                code="hidden-progress-category",
            ),
            name="Hidden Progress Project",
            code="hidden-progress-project",
        )

        response = self.client.get(
            f"/api/projects/{other_project.pk}/progress/",
        )

        self.assertEqual(response.status_code, 403)

    def test_team_member_assignment_requires_active_org_role(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Team Project",
            code="team-project",
        )
        member = get_user_model().objects.create_user(
            username="team-member",
            password="Strong-Password-2026!",
        )
        role = Role.objects.get(code="site-engineer-supervisor")
        RoleAssignment.objects.create(
            user=member,
            role=role,
            organization=self.organization,
        )
        response = self.client.post(
            "/api/projects/team-members/",
            {
                "project": str(project.pk),
                "user": str(member.pk),
                "role_title": "Site Engineer",
                "status": ProjectTeamMember.Status.ACTIVE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        assignment = ProjectTeamMember.objects.get(project=project)
        self.assertEqual(assignment.user, member)

    def test_team_member_rejects_invalid_date_range(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Team Date Project",
            code="team-date-project",
        )
        member = get_user_model().objects.create_user(
            username="team-date-member",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=member,
            role=Role.objects.get(code="project-manager"),
            organization=self.organization,
        )
        response = self.client.post(
            "/api/projects/team-members/",
            {
                "project": str(project.pk),
                "user": str(member.pk),
                "start_date": "2027-12-31",
                "end_date": "2027-01-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("end_date", response.data["errors"])

    def test_team_member_uniqueness_per_project(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Unique Team Project",
            code="unique-team-project",
        )
        member = get_user_model().objects.create_user(
            username="unique-team-member",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=member,
            role=Role.objects.get(code="project-manager"),
            organization=self.organization,
        )
        ProjectTeamMember.objects.create(project=project, user=member)
        response = self.client.post(
            "/api/projects/team-members/",
            {
                "project": str(project.pk),
                "user": str(member.pk),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_contractor_assignment_matches_project_organization(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Contractor Project",
            code="contractor-project",
        )
        contractor = Contractor.objects.create(
            organization=self.organization,
            name="Alpha Contractors",
            code="alpha-contractors",
        )
        response = self.client.post(
            "/api/projects/contractor-assignments/",
            {
                "project": str(project.pk),
                "contractor": str(contractor.pk),
                "role_title": "Civil works contractor",
                "status": ProjectContractor.Status.ACTIVE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        assignment = ProjectContractor.objects.get(project=project)
        self.assertEqual(assignment.contractor, contractor)

    def test_contractor_assignment_rejects_cross_org_contractor(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Contractor Scope Project",
            code="contractor-scope-project",
        )
        contractor = Contractor.objects.create(
            organization=self.other_organization,
            name="Cross Org Contractor",
            code="cross-org-contractor",
        )
        response = self.client.post(
            "/api/projects/contractor-assignments/",
            {
                "project": str(project.pk),
                "contractor": str(contractor.pk),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("contractor", response.data["errors"])

    def test_assignment_status_updates_are_audited(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Assignment Audit Project",
            code="assignment-audit-project",
        )
        contractor = Contractor.objects.create(
            organization=self.organization,
            name="Audit Contractor",
            code="audit-contractor",
        )
        assignment = ProjectContractor.objects.create(
            project=project,
            contractor=contractor,
        )
        response = self.client.patch(
            f"/api/projects/contractor-assignments/{assignment.pk}/",
            {"status": ProjectContractor.Status.ACTIVE},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, ProjectContractor.Status.ACTIVE)
        event = AuditLog.objects.filter(
            entity_type="projects.projectcontractor",
            entity_id=str(assignment.pk),
        ).latest("created_at")
        self.assertEqual(event.action, AuditAction.STATUS_CHANGE)

    def test_create_milestone_and_schedule_snapshot(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Schedule Project",
            code="schedule-project",
        )
        work_package = WorkPackage.objects.create(
            project=project,
            name="Schedule Package",
            code="schedule-package",
            sequence=1,
            start_date="2027-01-01",
            planned_completion_date="2027-06-30",
        )
        milestone_response = self.client.post(
            "/api/projects/milestones/",
            {
                "project": str(project.pk),
                "work_package": str(work_package.pk),
                "name": "Foundation Complete",
                "code": "foundation-complete",
                "target_date": "2027-03-31",
                "status": Milestone.Status.PLANNED,
            },
            format="json",
        )

        self.assertEqual(milestone_response.status_code, 201)
        milestone = Milestone.objects.get(code="foundation-complete")
        event = AuditLog.objects.get(
            entity_type="projects.milestone",
            entity_id=str(milestone.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)

        task = Task.objects.create(
            project=project,
            work_package=work_package,
            name="Pour Foundation",
            code="pour-foundation",
            sequence=1,
            start_date="2027-01-15",
            planned_completion_date="2027-03-15",
        )
        schedule_response = self.client.get(
            f"/api/projects/{project.pk}/schedule/",
        )

        self.assertEqual(schedule_response.status_code, 200)
        payload = schedule_response.data["data"]
        self.assertEqual(payload["project_id"], str(project.pk))
        self.assertEqual(
            {item["id"] for item in payload["work_packages"]},
            {str(work_package.pk)},
        )
        self.assertEqual(
            {item["id"] for item in payload["tasks"]},
            {str(task.pk)},
        )
        self.assertEqual(
            {item["id"] for item in payload["milestones"]},
            {str(milestone.pk)},
        )

    def test_milestone_rejects_cross_project_work_package(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Milestone Scope Project",
            code="milestone-scope-project",
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Other Milestone Project",
            code="other-milestone-project",
        )
        other_package = WorkPackage.objects.create(
            project=other_project,
            name="Other Milestone Package",
            code="other-milestone-package",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/milestones/",
            {
                "project": str(project.pk),
                "work_package": str(other_package.pk),
                "name": "Invalid Milestone",
                "code": "invalid-milestone",
                "target_date": "2027-05-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("work_package", response.data["errors"])

    def test_milestone_status_update_records_status_change_audit(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Milestone Status Project",
            code="milestone-status-project",
        )
        milestone = Milestone.objects.create(
            project=project,
            name="Status Milestone",
            code="status-milestone",
            target_date="2027-04-30",
        )
        response = self.client.patch(
            f"/api/projects/milestones/{milestone.pk}/",
            {
                "status": Milestone.Status.ACHIEVED,
                "achieved_date": "2027-04-29",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        milestone.refresh_from_db()
        self.assertEqual(milestone.status, Milestone.Status.ACHIEVED)
        event = AuditLog.objects.filter(
            entity_type="projects.milestone",
            entity_id=str(milestone.pk),
        ).latest("created_at")
        self.assertEqual(event.action, AuditAction.STATUS_CHANGE)

    def test_milestone_schedule_is_hidden_across_projects(self):
        other_project = Project.objects.create(
            organization=self.other_organization,
            development_phase=DevelopmentPhase.objects.create(
                development=Development.objects.create(
                    organization=self.other_organization,
                    name="Other Schedule Development",
                    code="other-schedule-development",
                ),
                name="Other Schedule Phase",
                code="other-schedule-phase",
                sequence=1,
            ),
            category=ProjectCategory.objects.create(
                organization=self.other_organization,
                name="Other Schedule Category",
                code="other-schedule-category",
            ),
            name="Hidden Schedule Project",
            code="hidden-schedule-project",
        )
        response = self.client.get(
            f"/api/projects/{other_project.pk}/schedule/",
        )

        self.assertEqual(response.status_code, 403)

    def test_create_work_package_with_audit_event(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Work Breakdown Project",
            code="work-breakdown-project",
        )
        response = self.client.post(
            "/api/projects/work-packages/",
            {
                "project": str(project.pk),
                "name": "Earthworks",
                "code": "earthworks",
                "sequence": 1,
                "status": WorkPackage.Status.PLANNED,
                "start_date": "2027-01-01",
                "planned_completion_date": "2027-03-31",
                "approved_budget": "100000.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        work_package = WorkPackage.objects.get(code="earthworks")
        event = AuditLog.objects.get(
            entity_type="projects.workpackage",
            entity_id=str(work_package.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.organization_id, self.organization.pk)
        self.assertEqual(event.project_id, project.pk)

    def test_work_package_parent_must_share_project(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Parent Project",
            code="parent-project",
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Other Parent Project",
            code="other-parent-project",
        )
        parent = WorkPackage.objects.create(
            project=other_project,
            name="Other Parent",
            code="other-parent",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/work-packages/",
            {
                "project": str(project.pk),
                "parent": str(parent.pk),
                "name": "Invalid Child",
                "code": "invalid-child",
                "sequence": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("parent", response.data["errors"])

    def test_work_package_rejects_completion_before_start(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Date Project",
            code="date-project",
        )
        response = self.client.post(
            "/api/projects/work-packages/",
            {
                "project": str(project.pk),
                "name": "Invalid Dates",
                "code": "invalid-dates",
                "sequence": 1,
                "start_date": "2027-12-31",
                "planned_completion_date": "2027-01-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("planned_completion_date", response.data["errors"])

    def test_work_package_sequence_is_unique_per_project(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Sequence Project",
            code="sequence-project",
        )
        WorkPackage.objects.create(
            project=project,
            name="Existing Package",
            code="existing-package",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/work-packages/",
            {
                "project": str(project.pk),
                "name": "Duplicate Sequence",
                "code": "duplicate-sequence",
                "sequence": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_work_package_status_update_records_status_change_audit(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Status Package Project",
            code="status-package-project",
        )
        work_package = WorkPackage.objects.create(
            project=project,
            name="Status Package",
            code="status-package",
            sequence=1,
        )
        response = self.client.patch(
            f"/api/projects/work-packages/{work_package.pk}/",
            {"status": WorkPackage.Status.IN_PROGRESS},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        work_package.refresh_from_db()
        self.assertEqual(work_package.status, WorkPackage.Status.IN_PROGRESS)
        event = AuditLog.objects.filter(
            entity_type="projects.workpackage",
            entity_id=str(work_package.pk),
        ).latest("created_at")
        self.assertEqual(event.action, AuditAction.STATUS_CHANGE)

    def test_work_package_list_is_limited_to_project_scope(self):
        visible_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Visible Package Project",
            code="visible-package-project",
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Hidden Package Project",
            code="hidden-package-project",
        )
        visible = WorkPackage.objects.create(
            project=visible_project,
            name="Visible Package",
            code="visible-package",
            sequence=1,
        )
        WorkPackage.objects.create(
            project=other_project,
            name="Hidden Package",
            code="hidden-package",
            sequence=1,
        )

        response = self.client.get(
            "/api/projects/work-packages/",
            {"project": str(visible_project.pk)},
        )

        self.assertEqual(response.status_code, 200)
        ids = {
            item["id"]
            for item in response.data["data"]["results"]
        }
        self.assertEqual(ids, {str(visible.pk)})

    def test_create_task_and_dependency_with_audit_events(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Task Project",
            code="task-project",
        )
        work_package = WorkPackage.objects.create(
            project=project,
            name="Task Package",
            code="task-package",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(project.pk),
                "work_package": str(work_package.pk),
                "name": "Excavation",
                "code": "excavation",
                "sequence": 1,
                "status": Task.Status.NOT_STARTED,
                "priority": Task.Priority.HIGH,
                "start_date": "2027-01-01",
                "planned_completion_date": "2027-01-15",
                "progress_percent": 0,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        predecessor = Task.objects.get(code="excavation")

        second_response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(project.pk),
                "work_package": str(work_package.pk),
                "name": "Foundation",
                "code": "foundation",
                "sequence": 2,
                "status": Task.Status.NOT_STARTED,
                "priority": Task.Priority.MEDIUM,
            },
            format="json",
        )
        self.assertEqual(second_response.status_code, 201)
        successor = Task.objects.get(code="foundation")

        dependency_response = self.client.post(
            "/api/projects/task-dependencies/",
            {
                "predecessor": str(predecessor.pk),
                "successor": str(successor.pk),
                "dependency_type": TaskDependency.DependencyType.FINISH_TO_START,
                "lag_days": 2,
            },
            format="json",
        )

        self.assertEqual(dependency_response.status_code, 201)
        dependency = TaskDependency.objects.get(predecessor=predecessor)
        event = AuditLog.objects.get(
            entity_type="projects.taskdependency",
            entity_id=str(dependency.pk),
        )
        self.assertEqual(event.action, AuditAction.CREATE)
        self.assertEqual(event.project_id, project.pk)

    def test_task_requires_work_package_from_same_project(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Task Scope Project",
            code="task-scope-project",
        )
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Other Task Scope Project",
            code="other-task-scope-project",
        )
        other_package = WorkPackage.objects.create(
            project=other_project,
            name="Other Task Package",
            code="other-task-package",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(project.pk),
                "work_package": str(other_package.pk),
                "name": "Invalid Task",
                "code": "invalid-task",
                "sequence": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("work_package", response.data["errors"])

    def test_task_rejects_invalid_dates_and_progress(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Task Validation Project",
            code="task-validation-project",
        )
        work_package = WorkPackage.objects.create(
            project=project,
            name="Task Validation Package",
            code="task-validation-package",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(project.pk),
                "work_package": str(work_package.pk),
                "name": "Invalid Task Dates",
                "code": "invalid-task-dates",
                "sequence": 1,
                "start_date": "2027-12-31",
                "planned_completion_date": "2027-01-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("planned_completion_date", response.data["errors"])

        progress_response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(project.pk),
                "work_package": str(work_package.pk),
                "name": "Invalid Task Progress",
                "code": "invalid-task-progress",
                "sequence": 2,
                "progress_percent": 101,
            },
            format="json",
        )
        self.assertEqual(progress_response.status_code, 400)
        self.assertIn("progress_percent", progress_response.data["errors"])

    def test_dependency_rejects_self_and_cross_project_pairs(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Dependency Project",
            code="dependency-project",
        )
        work_package = WorkPackage.objects.create(
            project=project,
            name="Dependency Package",
            code="dependency-package",
            sequence=1,
        )
        task = Task.objects.create(
            project=project,
            work_package=work_package,
            name="Self Dependency",
            code="self-dependency",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/task-dependencies/",
            {
                "predecessor": str(task.pk),
                "successor": str(task.pk),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("successor", response.data["errors"])

        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Cross Dependency Project",
            code="cross-dependency-project",
        )
        other_package = WorkPackage.objects.create(
            project=other_project,
            name="Cross Dependency Package",
            code="cross-dependency-package",
            sequence=1,
        )
        other_task = Task.objects.create(
            project=other_project,
            work_package=other_package,
            name="Cross Task",
            code="cross-task",
            sequence=1,
        )
        response = self.client.post(
            "/api/projects/task-dependencies/",
            {
                "predecessor": str(task.pk),
                "successor": str(other_task.pk),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("successor", response.data["errors"])

    def test_task_status_update_records_status_change_audit(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Task Status Project",
            code="task-status-project",
        )
        work_package = WorkPackage.objects.create(
            project=project,
            name="Task Status Package",
            code="task-status-package",
            sequence=1,
        )
        task = Task.objects.create(
            project=project,
            work_package=work_package,
            name="Status Task",
            code="status-task",
            sequence=1,
        )
        response = self.client.patch(
            f"/api/projects/tasks/{task.pk}/",
            {"status": Task.Status.IN_PROGRESS, "progress_percent": 25},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.IN_PROGRESS)
        event = AuditLog.objects.filter(
            entity_type="projects.task",
            entity_id=str(task.pk),
        ).latest("created_at")
        self.assertEqual(event.action, AuditAction.STATUS_CHANGE)

    def test_category_crud_is_scoped_to_organization(self):
        response = self.client.post(
            "/api/projects/categories/",
            {
                "organization": str(self.organization.pk),
                "name": "Utilities",
                "code": "utilities",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        category = ProjectCategory.objects.get(code="utilities")
        self.assertEqual(category.organization, self.organization)

        response = self.client.post(
            "/api/projects/categories/",
            {
                "organization": str(self.other_organization.pk),
                "name": "Cross Organization",
                "code": "cross-org-category",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_project_manager_requires_active_organization_assignment(self):
        manager = get_user_model().objects.create_user(
            username="project-manager",
            password="Strong-Password-2026!",
        )
        project_manager_role = Role.objects.get(code="project-manager")
        RoleAssignment.objects.create(
            user=manager,
            role=project_manager_role,
            organization=self.organization,
        )

        response = self.client.post(
            "/api/projects/",
            self.project_payload(project_manager=str(manager.pk)),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        project = Project.objects.get(code="road-expansion")
        self.assertEqual(project.project_manager, manager)

    def test_project_workspace_returns_hierarchy_and_permission_modules(self):
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Workspace Project",
            code="workspace-project",
        )

        response = self.client.get(
            f"/api/projects/{project.pk}/workspace/",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.data["data"]
        self.assertEqual(payload["project"]["id"], str(project.pk))
        self.assertEqual(
            payload["hierarchy"]["development"]["id"],
            str(self.development.pk),
        )
        modules = {
            module["key"]: module["enabled"]
            for module in payload["modules"]
        }
        self.assertTrue(modules["overview"])
        self.assertTrue(modules["team"])
        self.assertTrue(modules["work_breakdown"])
        self.assertFalse(modules["documents"])
        self.assertTrue(modules["activity"])

    def test_project_workspace_is_hidden_across_organizations(self):
        other_development = Development.objects.create(
            organization=self.other_organization,
            name="Other Workspace Development",
            code="other-workspace-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Other Workspace Phase",
            code="other-workspace-phase",
            sequence=1,
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_organization,
            name="Other Workspace Category",
            code="other-workspace-category",
        )
        hidden = Project.objects.create(
            organization=self.other_organization,
            development_phase=other_phase,
            category=other_category,
            name="Hidden Workspace Project",
            code="hidden-workspace-project",
        )

        response = self.client.get(
            f"/api/projects/{hidden.pk}/workspace/",
        )

        self.assertEqual(response.status_code, 403)

    def test_project_manager_options_scoped_to_organization_and_permission(self):
        exec_user = get_user_model().objects.create_user(
            username="exec-pm-picker",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=exec_user,
            role=Role.objects.get(code="executive-management"),
            organization=self.organization,
        )
        pm_user = get_user_model().objects.create_user(
            username="ama-pm",
            first_name="Ama",
            last_name="Boateng",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=pm_user,
            role=Role.objects.get(code="project-manager"),
            organization=self.organization,
        )
        other_user = get_user_model().objects.create_user(
            username="other-org-pm",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=other_user,
            role=Role.objects.get(code="project-manager"),
            organization=self.other_organization,
        )
        unassigned_user = get_user_model().objects.create_user(
            username="investor-no-role",
            password="Strong-Password-2026!",
        )

        self.client.force_authenticate(user=exec_user)
        response = self.client.get(
            f"/api/projects/manager-options/?organization={self.organization.pk}",
        )
        self.assertEqual(response.status_code, 200)
        usernames = {row["username"] for row in response.data["data"]}
        self.assertIn("ama-pm", usernames)
        self.assertIn("exec-pm-picker", usernames)
        self.assertNotIn("other-org-pm", usernames)
        self.assertNotIn("investor-no-role", usernames)

        view_only_user = get_user_model().objects.create_user(
            username="view-only-pm-picker",
            password="Strong-Password-2026!",
        )
        view_role = Role.objects.create(code="projects-view-only", name="Projects View Only")
        view_role.permissions.add(AccessPermission.objects.get(code="projects-view"))
        RoleAssignment.objects.create(
            user=view_only_user,
            role=view_role,
            organization=self.organization,
        )
        self.client.force_authenticate(user=view_only_user)
        denied = self.client.get(
            f"/api/projects/manager-options/?organization={self.organization.pk}",
        )
        self.assertEqual(denied.status_code, 403)

    def test_task_assignee_options_scoped_to_project_and_planning_manage(self):
        engineer = get_user_model().objects.create_user(
            username="kweku-assignee",
            first_name="Kweku",
            last_name="Asante",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=engineer,
            role=Role.objects.get(code="site-engineer-supervisor"),
            organization=self.organization,
        )
        other_user = get_user_model().objects.create_user(
            username="other-org-assignee",
            password="Strong-Password-2026!",
        )
        RoleAssignment.objects.create(
            user=other_user,
            role=Role.objects.get(code="site-engineer-supervisor"),
            organization=self.other_organization,
        )
        project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Planning Assignee Project",
            code="plan-assignee-proj",
        )

        self.client.force_authenticate(user=self.user)
        response = self.client.get(
            f"/api/projects/tasks/assignee-options/?project={project.pk}",
        )
        self.assertEqual(response.status_code, 200)
        usernames = {row["username"] for row in response.data["data"]}
        self.assertIn("kweku-assignee", usernames)
        self.assertNotIn("other-org-assignee", usernames)

        self.client.force_authenticate(user=engineer)
        denied = self.client.get(
            f"/api/projects/tasks/assignee-options/?project={project.pk}",
        )
        self.assertEqual(denied.status_code, 403)
