from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import (
    AttendanceRecord,
    EquipmentCustody,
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
        "site",
        "report_type",
        "report_date",
        "status",
        "submitted_by",
        "reviewed_by",
    )
    list_filter = ("project", "site", "report_type", "status")
    search_fields = (
        "project__name",
        "project__code",
        "site__name",
        "site__code",
        "submitted_by__username",
        "weather",
    )
    inlines = (SiteReportActivityInline,)


@admin.register(WorkforceDeployment)
class WorkforceDeploymentAdmin(AuditTrackedModelAdmin):
    list_display = (
        "project",
        "site",
        "user",
        "worker",
        "work_package",
        "contractor_assignment",
        "role_title",
        "shift",
        "deployment_date",
    )
    list_filter = ("project", "site", "deployment_date")
    search_fields = (
        "project__name",
        "site__name",
        "site__code",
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
    list_filter = ("deployment__site", "status", "attendance_date")
    search_fields = (
        "deployment__user__username",
        "deployment__worker__first_name",
        "deployment__worker__last_name",
        "deployment__worker__employee_id",
        "report__project__name",
        "deployment__site__name",
        "deployment__site__code",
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


@admin.register(EquipmentCustody)
class EquipmentCustodyAdmin(admin.ModelAdmin):
    list_display = (
        "equipment_name",
        "equipment_identifier",
        "project",
        "site",
        "custodian_display",
        "issued_at",
        "is_returned",
        "returned_at",
    )
    list_filter = ("project", "site", "returned_at")
    search_fields = (
        "project__name",
        "site__name",
        "site__code",
        "equipment_name",
        "equipment_identifier",
        "issued_to_user__username",
        "issued_to_worker__first_name",
        "issued_to_worker__last_name",
    )
    readonly_fields = tuple(field.name for field in EquipmentCustody._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MaterialConsumption)
class MaterialConsumptionAdmin(AuditTrackedModelAdmin):
    list_display = (
        "project",
        "site",
        "material_name",
        "material_identifier",
        "consumption_date",
        "quantity",
        "unit",
        "work_package",
        "recorded_by",
    )
    list_filter = ("project", "site", "consumption_date")
    search_fields = (
        "project__name",
        "site__name",
        "site__code",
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
