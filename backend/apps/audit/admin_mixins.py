from django.contrib import admin

from .models import AuditAction
from .services import record_model_change


class AuditTrackedModelAdmin(admin.ModelAdmin):
    actions = None

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        action = AuditAction.UPDATE if change else AuditAction.CREATE
        record_model_change(
            actor=request.user,
            entity=obj,
            action=action,
            changed_fields=getattr(form, "changed_data", []),
        )

    def delete_model(self, request, obj):
        record_model_change(
            actor=request.user,
            entity=obj,
            action=AuditAction.DELETE,
        )
        super().delete_model(request, obj)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        for formset in formsets:
            for obj in getattr(formset, "new_objects", []):
                record_model_change(
                    actor=request.user,
                    entity=obj,
                    action=AuditAction.CREATE,
                )
            for obj, changed_fields in getattr(formset, "changed_objects", []):
                record_model_change(
                    actor=request.user,
                    entity=obj,
                    action=AuditAction.UPDATE,
                    changed_fields=changed_fields,
                )
            for obj in getattr(formset, "deleted_objects", []):
                record_model_change(
                    actor=request.user,
                    entity=obj,
                    action=AuditAction.DELETE,
                )
