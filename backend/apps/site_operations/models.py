import uuid

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from apps.projects.models import Project, ProjectContractor, Site, Task, WorkPackage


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
    site = models.ForeignKey(
        Site,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reports",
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
                condition=models.Q(site__isnull=True),
                name="unique_unscoped_site_report_per_project_date",
            ),
            models.UniqueConstraint(
                fields=("project", "site", "report_type", "report_date"),
                condition=models.Q(site__isnull=False),
                name="unique_site_report_per_site_type_date",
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
    site = models.ForeignKey(
        "projects.Site",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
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
        null=True,
        blank=True,
        related_name="workforce_deployments",
    )
    worker = models.ForeignKey(
        "workforce.Worker",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="deployments",
        help_text="On-site worker without a system account. Set either user or worker, not both.",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workforce_deployments",
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workforce_deployments",
    )
    contractor_assignment = models.ForeignKey(
        ProjectContractor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workforce_deployments",
    )
    role_title = models.CharField(max_length=150, blank=True)
    shift = models.CharField(max_length=100, blank=True)
    deployment_date = models.DateField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-deployment_date", "role_title", "created_at")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "user", "deployment_date"),
                condition=models.Q(user__isnull=False, site__isnull=True),
                name="unique_unscoped_workforce_deployment",
            ),
            models.UniqueConstraint(
                fields=("project", "worker", "deployment_date"),
                condition=models.Q(worker__isnull=False, site__isnull=True),
                name="unique_unscoped_worker_deployment_per_project_date",
            ),
            models.UniqueConstraint(
                fields=("project", "site", "user", "deployment_date"),
                condition=models.Q(user__isnull=False, site__isnull=False),
                name="unique_site_workforce_deployment",
            ),
            models.UniqueConstraint(
                fields=("project", "site", "worker", "deployment_date"),
                condition=models.Q(worker__isnull=False, site__isnull=False),
                name="unique_site_worker_deployment_per_project_date",
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    models.Q(("user__isnull", True), ("worker__isnull", True))
                ),
                name="workforce_deployment_user_or_worker_required",
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    models.Q(("user__isnull", False), ("worker__isnull", False))
                ),
                name="workforce_deployment_single_assignee",
            ),
        ]

    @property
    def assignee_display(self):
        if self.worker_id:
            return str(self.worker)
        if self.user_id:
            return self.user.get_full_name() or self.user.get_username()
        return ""

    def __str__(self):
        return f"{self.project}: {self.assignee_display} {self.deployment_date}"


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
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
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
        ordering = ("-attendance_date", "created_at")
        constraints = [
            models.UniqueConstraint(
                fields=("deployment", "report", "attendance_date"),
                condition=models.Q(report__isnull=False),
                name="unique_attendance_per_deployment_report_date",
            ),
            models.UniqueConstraint(
                fields=("deployment", "attendance_date"),
                condition=models.Q(report__isnull=True),
                name="unique_standalone_attendance_per_deployment_date",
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
        return f"{self.deployment.assignee_display}: {self.attendance_date} {self.status}"


class EquipmentUsage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="equipment_usage_records",
    )
    report = models.ForeignKey(
        SiteReport,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment_usage_records",
    )
    equipment_name = models.CharField(max_length=150)
    equipment_identifier = models.CharField(max_length=100, blank=True)
    usage_date = models.DateField()
    hours_used = models.DecimalField(max_digits=7, decimal_places=2)
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment_usage_records",
    )
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_equipment_usage",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-usage_date", "equipment_name")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(hours_used__gte=0),
                name="equipment_usage_hours_not_negative",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.equipment_name} {self.usage_date}"


