from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import Worker


@admin.register(Worker)
class WorkerAdmin(AuditTrackedModelAdmin):
    list_display = (
        "full_name",
        "employee_id",
        "organization",
        "department",
        "job_title",
        "employment_type",
        "status",
        "is_active",
    )
    list_filter = ("organization", "department", "employment_type", "status", "is_active")
    search_fields = ("first_name", "last_name", "employee_id", "job_title", "phone", "email")
    ordering = ("organization__name", "last_name", "first_name")
    readonly_fields = ("id", "created_at", "updated_at")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "id",
                    "organization",
                    "department",
                    "employee_id",
                    "first_name",
                    "last_name",
                    "job_title",
                )
            },
        ),
        (
            "Employment",
            {
                "fields": (
                    "employment_type",
                    "status",
                    "is_active",
                )
            },
        ),
        (
            "Contact",
            {
                "fields": (
                    "phone",
                    "email",
                    "notes",
                )
            },
        ),
        (
            "Timestamps",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )
