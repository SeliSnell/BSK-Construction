"""
EVO-3-04 — Metric labeling tests.

Verifies that physical, schedule, and financial metrics are surfaced with
explicit labels and are kept structurally separate in API responses.

Covers:
  - Executive summary tasks block carries progress_metric_label and
    progress_metric_note describing the formula.
  - Executive summary finance block is structurally separate from tasks block.
  - project-status management report rows carry claimed_progress_percent,
    progress_metric_label, and schedule_condition.
  - progress_percent alias is still present in project-status rows (compat).
  - delay report task rows carry claimed_progress_percent and
    progress_metric_label.
  - Project progress API carries all three metric types with correct keys.
  - Schedule API carries schedule_condition at the top level.
"""

import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.finance.models import ProjectBudget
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

User = get_user_model()


class MetricLabelTestBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="label-pm",
            password="Strong-Password-2026!",
        )
        self.org = Organization.objects.create(name="Label Org", code="label-org")
        self.role = Role.objects.create(code="label-all-role", name="Label All")
        for code in (
            "projects-view", "projects-manage",
            "planning-view", "planning-manage",
            "reports-view",
            "finance-view",
            "site-reports-review",
        ):
            self.role.permissions.add(AccessPermission.objects.get(code=code))
        RoleAssignment.objects.create(
            user=self.user, role=self.role, organization=self.org,
        )
        dev = Development.objects.create(organization=self.org, name="Dev", code="dev")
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
            name="Label Road",
            code="label-road",
            start_date=datetime.date(2027, 1, 1),
            planned_completion_date=datetime.date(2027, 12, 31),
            status=Project.Status.IN_PROGRESS,
        )
        self.package = WorkPackage.objects.create(
            project=self.project, name="Earthworks", code="earthworks", sequence=1,
        )
        self.task = Task.objects.create(
            project=self.project, work_package=self.package,
            name="Clear road", code="clear-road", sequence=1,
            progress_percent=60, status=Task.Status.IN_PROGRESS,
        )
        ProjectBudget.objects.create(
            project=self.project,
            original_amount="500000.00",
            current_amount="500000.00",
            status=ProjectBudget.Status.APPROVED,
            created_by=self.user,
        )
        self.client.force_authenticate(self.user)


# ---------------------------------------------------------------------------
# Executive summary metric labeling
# ---------------------------------------------------------------------------

class ExecutiveSummaryLabelTests(MetricLabelTestBase):

    def test_tasks_block_includes_progress_metric_label(self):
        response = self.client.get(
            f"/api/reports/executive-summary/?organization={self.org.pk}",
        )
        self.assertEqual(response.status_code, 200)
        tasks = response.data["data"]["tasks"]
        self.assertIsNotNone(tasks)
        self.assertIn("progress_metric_label", tasks)
        self.assertIn("Claimed", tasks["progress_metric_label"])

    def test_tasks_block_includes_progress_metric_note(self):
        response = self.client.get(
            f"/api/reports/executive-summary/?organization={self.org.pk}",
        )
        self.assertEqual(response.status_code, 200)
        tasks = response.data["data"]["tasks"]
        self.assertIn("progress_metric_note", tasks)
        self.assertIn("unweighted", tasks["progress_metric_note"].lower())
        self.assertIn("manually entered", tasks["progress_metric_note"].lower())

    def test_finance_block_is_structurally_separate_from_tasks(self):
        response = self.client.get(
            f"/api/reports/executive-summary/?organization={self.org.pk}",
        )
        self.assertEqual(response.status_code, 200)
        data = response.data["data"]
        # Finance and tasks are distinct top-level keys — not merged
        self.assertIn("tasks", data)
        self.assertIn("finance", data)
        # Finance block must NOT contain task-progress keys
        if data["finance"]:
            self.assertNotIn("progress_percent", data["finance"])
            self.assertNotIn("overall_progress_percent", data["finance"])
        # Tasks block must NOT contain finance keys
        if data["tasks"]:
            self.assertNotIn("approved_budget", data["tasks"])
            self.assertNotIn("total_expenditure", data["tasks"])

    def test_overall_progress_percent_still_present_for_compat(self):
        response = self.client.get(
            f"/api/reports/executive-summary/?organization={self.org.pk}",
        )
        self.assertEqual(response.status_code, 200)
        tasks = response.data["data"]["tasks"]
        self.assertIn("overall_progress_percent", tasks)
        self.assertEqual(tasks["overall_progress_percent"], 60.0)


# ---------------------------------------------------------------------------
# project-status report metric labeling
# ---------------------------------------------------------------------------

