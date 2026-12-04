import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.organizations.models import Organization


class AccessPermission(models.Model):
    code = models.SlugField(max_length=100, unique=True)
    module = models.SlugField(max_length=50)
    description = models.CharField(max_length=255)

    class Meta:
        ordering = ("module", "code")

    def __str__(self):
        return self.code


class Role(models.Model):
    code = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    permissions = models.ManyToManyField(
        AccessPermission,
        related_name="roles",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class RoleAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    project_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Project UUID scope; a foreign key will be added with the project model.",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="role_assignments_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("organization__name", "role__name", "user__username")
        constraints = [
            models.UniqueConstraint(
                fields=("user", "role", "organization"),
                condition=Q(project_id__isnull=True),
                name="unique_organization_role_assignment",
            ),
            models.UniqueConstraint(
                fields=("user", "role", "organization", "project_id"),
                condition=Q(project_id__isnull=False),
                name="unique_project_role_assignment",
            ),
        ]

    def __str__(self):
        scope = self.organization.name
        if self.project_id:
            scope = f"{scope} / {self.project_id}"
        return f"{self.user} — {self.role} ({scope})"
