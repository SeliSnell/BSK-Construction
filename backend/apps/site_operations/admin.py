from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import (
    AttendanceRecord,
    SiteReport,
    SiteReportActivity,
    WorkforceDeployment,
)


class SiteReportActivityInline(admin.TabularInline):
    model = SiteReportActivity
    extra = 0


@admin.register(SiteReport)
class SiteReportAdmin(AuditTrackedModelAdmin):
    list_display = (
        "project",
        "report_type",
        "report_date",
        "status",
        "submitted_by",
        "reviewed_by",
    )
    list_filter = ("project", "report_type", "status")
    search_fields = (
        "project__name",
        "project__code",
        "submitted_by__username",
        "weather",
    )
    inlines = (SiteReportActivityInline,)


@admin.register(WorkforceDeployment)
class WorkforceDeploymentAdmin(AuditTrackedModelAdmin):
    list_display = (
        "project",
        "user",
        "role_title",
        "shift",
        "deployment_date",
    )
    list_filter = ("project", "deployment_date")
    search_fields = ("project__name", "user__username", "role_title", "shift")


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(AuditTrackedModelAdmin):
    list_display = (
        "deployment",
        "report",
        "attendance_date",
        "status",
        "hours_worked",
        "recorded_by",
    )
    list_filter = ("status", "attendance_date")
    search_fields = (
        "deployment__user__username",
        "report__project__name",
    )
