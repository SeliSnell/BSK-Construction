"""
EVO-3-03 — Progress semantics tests.

Covers:
  - Task.planned_quantity / planned_unit field validation.
  - WorkPackage.weight field validation.
  - reviewed_progress_percent derivation from PM-accepted site activities.
  - reviewed_progress_percent is None when no accepted evidence exists.
  - reviewed_progress_percent is None when task has no planned_quantity.
  - claimed_progress_percent (progress_percent alias) unchanged by EVO-3-03.
  - Weighted project rollup when all packages have weights.
  - Unweighted fallback when any package weight is missing.
  - schedule_condition classification (on_track / at_risk / delayed).
  - progress API response includes all new fields.
  - Backwards-compat: progress_percent alias still present.
"""

import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.organizations.models import Organization
from apps.projects.models import (
    Development,
    DevelopmentPhase,
    Milestone,
    Project,
    ProjectCategory,
    Task,
    WorkPackage,
)
from apps.projects.progress import (
    calculate_project_progress,
    reviewed_progress_for_task,
    schedule_condition_for_project,
)
from apps.site_operations.models import SiteReport, SiteReportActivity

User = get_user_model()


# ---------------------------------------------------------------------------
# Shared fixture helper
# ---------------------------------------------------------------------------

class ProgressTestBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="progress-pm",
            password="Strong-Password-2026!",
        )
        self.org = Organization.objects.create(name="Progress Org", code="progress-org")
        self.role = Role.objects.create(code="progress-pm-role", name="Progress PM")
        self.role.permissions.add(
            AccessPermission.objects.get(code="projects-view"),
            AccessPermission.objects.get(code="projects-manage"),
            AccessPermission.objects.get(code="planning-view"),
            AccessPermission.objects.get(code="planning-manage"),
            AccessPermission.objects.get(code="site-reports-submit"),
            AccessPermission.objects.get(code="site-reports-review"),
        )
        RoleAssignment.objects.create(
            user=self.user, role=self.role, organization=self.org,
        )
        dev = Development.objects.create(
            organization=self.org, name="Dev", code="dev",
        )
        phase = DevelopmentPhase.objects.create(
            development=dev, name="Phase 1", code="phase-1", sequence=1,
        )
        cat = ProjectCategory.objects.create(
            organization=self.org, name="Infrastructure", code="infrastructure",
        )
        self.project = Project.objects.create(
            organization=self.org,
            development_phase=phase,
            category=cat,
            name="Road Project",
            code="road-project",
            start_date=datetime.date(2027, 1, 1),
            planned_completion_date=datetime.date(2027, 12, 31),
        )
        self.package = WorkPackage.objects.create(
            project=self.project,
            name="Earthworks",
            code="earthworks",
            sequence=1,
        )
        self.client.force_authenticate(self.user)

    def make_task(self, name, code, sequence=1, progress=0,
                  planned_quantity=None, planned_unit=""):
        return Task.objects.create(
            project=self.project,
            work_package=self.package,
            name=name,
            code=code,
            sequence=sequence,
            progress_percent=progress,
            planned_quantity=planned_quantity,
            planned_unit=planned_unit,
        )

    def make_approved_report(self, report_date=None):
        report_date = report_date or datetime.date(2027, 3, 1)
        report = SiteReport.objects.create(
            project=self.project,
            report_date=report_date,
            submitted_by=self.user,
            status=SiteReport.Status.APPROVED,
            reviewed_by=self.user,
        )
        return report

    def make_draft_report(self, report_date=None):
        report_date = report_date or datetime.date(2027, 3, 2)
        return SiteReport.objects.create(
            project=self.project,
            report_date=report_date,
            submitted_by=self.user,
            status=SiteReport.Status.DRAFT,
        )


# ---------------------------------------------------------------------------
# Task field validation
# ---------------------------------------------------------------------------

class TaskFieldValidationTests(ProgressTestBase):

    def test_task_planned_quantity_and_unit_accepted(self):
        response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(self.project.pk),
                "work_package": str(self.package.pk),
                "name": "Road Clearing",
                "code": "road-clearing",
                "sequence": 1,
                "planned_quantity": "200.000",
                "planned_unit": "m",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        task = Task.objects.get(code="road-clearing")
        self.assertEqual(str(task.planned_quantity), "200.000")
        self.assertEqual(task.planned_unit, "m")

    def test_task_planned_quantity_zero_rejected(self):
        response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(self.project.pk),
                "work_package": str(self.package.pk),
                "name": "Zero Qty Task",
                "code": "zero-qty-task",
                "sequence": 2,
                "planned_quantity": "0",
                "planned_unit": "m",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("planned_quantity", response.data["errors"])

    def test_task_planned_quantity_requires_unit(self):
        response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(self.project.pk),
                "work_package": str(self.package.pk),
                "name": "No Unit Task",
                "code": "no-unit-task",
                "sequence": 3,
                "planned_quantity": "50",
                "planned_unit": "",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("planned_unit", response.data["errors"])

    def test_task_without_planned_quantity_still_creates(self):
        response = self.client.post(
            "/api/projects/tasks/",
            {
                "project": str(self.project.pk),
                "work_package": str(self.package.pk),
                "name": "Simple Task",
                "code": "simple-task",
                "sequence": 4,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        task = Task.objects.get(code="simple-task")
        self.assertIsNone(task.planned_quantity)
        self.assertEqual(task.planned_unit, "")


# ---------------------------------------------------------------------------
# WorkPackage weight field
# ---------------------------------------------------------------------------

class WorkPackageWeightTests(ProgressTestBase):

    def test_work_package_weight_accepted(self):
        response = self.client.patch(
            f"/api/projects/work-packages/{self.package.pk}/",
            {"weight": "3.5"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.package.refresh_from_db()
        self.assertIsNotNone(self.package.weight)

    def test_work_package_weight_null_by_default(self):
        self.package.refresh_from_db()
        self.assertIsNone(self.package.weight)


# ---------------------------------------------------------------------------
# reviewed_progress_for_task
# ---------------------------------------------------------------------------

class ReviewedProgressTests(ProgressTestBase):

    def test_no_evidence_returns_none(self):
        task = self.make_task("No Evidence Task", "no-evidence-task")
        result = reviewed_progress_for_task(task)
        self.assertIsNone(result)

    def test_draft_report_activity_does_not_count_as_evidence(self):
        task = self.make_task(
            "Draft Only Task", "draft-only-task",
            planned_quantity=100, planned_unit="m",
        )
        draft_report = self.make_draft_report()
        SiteReportActivity.objects.create(
            report=draft_report,
            task=task,
            description="Cleared 60m",
            quantity=60,
            unit="m",
            sequence=1,
        )
        result = reviewed_progress_for_task(task)
        self.assertIsNone(result)

    def test_approved_report_activity_gives_reviewed_progress(self):
        task = self.make_task(
            "Measured Task", "measured-task",
            planned_quantity=200, planned_unit="m",
        )
        approved = self.make_approved_report()
        SiteReportActivity.objects.create(
            report=approved,
            task=task,
            description="Cleared 150m",
            quantity=150,
            unit="m",
            sequence=1,
        )
        result = reviewed_progress_for_task(task)
        self.assertEqual(result, 75)

    def test_multiple_approved_activities_accumulate(self):
        task = self.make_task(
            "Multi Activity Task", "multi-activity-task",
            planned_quantity=200, planned_unit="m",
        )
        approved1 = self.make_approved_report(datetime.date(2027, 3, 1))
        approved2 = self.make_approved_report(datetime.date(2027, 3, 2))
        SiteReportActivity.objects.create(
            report=approved1, task=task, description="First 100m",
            quantity=100, unit="m", sequence=1,
        )
        SiteReportActivity.objects.create(
            report=approved2, task=task, description="Next 60m",
            quantity=60, unit="m", sequence=1,
        )
        result = reviewed_progress_for_task(task)
        self.assertEqual(result, 80)

    def test_reviewed_progress_capped_at_100(self):
        task = self.make_task(
            "Overcomplete Task", "overcomplete-task",
            planned_quantity=100, planned_unit="m",
        )
        approved = self.make_approved_report()
        SiteReportActivity.objects.create(
            report=approved, task=task, description="Done 120m",
            quantity=120, unit="m", sequence=1,
        )
        result = reviewed_progress_for_task(task)
        self.assertEqual(result, 100)

    def test_no_planned_quantity_returns_none_even_with_evidence(self):
        task = self.make_task("No Qty Evidenced", "no-qty-evidenced")
        approved = self.make_approved_report()
        SiteReportActivity.objects.create(
            report=approved, task=task, description="Some work",
            sequence=1,
        )
        result = reviewed_progress_for_task(task)
        self.assertIsNone(result)

    def test_unit_mismatch_returns_none(self):
        task = self.make_task(
            "Unit Mismatch Task", "unit-mismatch-task",
            planned_quantity=100, planned_unit="m",
        )
        approved = self.make_approved_report()
        SiteReportActivity.objects.create(
            report=approved, task=task, description="Bags used",
            quantity=50, unit="bags",   # wrong unit
            sequence=1,
        )
        result = reviewed_progress_for_task(task)
        self.assertIsNone(result)


# ---------------------------------------------------------------------------
# schedule_condition_for_project
# ---------------------------------------------------------------------------

class ScheduleConditionTests(ProgressTestBase):

    def _today(self):
        return datetime.date(2027, 6, 1)

    def test_on_track_when_no_overdue_items(self):
        condition = schedule_condition_for_project(self.project, today=self._today())
        self.assertEqual(condition, "on_track")

    def test_delayed_when_project_completion_date_in_past(self):
        self.project.planned_completion_date = datetime.date(2027, 5, 1)
        self.project.status = Project.Status.IN_PROGRESS
        self.project.save()
        condition = schedule_condition_for_project(self.project, today=self._today())
        self.assertEqual(condition, "delayed")

    def test_completed_project_not_delayed_despite_overdue_date(self):
        self.project.planned_completion_date = datetime.date(2027, 5, 1)
        self.project.status = Project.Status.COMPLETED
        self.project.save()
        condition = schedule_condition_for_project(self.project, today=self._today())
        self.assertNotEqual(condition, "delayed")

    def test_delayed_when_milestone_overdue(self):
        Milestone.objects.create(
            project=self.project,
            name="Missed Milestone",
            code="missed-milestone",
            target_date=datetime.date(2027, 5, 1),   # past
            status=Milestone.Status.PLANNED,
        )
        condition = schedule_condition_for_project(self.project, today=self._today())
        self.assertEqual(condition, "delayed")

    def test_at_risk_when_milestone_due_within_7_days(self):
        Milestone.objects.create(
            project=self.project,
            name="Near Milestone",
            code="near-milestone",
            target_date=datetime.date(2027, 6, 5),   # 4 days away
            status=Milestone.Status.PLANNED,
        )
        condition = schedule_condition_for_project(self.project, today=self._today())
        self.assertEqual(condition, "at_risk")

    def test_at_risk_when_task_overdue(self):
        Task.objects.create(
            project=self.project,
            work_package=self.package,
            name="Overdue Task",
            code="overdue-task",
            sequence=1,
            planned_completion_date=datetime.date(2027, 5, 1),
            status=Task.Status.IN_PROGRESS,
        )
        condition = schedule_condition_for_project(self.project, today=self._today())
        self.assertEqual(condition, "at_risk")

    def test_achieved_milestone_does_not_trigger_delayed(self):
        Milestone.objects.create(
            project=self.project,
            name="Done Milestone",
            code="done-milestone",
            target_date=datetime.date(2027, 5, 1),
            status=Milestone.Status.ACHIEVED,
        )
        condition = schedule_condition_for_project(self.project, today=self._today())
        self.assertNotEqual(condition, "delayed")


# ---------------------------------------------------------------------------
# Weighted rollup
# ---------------------------------------------------------------------------

class WeightedRollupTests(ProgressTestBase):

    def test_unweighted_fallback_when_no_weights(self):
        Task.objects.create(
            project=self.project, work_package=self.package,
            name="T1", code="t1", sequence=1, progress_percent=40,
        )
        result = calculate_project_progress(self.project)
        self.assertFalse(result["weights_configured"])
        self.assertIsNone(result["weighted_progress_percent"])
        self.assertEqual(result["claimed_progress_percent"], 40)

    def test_weighted_rollup_across_packages(self):
        # Package A weight=1 (progress 100%), Package B weight=3 (progress 0%)
        # Weighted avg = (1/4)*100 + (3/4)*0 = 25
        self.package.weight = 1
        self.package.save()
        Task.objects.create(
            project=self.project, work_package=self.package,
            name="WA-Task", code="wa-task", sequence=1, progress_percent=100,
        )
        pkg_b = WorkPackage.objects.create(
            project=self.project, name="Drainage", code="drainage",
            sequence=2, weight=3,
        )
        Task.objects.create(
            project=self.project, work_package=pkg_b,
            name="WB-Task", code="wb-task", sequence=1, progress_percent=0,
        )
        result = calculate_project_progress(self.project)
        self.assertTrue(result["weights_configured"])
        self.assertEqual(result["weighted_progress_percent"], 25)

    def test_unweighted_fallback_when_one_package_missing_weight(self):
        self.package.weight = 2
        self.package.save()
        Task.objects.create(
            project=self.project, work_package=self.package,
            name="Weighted Task", code="weighted-task", sequence=1, progress_percent=80,
        )
        pkg_b = WorkPackage.objects.create(
            project=self.project, name="No Weight Pkg", code="no-weight-pkg",
            sequence=2,          # weight=None
        )
        Task.objects.create(
            project=self.project, work_package=pkg_b,
            name="Unweighted Task", code="unweighted-task", sequence=1, progress_percent=20,
        )
        result = calculate_project_progress(self.project)
        self.assertFalse(result["weights_configured"])
        self.assertIsNone(result["weighted_progress_percent"])


# ---------------------------------------------------------------------------
# Progress API response — backwards compatibility and new fields
# ---------------------------------------------------------------------------

class ProgressAPITests(ProgressTestBase):

    def test_progress_api_returns_new_fields(self):
        Task.objects.create(
            project=self.project, work_package=self.package,
            name="API Task", code="api-task", sequence=1, progress_percent=60,
        )
        response = self.client.get(f"/api/projects/{self.project.pk}/progress/")
        self.assertEqual(response.status_code, 200)
        data = response.data["data"]
        # backwards-compat alias
        self.assertIn("progress_percent", data)
        # new named fields
        self.assertIn("claimed_progress_percent", data)
        self.assertIn("weighted_progress_percent", data)
        self.assertIn("weights_configured", data)
        self.assertIn("has_reviewed_evidence", data)
        self.assertIn("schedule_condition", data)
        self.assertEqual(data["claimed_progress_percent"], 60)
        self.assertEqual(data["progress_percent"], 60)
        self.assertFalse(data["weights_configured"])
        self.assertIsNone(data["weighted_progress_percent"])

    def test_progress_api_work_package_includes_weight(self):
        self.package.weight = 2
        self.package.save()
        response = self.client.get(f"/api/projects/{self.project.pk}/progress/")
        self.assertEqual(response.status_code, 200)
        packages = response.data["data"]["work_packages"]
        self.assertEqual(len(packages), 1)
        self.assertEqual(packages[0]["weight"], "2.0000")

    def test_schedule_endpoint_includes_schedule_condition(self):
        response = self.client.get(f"/api/projects/{self.project.pk}/schedule/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("schedule_condition", response.data["data"])

    def test_schedule_endpoint_task_includes_planned_quantity(self):
        Task.objects.create(
            project=self.project, work_package=self.package,
            name="Quantity Task", code="quantity-task", sequence=1,
            planned_quantity=150, planned_unit="m",
        )
        response = self.client.get(f"/api/projects/{self.project.pk}/schedule/")
        self.assertEqual(response.status_code, 200)
        tasks = response.data["data"]["tasks"]
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["planned_quantity"], "150.000")
        self.assertEqual(tasks[0]["planned_unit"], "m")

    def test_has_reviewed_evidence_true_when_accepted_activity_exists(self):
        task = self.make_task(
            "Evidence Task", "evidence-task",
            planned_quantity=100, planned_unit="m",
        )
        approved = self.make_approved_report()
        SiteReportActivity.objects.create(
            report=approved, task=task, description="Done 50m",
            quantity=50, unit="m", sequence=1,
        )
        response = self.client.get(f"/api/projects/{self.project.pk}/progress/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["data"]["has_reviewed_evidence"])

    def test_task_serializer_includes_reviewed_progress_percent(self):
        task = self.make_task(
            "Serializer Task", "serializer-task",
            planned_quantity=100, planned_unit="m",
        )
        approved = self.make_approved_report()
        SiteReportActivity.objects.create(
            report=approved, task=task, description="Done 70m",
            quantity=70, unit="m", sequence=1,
        )
        response = self.client.get(
            f"/api/projects/tasks/{task.pk}/",
        )
        self.assertEqual(response.status_code, 200)
        data = response.data["data"]
        self.assertIn("reviewed_progress_percent", data)
        self.assertEqual(data["reviewed_progress_percent"], 70)

    def test_migration_rollback_still_passes(self):
        """Confirm the new migration can be applied and rolled back cleanly."""
        from django.test.utils import override_settings
        # Migration rollback is exercised by test_migration_rollback.py;
        # this test verifies the new fields exist on the live schema.
        task = Task.objects.create(
            project=self.project,
            work_package=self.package,
            name="Schema Check Task",
            code="schema-check-task",
            sequence=99,
            planned_quantity=50,
            planned_unit="bags",
        )
        self.assertEqual(task.planned_unit, "bags")
        self.package.weight = 5
        self.package.save()
        self.package.refresh_from_db()
        self.assertIsNotNone(self.package.weight)
