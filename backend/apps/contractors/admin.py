from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import Contract, ContractorProgressSubmission


class ContractorProgressSubmissionInline(admin.TabularInline):
    model = ContractorProgressSubmission
    extra = 0
    fields = (
        "period_start",
        "period_end",
        "completion_percent",
        "status",
        "submitted_by",
        "submitted_at",
    )
    readonly_fields = ("submitted_by", "submitted_at", "reviewed_by", "reviewed_at")


@admin.register(Contract)
class ContractAdmin(AuditTrackedModelAdmin):
    list_display = (
        "contract_number",
        "assignment",
        "contract_type",
        "value",
        "start_date",
        "end_date",
        "status",
    )
    list_filter = ("contract_type", "status", "assignment__project__organization")
    search_fields = (
        "contract_number",
        "description",
        "assignment__project__name",
        "assignment__contractor__name",
    )
    ordering = ("-created_at",)
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = (ContractorProgressSubmissionInline,)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "id",
                    "assignment",
                    "contract_number",
                    "contract_type",
                    "description",
                )
            },
        ),
        (
            "Value and Dates",
            {
                "fields": (
                    "value",
                    "start_date",
                    "end_date",
                    "status",
                    "notes",
                )
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at"),
                "classes": ("collapse",),
            },
        ),
    )


@admin.register(ContractorProgressSubmission)
class ContractorProgressSubmissionAdmin(AuditTrackedModelAdmin):
    list_display = (
        "contract",
        "period_start",
        "period_end",
        "completion_percent",
        "status",
        "submitted_by",
        "reviewed_by",
    )
    list_filter = ("status", "contract__assignment__project__organization")
    search_fields = (
        "contract__contract_number",
        "contract__assignment__project__name",
        "contract__assignment__contractor__name",
        "description",
    )
    ordering = ("-period_end",)
    readonly_fields = (
        "id",
        "submitted_by",
        "submitted_at",
        "reviewed_by",
        "reviewed_at",
        "created_at",
        "updated_at",
    )
