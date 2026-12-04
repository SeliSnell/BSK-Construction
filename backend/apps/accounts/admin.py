from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import AccessPermission, Role, RoleAssignment


@admin.register(AccessPermission)
class AccessPermissionAdmin(AuditTrackedModelAdmin):
    list_display = ("code", "module", "description")
    list_filter = ("module",)
    search_fields = ("code", "description")


@admin.register(Role)
class RoleAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "is_system", "is_active", "created_at")
    list_filter = ("is_system", "is_active")
    search_fields = ("name", "code")
    filter_horizontal = ("permissions",)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_system:
            return False
        return super().has_delete_permission(request, obj)


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(AuditTrackedModelAdmin):
    list_display = ("user", "role", "organization", "project_id", "assigned_by")
    list_filter = ("role", "organization")
    exclude = ("project_id",)
    search_fields = (
        "user__username",
        "user__email",
        "role__name",
        "organization__name",
    )
    autocomplete_fields = ("user", "role", "organization", "assigned_by")
