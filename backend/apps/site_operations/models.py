import uuid

from django.conf import settings
from django.db import models

from apps.projects.models import Project, Task, WorkPackage


class SiteReport(models.Model):
    class ReportType(models.TextChoices):
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"
        PERIODIC = "periodic", "Periodic"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        RETURNED = "returned", "Returned"
        APPROVED = "approved", "Approved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="site_reports",
    )
    report_type = models.CharField(
        max_length=20,
        choices=ReportType.choices,
        default=ReportType.DAILY,
    )
    report_date = models.DateField()
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    weather = models.CharField(max_length=100, blank=True)
    work_summary = models.TextField(blank=True)
    work_in_progress = models.TextField(blank=True)
    challenges = models.TextField(blank=True)
    delays = models.TextField(blank=True)
    safety_observations = models.TextField(blank=True)
    quality_observations = models.TextField(blank=True)
    supervisor_comment = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_site_reports",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_site_reports",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-report_date", "-created_at")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "report_type", "report_date"),
                name="unique_site_report_per_project_type_date",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(period_end__isnull=True)
                    | models.Q(period_start__isnull=True)
                    | models.Q(period_end__gte=models.F("period_start"))
                ),
                name="site_report_period_end_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.report_type} {self.report_date}"


class SiteReportActivity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report = models.ForeignKey(
        SiteReport,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="site_report_activities",
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="site_report_activities",
    )
    description = models.CharField(max_length=500)
    work_completed = models.TextField(blank=True)
    work_in_progress = models.TextField(blank=True)
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    unit = models.CharField(max_length=50, blank=True)
    sequence = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("report__report_date", "sequence", "created_at")
        constraints = [
            models.UniqueConstraint(
                fields=("report", "sequence"),
                name="unique_report_activity_sequence",
            ),
        ]

    def __str__(self):
        return f"{self.report}: {self.description}"


class WorkforceDeployment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="workforce_deployments",
    )
    report = models.ForeignKey(
        SiteReport,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workforce_deployments",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="workforce_deployments",
    )
    role_title = models.CharField(max_length=150, blank=True)
    shift = models.CharField(max_length=100, blank=True)
    deployment_date = models.DateField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-deployment_date", "role_title", "user__username")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "user", "deployment_date"),
                name="unique_workforce_deployment",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.user} {self.deployment_date}"


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"
        LATE = "late", "Late"
        HALF_DAY = "half_day", "Half day"
        EXCUSED = "excused", "Excused"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    deployment = models.ForeignKey(
        WorkforceDeployment,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    report = models.ForeignKey(
        SiteReport,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    attendance_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PRESENT,
    )
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    hours_worked = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_attendance",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-attendance_date", "deployment__user__username")
        constraints = [
            models.UniqueConstraint(
                fields=("deployment", "report", "attendance_date"),
                name="unique_attendance_per_deployment_report_date",
            ),
            models.CheckConstraint(
                condition=models.Q(hours_worked__gte=0),
                name="attendance_hours_not_negative",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(check_out__isnull=True)
                    | models.Q(check_in__isnull=True)
                    | models.Q(check_out__gte=models.F("check_in"))
                ),
                name="attendance_checkout_not_before_checkin",
            ),
        ]

    def __str__(self):
        return f"{self.deployment.user}: {self.attendance_date} {self.status}"
