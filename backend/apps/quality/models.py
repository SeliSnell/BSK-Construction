import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.issues.models import Issue
from apps.projects.models import Project, Task, WorkPackage
from apps.site_operations.models import SiteObservation


class QualityInspection(models.Model):
    class InspectionType(models.TextChoices):
        QUALITY = "quality", "Quality"
        SAFETY = "safety", "Safety"

    class Outcome(models.TextChoices):
        PASS = "pass", "Pass"
        FAIL = "fail", "Fail"
        FOLLOW_UP = "follow_up", "Requires follow-up"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="quality_inspections",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_inspections",
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_inspections",
    )
    inspection_type = models.CharField(max_length=16, choices=InspectionType.choices)
    title = models.CharField(max_length=200)
    inspection_date = models.DateField()
    location = models.CharField(max_length=255, blank=True)
    scope = models.TextField(blank=True)
    findings = models.TextField()
    outcome = models.CharField(max_length=16, choices=Outcome.choices)
    inspected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="quality_inspections_performed",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-inspection_date", "-created_at")

    def __str__(self):
        return f"{self.project}: {self.title}"


class CorrectiveAction(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="corrective_actions",
    )
    issue = models.ForeignKey(
        Issue,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="corrective_actions",
    )
    quality_inspection = models.ForeignKey(
        QualityInspection,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="corrective_actions",
    )
    site_observation = models.ForeignKey(
        SiteObservation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="corrective_actions",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_corrective_actions",
    )
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    resolution_note = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_corrective_actions",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_corrective_actions",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("status", "due_date", "-created_at")
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(issue__isnull=False)
                    & Q(quality_inspection__isnull=True)
                    & Q(site_observation__isnull=True)
                )
                | (
                    Q(issue__isnull=True)
                    & Q(quality_inspection__isnull=False)
                    & Q(site_observation__isnull=True)
                )
                | (
                    Q(issue__isnull=True)
                    & Q(quality_inspection__isnull=True)
                    & Q(site_observation__isnull=False)
                ),
                name="corrective_action_exactly_one_source",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="resolved")
                    | (
                        Q(resolution_note__gt="")
                        & Q(resolved_at__isnull=False)
                    )
                ),
                name="resolved_corrective_action_has_resolution",
            ),
        ]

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

    def __str__(self):
        return f"{self.project}: {self.title}"
