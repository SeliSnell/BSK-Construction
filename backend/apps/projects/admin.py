from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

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


class DevelopmentPhaseInline(admin.TabularInline):
    model = DevelopmentPhase
    extra = 0
    fields = (
        "name",
        "code",
        "sequence",
        "start_date",
        "end_date",
        "status",
        "is_active",
    )


@admin.register(Development)
class DevelopmentAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "organization", "is_active", "created_at")
    list_filter = ("organization", "is_active")
    search_fields = ("name", "code", "location", "organization__name")
    inlines = (DevelopmentPhaseInline,)


@admin.register(DevelopmentPhase)
class DevelopmentPhaseAdmin(AuditTrackedModelAdmin):
    list_display = (
        "name",
        "code",
        "development",
        "sequence",
        "status",
        "is_active",
    )
    list_filter = ("development", "status", "is_active")
    search_fields = ("name", "code", "development__name")


@admin.register(ProjectCategory)
class ProjectCategoryAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "organization", "is_active", "created_at")
    list_filter = ("organization", "is_active")
    search_fields = ("name", "code", "organization__name")


@admin.register(Project)
class ProjectAdmin(AuditTrackedModelAdmin):
    list_display = (
        "name",
        "code",
        "organization",
        "development_phase",
        "status",
        "priority",
        "is_active",
    )
    list_filter = ("organization", "status", "priority", "is_active")
    search_fields = (
        "name",
        "code",
        "location",
        "organization__name",
        "development_phase__name",
    )


@admin.register(Site)
class SiteAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "project", "status", "updated_at")
    list_filter = ("status", "project__organization")
    search_fields = ("name", "code", "location", "project__name")


@admin.register(WorkPackage)
class WorkPackageAdmin(AuditTrackedModelAdmin):
    list_display = (
        "name",
        "code",
        "project",
        "parent",
        "sequence",
        "status",
        "is_active",
    )
    list_filter = ("project", "status", "is_active")
    search_fields = ("name", "code", "project__name")


@admin.register(Task)
class TaskAdmin(AuditTrackedModelAdmin):
    list_display = (
        "name",
        "code",
        "project",
        "work_package",
        "assigned_to",
        "status",
        "priority",
    )
    list_filter = ("project", "work_package", "status", "priority")
    search_fields = ("name", "code", "project__name", "work_package__name")


@admin.register(TaskDependency)
class TaskDependencyAdmin(AuditTrackedModelAdmin):
    list_display = ("predecessor", "successor", "dependency_type", "lag_days")
    list_filter = ("dependency_type",)


@admin.register(Milestone)
class MilestoneAdmin(AuditTrackedModelAdmin):
    list_display = (
        "name",
        "code",
        "project",
        "work_package",
        "target_date",
        "status",
        "is_active",
    )
    list_filter = ("project", "status", "is_active")
    search_fields = ("name", "code", "project__name", "work_package__name")


@admin.register(ProjectTeamMember)
class ProjectTeamMemberAdmin(AuditTrackedModelAdmin):
    list_display = ("project", "user", "role_title", "status", "start_date", "end_date")
    list_filter = ("project", "status")
    search_fields = ("project__name", "user__username", "role_title")


@admin.register(Contractor)
class ContractorAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "organization", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name", "code", "contact_name", "organization__name")


@admin.register(ProjectContractor)
class ProjectContractorAdmin(AuditTrackedModelAdmin):
    list_display = ("project", "contractor", "role_title", "status", "start_date", "end_date")
    list_filter = ("project", "status")
    search_fields = ("project__name", "contractor__name", "role_title")
