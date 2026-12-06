from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import (
    AttendanceRecord,
    EquipmentUsage,
    MaterialConsumption,
    SiteReport,
    SiteObservation,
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
        "worker",
        "work_package",
        "contractor_assignment",
        "role_title",
        "shift",
        "deployment_date",
    )
    list_filter = ("project", "deployment_date")
    search_fields = (
        "project__name",
        "user__username",
        "worker__first_name",
        "worker__last_name",
        "worker__employee_id",
        "work_package__name",
        "role_title",
        "shift",
    )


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
        "deployment__worker__first_name",
        "deployment__worker__last_name",
        "deployment__worker__employee_id",
        "report__project__name",
    )


@admin.register(EquipmentUsage)
class EquipmentUsageAdmin(AuditTrackedModelAdmin):
    list_display = (
        "project",
        "equipment_name",
        "equipment_identifier",
        "usage_date",
        "hours_used",
        "operator",
        "recorded_by",
    )
    list_filter = ("project", "usage_date")
    search_fields = (
        "project__name",
        "equipment_name",
        "equipment_identifier",
        "operator__username",
    )


@admin.register(MaterialConsumption)
class MaterialConsumptionAdmin(AuditTrackedModelAdmin):
    list_display = (
        "project",
        "material_name",
        "material_identifier",
        "consumption_date",
        "quantity",
        "unit",
        "work_package",
        "recorded_by",
    )
    list_filter = ("project", "consumption_date")
    search_fields = (
        "project__name",
        "material_name",
        "material_identifier",
        "work_package__name",
        "task__name",
    )

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.allocation_id is not None:
            fields.extend(
                field.name
                for field in MaterialConsumption._meta.fields
                if field.name not in fields
            )
        return fields

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.allocation_id is not None:
            return False
        return super().has_delete_permission(request, obj)


@admin.register(SiteObservation)
class SiteObservationAdmin(AuditTrackedModelAdmin):
    list_display = (
        "report",
        "category",
        "severity",
        "status",
        "title",
        "assigned_to",
        "due_date",
        "reported_by",
    )
    list_filter = ("category", "severity", "status")
    search_fields = (
        "title",
        "description",
        "report__project__name",
        "assigned_to__username",
        "reported_by__username",
    )
