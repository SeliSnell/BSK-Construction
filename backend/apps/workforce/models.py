import uuid

from django.db import models

from apps.organizations.models import Department, Organization


class Worker(models.Model):
    """
    Represents an on-site worker or labourer.

    Workers are distinct from system Users: most workers will not have
    login accounts. This model captures labour records that can be linked
    to WorkforceDeployment records for site reporting.
    """

    class EmploymentType(models.TextChoices):
        PERMANENT = "permanent", "Permanent"
        CONTRACT = "contract", "Contract"
        CASUAL = "casual", "Casual"
        SUBCONTRACT = "subcontract", "Subcontract"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        SUSPENDED = "suspended", "Suspended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="workers",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workers",
    )
    employee_id = models.CharField(
        max_length=50,
        blank=True,
        help_text="Internal employee or worker ID. Must be unique within the organization if provided.",
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    job_title = models.CharField(max_length=150, blank=True)
    employment_type = models.CharField(
        max_length=20,
        choices=EmploymentType.choices,
        default=EmploymentType.CASUAL,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "last_name", "first_name")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "employee_id"),
                condition=models.Q(employee_id__gt=""),
                name="unique_employee_id_per_organization",
            ),
        ]

    def __str__(self):
        display = f"{self.first_name} {self.last_name}".strip()
        if self.employee_id:
            display = f"{display} ({self.employee_id})"
        return display

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()
