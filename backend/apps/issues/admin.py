from django.contrib import admin

from .models import Issue, Risk


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "category", "priority", "severity", "status", "assigned_to", "due_date")
    list_filter = ("category", "priority", "severity", "status", "project__organization")
    search_fields = ("title", "description", "project__name")
    readonly_fields = ("reported_by", "resolved_by", "resolved_at", "escalated_at", "created_at", "updated_at")


@admin.register(Risk)
class RiskAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "category", "likelihood", "impact", "risk_level", "status", "assigned_to", "due_date")
    list_filter = ("category", "status", "project__organization")
    search_fields = ("title", "description", "project__name")
    readonly_fields = ("reported_by", "resolved_by", "resolved_at", "escalated_at", "created_at", "updated_at")
