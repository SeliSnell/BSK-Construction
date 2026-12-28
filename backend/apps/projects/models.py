import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.organizations.models import Organization


class Development(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="developments",
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="unique_development_code_per_organization",
            ),
            models.UniqueConstraint(
                fields=("organization", "name"),
                name="unique_development_name_per_organization",
            ),
        ]

    def __str__(self):
        return f"{self.organization}: {self.name}"


class DevelopmentPhase(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        ACTIVE = "active", "Active"
        ON_HOLD = "on_hold", "On hold"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    development = models.ForeignKey(
        Development,
        on_delete=models.CASCADE,
        related_name="phases",
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    sequence = models.PositiveIntegerField(default=1)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNED,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("development__name", "sequence", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("development", "code"),
                name="unique_phase_code_per_development",
            ),
            models.UniqueConstraint(
                fields=("development", "name"),
                name="unique_phase_name_per_development",
            ),
            models.UniqueConstraint(
                fields=("development", "sequence"),
                name="unique_phase_sequence_per_development",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(start_date__isnull=True)
                    | models.Q(end_date__isnull=True)
                    | models.Q(end_date__gte=models.F("start_date"))
                ),
                name="phase_end_date_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.development}: {self.name}"


class ProjectCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="project_categories",
    )
    name = models.CharField(max_length=150)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="unique_project_category_code_per_org",
            ),
            models.UniqueConstraint(
                fields=("organization", "name"),
                name="unique_project_category_name_per_org",
            ),
        ]

    def __str__(self):
        return f"{self.organization}: {self.name}"


