import uuid

from django.db import models

from apps.projects.models import ProjectContractor


class Contract(models.Model):
    """
    Formal procurement contract document for a project-contractor assignment.

    A Contract records the official agreement: contract number, type, agreed
    value, dates, and status transitions from draft through to closed.
    One ProjectContractor assignment may have multiple contracts (e.g. original
    and variation orders), but each Contract belongs to exactly one assignment.
    """

    class ContractType(models.TextChoices):
        LUMP_SUM = "lump_sum", "Lump sum"
        UNIT_PRICE = "unit_price", "Unit price"
        COST_PLUS = "cost_plus", "Cost plus"
        TIME_AND_MATERIALS = "time_and_materials", "Time and materials"
        FRAMEWORK = "framework", "Framework"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        COMPLETED = "completed", "Completed"
        TERMINATED = "terminated", "Terminated"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(
        ProjectContractor,
        on_delete=models.PROTECT,
        related_name="contracts",
    )
    contract_number = models.CharField(
        max_length=100,
        help_text="Official contract reference number.",
    )
    contract_type = models.CharField(
        max_length=30,
        choices=ContractType.choices,
        default=ContractType.LUMP_SUM,
    )
    description = models.TextField(blank=True)
    value = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        help_text="Agreed contract value in GHS.",
    )
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "contract_number")
        constraints = [
            models.UniqueConstraint(
                fields=("assignment", "contract_number"),
                name="unique_contract_number_per_assignment",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(end_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(end_date__gte=models.F("start_date"))
                ),
                name="contract_end_not_before_start",
            ),
            models.CheckConstraint(
                condition=models.Q(value__gte=0),
                name="contract_value_not_negative",
            ),
        ]

    def __str__(self):
        return f"{self.contract_number} — {self.assignment}"

    @property
    def project(self):
        return self.assignment.project

    @property
    def contractor(self):
        return self.assignment.contractor


class ContractorProgressSubmission(models.Model):
    """
    Periodic progress submission from a contractor against a contract.

    Contractors submit their claimed percentage completion and a narrative
    description for a reporting period. Submissions move through draft →
    submitted → approved / returned states, mirroring the site report workflow.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        RETURNED = "returned", "Returned"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contract = models.ForeignKey(
        Contract,
        on_delete=models.CASCADE,
        related_name="progress_submissions",
    )
    period_start = models.DateField()
    period_end = models.DateField()
    completion_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text="Claimed completion percentage for this period (0–100).",
    )
    description = models.TextField(
        blank=True,
        help_text="Narrative description of work completed during the period.",
    )
    created_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        related_name="contractor_submissions_created",
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    submitted_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        related_name="contractor_submissions_submitted",
        null=True,
        blank=True,
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        "auth.User",
        on_delete=models.SET_NULL,
        related_name="contractor_submissions_reviewed",
        null=True,
        blank=True,
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewer_comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-period_end", "-period_start")
        constraints = [
            models.UniqueConstraint(
                fields=("contract", "period_start", "period_end"),
                name="unique_progress_submission_per_period",
            ),
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="submission_period_end_not_before_start",
            ),
            models.CheckConstraint(
                condition=models.Q(completion_percent__gte=0)
                & models.Q(completion_percent__lte=100),
                name="submission_completion_percent_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.contract.contract_number}: "
            f"{self.period_start} – {self.period_end} "
            f"({self.completion_percent}%)"
        )