class EquipmentCustody(models.Model):
    """One issue-to-return custody event for a piece of project equipment."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="equipment_custody_records",
    )
    site = models.ForeignKey(
        Site,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="equipment_custody_records",
    )
    equipment_name = models.CharField(max_length=150)
    equipment_identifier = models.CharField(max_length=100, blank=True)
    issued_to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="equipment_custody_issues",
    )
    issued_to_worker = models.ForeignKey(
        "workforce.Worker",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="equipment_custody_issues",
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="equipment_custody_issued",
    )
    issued_at = models.DateTimeField(auto_now_add=True)
    condition_out = models.TextField(blank=True)
    issue_notes = models.TextField(blank=True)
    returned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="equipment_custody_returns",
    )
    returned_at = models.DateTimeField(null=True, blank=True)
    condition_in = models.TextField(blank=True)
    return_notes = models.TextField(blank=True)

    class Meta:
        ordering = ("-issued_at", "equipment_name")
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(issued_to_user__isnull=False, issued_to_worker__isnull=True)
                    | models.Q(issued_to_user__isnull=True, issued_to_worker__isnull=False)
                ),
                name="equipment_custody_exactly_one_recipient",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(returned_at__isnull=True, returned_by__isnull=True)
                    | models.Q(returned_at__isnull=False, returned_by__isnull=False)
                ),
                name="equipment_custody_return_actor_timestamp_together",
            ),
            models.UniqueConstraint(
                fields=("project", "equipment_identifier"),
                condition=(
                    models.Q(equipment_identifier__gt="", returned_at__isnull=True)
                ),
                name="unique_open_equipment_custody_identifier_per_project",
            ),
        ]

    @property
    def custodian_display(self):
        if self.issued_to_worker_id:
            return str(self.issued_to_worker)
        if self.issued_to_user_id:
            return self.issued_to_user.get_full_name() or self.issued_to_user.get_username()
        return ""

    @property
    def is_returned(self):
        return self.returned_at is not None

    def __str__(self):
        status = "returned" if self.is_returned else "issued"
        return f"{self.equipment_name} to {self.custodian_display} ({status})"


class MaterialConsumption(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="material_consumption_records",
    )
    site = models.ForeignKey(
        "projects.Site",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="material_consumption_records",
    )
    report = models.ForeignKey(
        SiteReport,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_consumption_records",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_consumption_records",
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_consumption_records",
    )
    allocation = models.ForeignKey(
        "inventory.MaterialAllocation", on_delete=models.PROTECT, null=True, blank=True,
        related_name="consumption_records",
    )
    stock_movement = models.OneToOneField(
        "inventory.StockMovement", on_delete=models.PROTECT, null=True, blank=True,
        related_name="material_consumption_record",
    )
    material_name = models.CharField(max_length=150)
    material_identifier = models.CharField(max_length=100, blank=True)
    consumption_date = models.DateField()
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=50)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_material_consumption",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-consumption_date", "material_name")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="material_consumption_quantity_positive",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.material_name} {self.consumption_date}"


class SiteReportAttachment(models.Model):
    class Kind(models.TextChoices):
        PHOTO = "photo", "Photograph"
        DOCUMENT = "document", "Supporting document"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report = models.ForeignKey(
        SiteReport,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    file_name = models.CharField(max_length=255)
    file_extension = models.CharField(max_length=10)
    file_size = models.PositiveBigIntegerField()
    storage_name = models.CharField(max_length=255, unique=True)
    description = models.CharField(max_length=500, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="site_report_attachments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.report}: {self.file_name}"


class SiteObservation(models.Model):
    class Category(models.TextChoices):
        QUALITY = "quality", "Quality"
        SAFETY = "safety", "Safety"
        ISSUE = "issue", "Site issue"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report = models.ForeignKey(
        SiteReport,
        on_delete=models.CASCADE,
        related_name="observations",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="site_observations",
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="site_observations",
    )
    category = models.CharField(max_length=20, choices=Category.choices)
    severity = models.CharField(
        max_length=20,
        choices=Severity.choices,
        default=Severity.MEDIUM,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=255, blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_site_observations",
    )
    due_date = models.DateField(null=True, blank=True)
    resolution = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_site_observations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="resolved")
                    | models.Q(resolved_at__isnull=False)
                ),
                name="resolved_site_observation_has_timestamp",
            ),
        ]

    def __str__(self):
        return f"{self.report}: {self.title}"

    def save(self, *args, **kwargs):
        if self.status == self.Status.RESOLVED:
            if self.resolved_at is None:
                self.resolved_at = timezone.now()
        else:
            self.resolved_at = None
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"resolved_at"}
        super().save(*args, **kwargs)


@receiver(post_delete, sender=SiteReportAttachment)
def remove_site_report_attachment_file(sender, instance, **kwargs):
    from django.db import transaction

    transaction.on_commit(
        lambda: default_storage.delete(instance.storage_name)
    )