class ProjectStatusReportLabelTests(MetricLabelTestBase):

    def test_rows_include_claimed_progress_and_schedule_condition(self):
        response = self.client.get(
            f"/api/reports/project-status/?organization={self.org.pk}",
        )
        self.assertEqual(response.status_code, 200)
        rows = response.data["data"]["rows"]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertIn("claimed_progress_percent", row)
        self.assertIn("progress_metric_label", row)
        self.assertIn("schedule_condition", row)
        self.assertIn(row["schedule_condition"], ("on_track", "at_risk", "delayed"))

    def test_progress_percent_alias_still_present(self):
        response = self.client.get(
            f"/api/reports/project-status/?organization={self.org.pk}",
        )
        self.assertEqual(response.status_code, 200)
        row = response.data["data"]["rows"][0]
        # Both the new name and the alias must be present
        self.assertIn("claimed_progress_percent", row)
        self.assertIn("progress_percent", row)
        self.assertEqual(row["claimed_progress_percent"], row["progress_percent"])

    def test_progress_metric_label_describes_formula(self):
        response = self.client.get(
            f"/api/reports/project-status/?organization={self.org.pk}",
        )
        row = response.data["data"]["rows"][0]
        label = row["progress_metric_label"]
        self.assertIsNotNone(label)
        self.assertIn("Claimed", label)
        self.assertIn("unweighted", label.lower())

    def test_schedule_condition_delayed_when_project_overdue(self):
        self.project.planned_completion_date = datetime.date(2026, 1, 1)
        self.project.start_date = None   # remove start_date so constraint passes
        self.project.save(update_fields=["planned_completion_date", "start_date"])
        response = self.client.get(
            f"/api/reports/project-status/?organization={self.org.pk}",
        )
        row = response.data["data"]["rows"][0]
        self.assertEqual(row["schedule_condition"], "delayed")

    def test_schedule_condition_on_track_when_no_overdue(self):
        self.project.planned_completion_date = datetime.date(2030, 1, 1)
        self.project.save(update_fields=["planned_completion_date"])
        response = self.client.get(
            f"/api/reports/project-status/?organization={self.org.pk}",
        )
        row = response.data["data"]["rows"][0]
        self.assertEqual(row["schedule_condition"], "on_track")


# ---------------------------------------------------------------------------
# delay report metric labeling
# ---------------------------------------------------------------------------

class DelayReportLabelTests(MetricLabelTestBase):

    def setUp(self):
        super().setUp()
        # Make the task overdue so it appears in the delay report
        self.task.planned_completion_date = datetime.date(2026, 1, 1)
        self.task.status = Task.Status.IN_PROGRESS
        self.task.save()

    def test_overdue_task_rows_carry_claimed_progress_and_label(self):
        response = self.client.get(
            f"/api/reports/delay/?organization={self.org.pk}",
        )
        self.assertEqual(response.status_code, 200)
        task_rows = [
            row for row in response.data["data"]["rows"]
            if row.get("record_type") == "task"
        ]
        self.assertTrue(task_rows, "Expected at least one task row in delay report")
        row = task_rows[0]
        self.assertIn("claimed_progress_percent", row)
        self.assertIn("progress_metric_label", row)
        self.assertIn("progress_percent", row)   # compat alias
        self.assertIn("manually entered", row["progress_metric_label"].lower())

    def test_delay_report_progress_values_match(self):
        response = self.client.get(
            f"/api/reports/delay/?organization={self.org.pk}",
        )
        task_rows = [
            row for row in response.data["data"]["rows"]
            if row.get("record_type") == "task"
        ]
        row = task_rows[0]
        self.assertEqual(row["claimed_progress_percent"], row["progress_percent"])
        self.assertEqual(row["claimed_progress_percent"], self.task.progress_percent)


# ---------------------------------------------------------------------------
# Project progress API metric separation
# ---------------------------------------------------------------------------

class ProjectProgressAPILabelTests(MetricLabelTestBase):

    def test_progress_api_has_all_three_metric_types(self):
        response = self.client.get(f"/api/projects/{self.project.pk}/progress/")
        self.assertEqual(response.status_code, 200)
        data = response.data["data"]
        # Physical (claimed)
        self.assertIn("claimed_progress_percent", data)
        self.assertIn("progress_percent", data)       # compat
        # Schedule
        self.assertIn("schedule_condition", data)
        self.assertIn(data["schedule_condition"], ("on_track", "at_risk", "delayed"))
        # Financial is a separate domain — must NOT appear in the progress block
        self.assertNotIn("approved_budget", data)
        self.assertNotIn("total_expenditure", data)

    def test_progress_api_weighted_vs_claimed_are_distinct_keys(self):
        response = self.client.get(f"/api/projects/{self.project.pk}/progress/")
        data = response.data["data"]
        # Weighted is null when no weights configured
        self.assertIsNone(data["weighted_progress_percent"])
        # Claimed is the unweighted average
        self.assertEqual(data["claimed_progress_percent"], 60)
        # They should not collide
        self.assertIn("weights_configured", data)
        self.assertFalse(data["weights_configured"])

    def test_schedule_api_carries_schedule_condition(self):
        response = self.client.get(f"/api/projects/{self.project.pk}/schedule/")
        self.assertEqual(response.status_code, 200)
        data = response.data["data"]
        self.assertIn("schedule_condition", data)
        # Schedule condition must NOT be confused with physical progress percent
        self.assertNotIn("progress_percent", data)
        self.assertNotIn("claimed_progress_percent", data)
