from django.contrib import admin

from .models import CorrectiveAction, QualityInspection


@admin.register(QualityInspection)
class QualityInspectionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "project",
        "inspection_type",
        "inspection_date",
        "outcome",
        "inspected_by",
    )
    list_filter = ("inspection_type", "outcome", "inspection_date")
    search_fields = ("title", "scope", "findings", "project__name")
    readonly_fields = ("inspected_by", "created_at", "updated_at")


@admin.register(CorrectiveAction)
class CorrectiveActionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "project",
        "status",
        "assigned_to",
        "due_date",
        "reported_by",
    )
    list_filter = ("status", "due_date")
    search_fields = ("title", "description", "resolution_note", "project__name")
    readonly_fields = (
        "reported_by",
        "resolved_by",
        "resolved_at",
        "created_at",
        "updated_at",
    )
