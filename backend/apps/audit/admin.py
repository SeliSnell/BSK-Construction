from django.contrib import admin

from .models import AuditLog
from .permissions import filter_audit_logs_for_user, user_can_view_audit


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "actor_identifier",
        "action",
        "entity_type",
        "entity_id",
        "organization_id",
        "project_id",
        "summary",
    )
    list_filter = ("action", "entity_type", "created_at")
    search_fields = ("actor_identifier", "entity_type", "entity_id", "summary")
    readonly_fields = (
        "id",
        "created_at",
        "actor",
        "actor_identifier",
        "action",
        "entity_type",
        "entity_id",
        "organization_id",
        "project_id",
        "summary",
        "metadata",
    )
    fields = readonly_fields
    actions = None

    def get_queryset(self, request):
        return filter_audit_logs_for_user(
            super().get_queryset(request),
            request.user,
        )

    def has_module_permission(self, request):
        return user_can_view_audit(request.user)

    def has_view_permission(self, request, obj=None):
        if obj is None:
            return user_can_view_audit(request.user)
        return self.get_queryset(request).filter(pk=obj.pk).exists()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
