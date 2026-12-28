from rest_framework import serializers

from django.contrib.auth import get_user_model

from apps.accounts.models import RoleAssignment
from apps.organizations.models import Organization

from .models import (
    Development,
    DevelopmentPhase,
    Contractor,
    Milestone,
    ProjectContractor,
    ProjectTeamMember,
    Project,
    ProjectCategory,
    Site,
    Task,
    TaskDependency,
    WorkPackage,
)


class DevelopmentSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )
    phase_count = serializers.SerializerMethodField()

    class Meta:
        model = Development
        fields = (
            "id",
            "organization",
            "name",
            "code",
            "description",
            "location",
            "is_active",
            "phase_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "phase_count", "created_at", "updated_at")

    def get_phase_count(self, development):
        return development.phases.count()


class DevelopmentPhaseSerializer(serializers.ModelSerializer):
    development = serializers.PrimaryKeyRelatedField(
        queryset=Development.objects.filter(is_active=True),
    )

    class Meta:
        model = DevelopmentPhase
        fields = (
            "id",
            "development",
            "name",
            "code",
            "description",
            "sequence",
            "start_date",
            "end_date",
            "status",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        start_date = attrs.get(
            "start_date",
            getattr(self.instance, "start_date", None),
        )
        end_date = attrs.get(
            "end_date",
            getattr(self.instance, "end_date", None),
        )
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                {"end_date": "End date cannot be before start date."}
            )
        return attrs


class ProjectCategorySerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )

    class Meta:
        model = ProjectCategory
        fields = (
            "id",
            "organization",
            "name",
            "code",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class SiteSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )

    class Meta:
        model = Site
        fields = (
            "id",
            "project",
            "name",
            "code",
            "description",
            "location",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "A site's project cannot be changed."}
            )
        return attrs


class ProjectSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )
    development_phase = serializers.PrimaryKeyRelatedField(
        queryset=DevelopmentPhase.objects.filter(is_active=True),
    )
    category = serializers.PrimaryKeyRelatedField(
        queryset=ProjectCategory.objects.filter(is_active=True),
    )
    project_manager = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = Project
        fields = (
            "id",
            "organization",
            "development_phase",
            "category",
            "name",
            "code",
            "description",
            "objectives",
            "location",
            "project_manager",
            "start_date",
            "planned_completion_date",
            "actual_completion_date",
            "status",
            "priority",
            "approved_budget",
            "completion_details",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        organization = attrs.get(
            "organization",
            getattr(self.instance, "organization", None),
        )
        development_phase = attrs.get(
            "development_phase",
            getattr(self.instance, "development_phase", None),
        )
        category = attrs.get(
            "category",
            getattr(self.instance, "category", None),
        )

        if organization is None or development_phase is None or category is None:
            return attrs

        relationship_errors = {}
        phase_organization_id = development_phase.development.organization_id
        if phase_organization_id != organization.pk:
            relationship_errors["development_phase"] = (
                "Development phase must belong to the selected organization."
            )
        if category.organization_id != organization.pk:
            relationship_errors["category"] = (
                "Project category must belong to the selected organization."
            )
        if relationship_errors:
            raise serializers.ValidationError(relationship_errors)

        project_manager = attrs.get(
            "project_manager",
            getattr(self.instance, "project_manager", None),
        )
        if project_manager is not None:
            has_organization_assignment = RoleAssignment.objects.filter(
                user=project_manager,
                organization=organization,
                organization__is_active=True,
                role__is_active=True,
            ).exists()
            if not has_organization_assignment:
                raise serializers.ValidationError(
                    {
                        "project_manager":
                            "Project manager must have an active role assignment "
                            "in the selected organization."
                    }
                )

        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))
        planned_completion = attrs.get(
            "planned_completion_date",
            getattr(self.instance, "planned_completion_date", None),
        )
        actual_completion = attrs.get(
            "actual_completion_date",
            getattr(self.instance, "actual_completion_date", None),
        )
        if (
            start_date
            and planned_completion
            and planned_completion < start_date
        ):
            raise serializers.ValidationError(
                {
                    "planned_completion_date":
                        "Planned completion cannot be before start date."
                }
            )
        if start_date and actual_completion and actual_completion < start_date:
            raise serializers.ValidationError(
                {
                    "actual_completion_date":
                        "Actual completion cannot be before start date."
                }
            )
        return attrs


class WorkPackageSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    parent = serializers.PrimaryKeyRelatedField(
        queryset=WorkPackage.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = WorkPackage
        fields = (
            "id",
            "project",
            "parent",
            "name",
            "code",
            "description",
            "sequence",
            "status",
            "start_date",
            "planned_completion_date",
            "approved_budget",
            "weight",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get(
            "project",
            getattr(self.instance, "project", None),
        )
        parent = attrs.get(
            "parent",
            getattr(self.instance, "parent", None),
        )
        if parent is not None:
            if parent.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"parent": "Parent work package must belong to the same project."}
                )
            if self.instance is not None and parent.pk == self.instance.pk:
                raise serializers.ValidationError(
                    {"parent": "A work package cannot be its own parent."}
                )

        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))
        planned_completion = attrs.get(
            "planned_completion_date",
            getattr(self.instance, "planned_completion_date", None),
        )
        if (
            start_date
            and planned_completion
            and planned_completion < start_date
        ):
            raise serializers.ValidationError(
                {
                    "planned_completion_date":
                        "Planned completion cannot be before start date."
                }
            )
        return attrs


class TaskSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    work_package = serializers.PrimaryKeyRelatedField(
        queryset=WorkPackage.objects.filter(is_active=True),
    )
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    assigned_to_name = serializers.SerializerMethodField()
    reviewed_progress_percent = serializers.SerializerMethodField(
        help_text=(
            "Percentage derived from PM-accepted site-report activity quantities "
            "against planned_quantity. Null when no accepted evidence exists or "
            "when the task has no planned_quantity."
        ),
    )

    class Meta:
        model = Task
        fields = (
            "id",
            "project",
            "work_package",
            "name",
            "code",
            "description",
            "sequence",
            "assigned_to",
            "assigned_to_name",
            "status",
            "priority",
            "start_date",
            "planned_completion_date",
            "actual_completion_date",
            # claimed progress (manually entered; formerly just 'progress_percent')
            "progress_percent",
            "progress_note",
            # measurable scope
            "planned_quantity",
            "planned_unit",
            # reviewed progress (read-only, derived from approved activities)
            "reviewed_progress_percent",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "assigned_to_name",
            "reviewed_progress_percent",
            "created_at",
            "updated_at",
        )

    def get_assigned_to_name(self, task):
        user = task.assigned_to
        if user is None:
            return None
        return f"{user.first_name} {user.last_name}".strip() or user.username

    def get_reviewed_progress_percent(self, task):
        from .progress import reviewed_progress_for_task
        return reviewed_progress_for_task(task)

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        if work_package is not None and work_package.project_id != getattr(project, "pk", None):
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the selected project."}
            )

        progress_percent = attrs.get(
            "progress_percent",
            getattr(self.instance, "progress_percent", 0),
        )
        if progress_percent < 0 or progress_percent > 100:
            raise serializers.ValidationError(
                {"progress_percent": "Progress must be between 0 and 100."}
            )

        planned_quantity = attrs.get(
            "planned_quantity",
            getattr(self.instance, "planned_quantity", None),
        )
        planned_unit = attrs.get(
            "planned_unit",
            getattr(self.instance, "planned_unit", ""),
        )
        if planned_quantity is not None and planned_quantity <= 0:
            raise serializers.ValidationError(
                {"planned_quantity": "Planned quantity must be greater than zero."}
            )
        if planned_quantity is not None and not planned_unit:
            raise serializers.ValidationError(
                {"planned_unit": "A unit is required when planned_quantity is set."}
            )

        assigned_to = attrs.get(
            "assigned_to",
            getattr(self.instance, "assigned_to", None),
        )
        if assigned_to is not None:
            has_assignment = RoleAssignment.objects.filter(
                user=assigned_to,
                organization=project.organization,
                organization__is_active=True,
                role__is_active=True,
            ).exists()
            if not has_assignment:
                raise serializers.ValidationError(
                    {
                        "assigned_to":
                            "Assigned user must have an active role assignment "
                            "in the project organization."
                    }
                )

        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))
        planned_completion = attrs.get(
            "planned_completion_date",
            getattr(self.instance, "planned_completion_date", None),
        )
        actual_completion = attrs.get(
            "actual_completion_date",
            getattr(self.instance, "actual_completion_date", None),
        )
        if start_date and planned_completion and planned_completion < start_date:
            raise serializers.ValidationError(
                {
                    "planned_completion_date":
                        "Planned completion cannot be before start date."
                }
            )
        if start_date and actual_completion and actual_completion < start_date:
            raise serializers.ValidationError(
                {
                    "actual_completion_date":
                        "Actual completion cannot be before start date."
                }
            )
        return attrs


