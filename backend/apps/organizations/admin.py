from django.contrib import admin

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import Department, Organization


class DepartmentInline(admin.TabularInline):
    model = Department
    extra = 0


@admin.register(Organization)
class OrganizationAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    inlines = (DepartmentInline,)


@admin.register(Department)
class DepartmentAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "code", "organization", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name", "code", "organization__name")
