from django.contrib import admin

from .models import Document, DocumentCategory


@admin.register(DocumentCategory)
class DocumentCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "code", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name", "code", "description")


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "project",
        "category",
        "latest_version",
        "created_by",
        "updated_at",
    )
    list_filter = ("category", "project__organization")
    search_fields = ("title", "description", "project__name")
    readonly_fields = ("created_by", "latest_version", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False