class Project(models.Model):
    class Status(models.TextChoices):
        PLANNING = "planning", "Planning"
        IN_PROGRESS = "in_progress", "In progress"
        ON_HOLD = "on_hold", "On hold"
        AT_RISK = "at_risk", "At risk"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="projects",
    )
    development_phase = models.ForeignKey(
        DevelopmentPhase,
        on_delete=models.PROTECT,
        related_name="projects",
    )
    category = models.ForeignKey(
        ProjectCategory,
        on_delete=models.PROTECT,
        related_name="projects",
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    objectives = models.TextField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    project_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_projects",
    )
    start_date = models.DateField(null=True, blank=True)
    planned_completion_date = models.DateField(null=True, blank=True)
    actual_completion_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNING,
    )
    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    approved_budget = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    completion_details = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="unique_project_code_per_organization",
            ),
            models.UniqueConstraint(
                fields=("organization", "name"),
                name="unique_project_name_per_organization",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(planned_completion_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(planned_completion_date__gte=models.F("start_date"))
                ),
                name="project_planned_completion_not_before_start",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(actual_completion_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(actual_completion_date__gte=models.F("start_date"))
                ),
                name="project_actual_completion_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.organization}: {self.name}"


class Site(models.Model):
    """A physical construction site or work area within one project."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="sites",
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project__name", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "code"),
                name="unique_site_code_per_project",
            ),
            models.UniqueConstraint(
                fields=("project", "name"),
                name="unique_site_name_per_project",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.name}"


class WorkPackage(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        IN_PROGRESS = "in_progress", "In progress"
        ON_HOLD = "on_hold", "On hold"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="work_packages",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        related_name="children",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    sequence = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNED,
    )
    start_date = models.DateField(null=True, blank=True)
    planned_completion_date = models.DateField(null=True, blank=True)
    approved_budget = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    weight = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=(
            "Optional contribution weight for weighted project-progress rollup. "
            "Weights are normalised across all packages in the project; they do not "
            "need to sum to any particular total. When any package has no weight the "
            "rollup falls back to an unweighted average."
        ),
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project__name", "sequence", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "code"),
                name="unique_work_package_code_per_project",
            ),
            models.UniqueConstraint(
                fields=("project", "name"),
                name="unique_work_package_name_per_project",
            ),
            models.UniqueConstraint(
                fields=("project", "sequence"),
                name="unique_work_package_sequence_per_project",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(planned_completion_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(planned_completion_date__gte=models.F("start_date"))
                ),
                name="work_package_completion_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.name}"


class Task(models.Model):
    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Not started"
        IN_PROGRESS = "in_progress", "In progress"
        BLOCKED = "blocked", "Blocked"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    sequence = models.PositiveIntegerField(default=1)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_project_tasks",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NOT_STARTED,
    )
    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    start_date = models.DateField(null=True, blank=True)
    planned_completion_date = models.DateField(null=True, blank=True)
    actual_completion_date = models.DateField(null=True, blank=True)
    progress_percent = models.PositiveSmallIntegerField(default=0)
    progress_note = models.TextField(blank=True)
    planned_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        null=True,
        blank=True,
        help_text=(
            "Optional measurable scope target (e.g. 200 for 200 metres of road). "
            "When set alongside planned_unit, reviewed progress can be derived from "
            "approved site-report activity quantities rather than a manually typed "
            "percentage."
        ),
    )
    planned_unit = models.CharField(
        max_length=50,
        blank=True,
        help_text="Unit matching planned_quantity (e.g. 'm', 'm³', 'bags', 'sections').",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project__name", "work_package__sequence", "sequence", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "code"),
                name="unique_task_code_per_project",
            ),
            models.UniqueConstraint(
                fields=("work_package", "name"),
                name="unique_task_name_per_work_package",
            ),
            models.UniqueConstraint(
                fields=("work_package", "sequence"),
                name="unique_task_sequence_per_work_package",
            ),
            models.CheckConstraint(
                condition=models.Q(progress_percent__lte=100),
                name="task_progress_percent_lte_100",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(planned_quantity__isnull=True)
                    | models.Q(planned_quantity__gt=0)
                ),
                name="task_planned_quantity_positive_when_set",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(planned_completion_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(planned_completion_date__gte=models.F("start_date"))
                ),
                name="task_planned_completion_not_before_start",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(actual_completion_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(actual_completion_date__gte=models.F("start_date"))
                ),
                name="task_actual_completion_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.name}"


class TaskDependency(models.Model):
    class DependencyType(models.TextChoices):
        FINISH_TO_START = "finish_to_start", "Finish to start"
        START_TO_START = "start_to_start", "Start to start"
        FINISH_TO_FINISH = "finish_to_finish", "Finish to finish"
        START_TO_FINISH = "start_to_finish", "Start to finish"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    predecessor = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="successor_dependencies",
    )
    successor = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="predecessor_dependencies",
    )
    dependency_type = models.CharField(
        max_length=20,
        choices=DependencyType.choices,
        default=DependencyType.FINISH_TO_START,
    )
    lag_days = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("predecessor__sequence", "successor__sequence")
        constraints = [
            models.UniqueConstraint(
                fields=("predecessor", "successor"),
                name="unique_task_dependency_pair",
            ),
            models.CheckConstraint(
                condition=~models.Q(predecessor=models.F("successor")),
                name="task_dependency_not_self",
            ),
        ]

    def __str__(self):
        return f"{self.predecessor} -> {self.successor}"


class Milestone(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        AT_RISK = "at_risk", "At risk"
        ACHIEVED = "achieved", "Achieved"
        MISSED = "missed", "Missed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="milestones",
    )
    work_package = models.ForeignKey(
        WorkPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="milestones",
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    target_date = models.DateField()
    achieved_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNED,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project__name", "target_date", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "code"),
                name="unique_milestone_code_per_project",
            ),
            models.UniqueConstraint(
                fields=("project", "name"),
                name="unique_milestone_name_per_project",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.name}"


class ProjectTeamMember(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PENDING = "pending", "Pending"
        ENDED = "ended", "Ended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="team_members",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_team_assignments",
    )
    role_title = models.CharField(max_length=150, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project__name", "status", "user__username")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "user"),
                name="unique_team_member_per_project",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(end_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(end_date__gte=models.F("start_date"))
                ),
                name="team_member_end_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.user}"


class Contractor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="contractors",
    )
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50)
    description = models.TextField(blank=True)
    contact_name = models.CharField(max_length=150, blank=True)
    contact_phone = models.CharField(max_length=50, blank=True)
    contact_email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="unique_contractor_code_per_org",
            ),
            models.UniqueConstraint(
                fields=("organization", "name"),
                name="unique_contractor_name_per_org",
            ),
        ]

    def __str__(self):
        return f"{self.organization}: {self.name}"


class ProjectContractor(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="contractor_assignments",
    )
    contractor = models.ForeignKey(
        Contractor,
        on_delete=models.PROTECT,
        related_name="project_assignments",
    )
    role_title = models.CharField(max_length=150, blank=True)
    scope_of_work = models.TextField(blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNED,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project__name", "contractor__name")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "contractor"),
                name="unique_contractor_per_project",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(end_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(end_date__gte=models.F("start_date"))
                ),
                name="contractor_assignment_end_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.project}: {self.contractor}"