class TaskDependencySerializer(serializers.ModelSerializer):
    predecessor = serializers.PrimaryKeyRelatedField(queryset=Task.objects.all())
    successor = serializers.PrimaryKeyRelatedField(queryset=Task.objects.all())

    class Meta:
        model = TaskDependency
        fields = (
            "id",
            "predecessor",
            "successor",
            "dependency_type",
            "lag_days",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def validate(self, attrs):
        predecessor = attrs.get(
            "predecessor",
            getattr(self.instance, "predecessor", None),
        )
        successor = attrs.get(
            "successor",
            getattr(self.instance, "successor", None),
        )
        if predecessor is None or successor is None:
            return attrs
        if predecessor.pk == successor.pk:
            raise serializers.ValidationError(
                {"successor": "A task cannot depend on itself."}
            )
        if predecessor.project_id != successor.project_id:
            raise serializers.ValidationError(
                {
                    "successor":
                        "Predecessor and successor must belong to the same project."
                }
            )
        return attrs


class MilestoneSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    work_package = serializers.PrimaryKeyRelatedField(
        queryset=WorkPackage.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = Milestone
        fields = (
            "id",
            "project",
            "work_package",
            "name",
            "code",
            "description",
            "target_date",
            "achieved_date",
            "status",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        if (
            work_package is not None
            and work_package.project_id != getattr(project, "pk", None)
        ):
            raise serializers.ValidationError(
                {
                    "work_package":
                        "Work package must belong to the selected project."
                }
            )
        return attrs


class ProjectTeamMemberSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    user = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
    )

    class Meta:
        model = ProjectTeamMember
        fields = (
            "id",
            "project",
            "user",
            "role_title",
            "start_date",
            "end_date",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        user = attrs.get("user", getattr(self.instance, "user", None))
        if project is not None and user is not None:
            has_assignment = RoleAssignment.objects.filter(
                user=user,
                organization=project.organization,
                organization__is_active=True,
                role__is_active=True,
            ).exists()
            if not has_assignment:
                raise serializers.ValidationError(
                    {
                        "user":
                            "Team member must have an active role assignment "
                            "in the project organization."
                    }
                )

        start_date = attrs.get(
            "start_date",
            getattr(self.instance, "start_date", None),
        )
        end_date = attrs.get(
            "end_date",
            getattr(self.instance, "end_date", None),
        )
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                {"end_date": "End date cannot be before start date."}
            )
        return attrs


class ContractorSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )

    class Meta:
        model = Contractor
        fields = (
            "id",
            "organization",
            "name",
            "code",
            "description",
            "contact_name",
            "contact_phone",
            "contact_email",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class ProjectContractorSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    contractor = serializers.PrimaryKeyRelatedField(
        queryset=Contractor.objects.filter(is_active=True),
    )

    class Meta:
        model = ProjectContractor
        fields = (
            "id",
            "project",
            "contractor",
            "role_title",
            "scope_of_work",
            "start_date",
            "end_date",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        contractor = attrs.get(
            "contractor",
            getattr(self.instance, "contractor", None),
        )
        if (
            project is not None
            and contractor is not None
            and contractor.organization_id != project.organization_id
        ):
            raise serializers.ValidationError(
                {
                    "contractor":
                        "Contractor must belong to the selected project organization."
                }
            )
        start_date = attrs.get(
            "start_date",
            getattr(self.instance, "start_date", None),
        )
        end_date = attrs.get(
            "end_date",
            getattr(self.instance, "end_date", None),
        )
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError(
                {"end_date": "End date cannot be before start date."}
            )
        return attrs
