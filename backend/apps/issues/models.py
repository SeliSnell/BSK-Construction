import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.projects.models import Project


class Issue(models.Model):
    class Category(models.TextChoices):
        SAFETY = "safety", "Safety"
        QUALITY = "quality", "Quality"
        SCHEDULE = "schedule", "Schedule"
        COST = "cost", "Cost"
        PROCUREMENT = "procurement", "Procurement"
        ENVIRONMENTAL = "environmental", "Environmental"
        STAKEHOLDER = "stakeholder", "Stakeholder"
        TECHNICAL = "technical", "Technical"
        OTHER = "other", "Other"

    class Rating(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="registered_issues",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=24, choices=Category.choices)
    priority = models.CharField(
        max_length=16,
        choices=Rating.choices,
        default=Rating.MEDIUM,
    )
    severity = models.CharField(
        max_length=16,
        choices=Rating.choices,
        default=Rating.MEDIUM,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_registered_issues",
    )
    due_date = models.DateField(null=True, blank=True)
    resolution_note = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_registered_issues",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    escalated_at = models.DateTimeField(null=True, blank=True)
    escalation_note = models.TextField(blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_registered_issues",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("status", "due_date", "-created_at")
        constraints = [
            models.CheckConstraint(
                condition=(
                    ~Q(status__in=("resolved", "closed"))
                    | (Q(resolution_note__gt="") & Q(resolved_at__isnull=False))
                ),
                name="registered_issue_resolution_required",
            ),
            models.CheckConstraint(
                condition=Q(escalated_at__isnull=True) | Q(escalation_note__gt=""),
                name="registered_issue_escalation_note_required",
            ),
        ]

    @property
    def is_escalated(self):
        return self.escalated_at is not None

    def save(self, *args, **kwargs):
        if self.status in (self.Status.RESOLVED, self.Status.CLOSED):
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


class Risk(models.Model):
    class Category(models.TextChoices):
        SAFETY = "safety", "Safety"
        QUALITY = "quality", "Quality"
        SCHEDULE = "schedule", "Schedule"
        COST = "cost", "Cost"
        PROCUREMENT = "procurement", "Procurement"
        ENVIRONMENTAL = "environmental", "Environmental"
        STAKEHOLDER = "stakeholder", "Stakeholder"
        TECHNICAL = "technical", "Technical"
        EXTERNAL = "external", "External"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        IDENTIFIED = "identified", "Identified"
        MONITORING = "monitoring", "Monitoring"
        OCCURRED = "occurred", "Occurred"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="registered_risks",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=24, choices=Category.choices)
    likelihood = models.PositiveSmallIntegerField(
        default=3,
        validators=(MinValueValidator(1), MaxValueValidator(5)),
    )
    impact = models.PositiveSmallIntegerField(
        default=3,
        validators=(MinValueValidator(1), MaxValueValidator(5)),
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.IDENTIFIED,
    )
    mitigation_plan = models.TextField(blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_registered_risks",
    )
    due_date = models.DateField(null=True, blank=True)
    resolution_note = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_registered_risks",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    escalated_at = models.DateTimeField(null=True, blank=True)
    escalation_note = models.TextField(blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_registered_risks",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("status", "-likelihood", "-impact", "due_date", "-created_at")
        constraints = [
            models.CheckConstraint(
                condition=Q(likelihood__gte=1) & Q(likelihood__lte=5),
                name="registered_risk_likelihood_range",
            ),
            models.CheckConstraint(
                condition=Q(impact__gte=1) & Q(impact__lte=5),
                name="registered_risk_impact_range",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="closed")
                    | (Q(resolution_note__gt="") & Q(resolved_at__isnull=False))
                ),
                name="registered_risk_resolution_required",
            ),
            models.CheckConstraint(
                condition=Q(escalated_at__isnull=True) | Q(escalation_note__gt=""),
                name="registered_risk_escalation_note_required",
            ),
        ]

    @property
    def risk_score(self):
        return self.likelihood * self.impact

    @property
    def risk_level(self):
        score = self.risk_score
        if score >= 17:
            return "critical"
        if score >= 10:
            return "high"
        if score >= 5:
            return "medium"
        return "low"

    @property
    def is_escalated(self):
        return self.escalated_at is not None

    def save(self, *args, **kwargs):
        if self.status == self.Status.CLOSED:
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
