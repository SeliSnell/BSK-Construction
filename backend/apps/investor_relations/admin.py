from django.contrib import admin
from django import forms

from apps.audit.admin_mixins import AuditTrackedModelAdmin

from .models import (
    InvestorAudienceGroup,
    InvestorDocumentDisclosure,
    InvestorMilestoneDisclosure,
    InvestorRelationship,
    InvestorRelationshipGrant,
    InvestorUpdate,
    InvestorUpdateApproverAssignment,
    InvestorUpdateNotification,
)


class InvestorRelationshipGrantInlineForm(forms.ModelForm):
    class Meta:
        model = InvestorRelationshipGrant
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        if (
            cleaned_data.get("content_category")
            == InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES
            and cleaned_data.get("status")
            == InvestorRelationshipGrant.Status.ACTIVE
        ):
            raise forms.ValidationError(
                "Investor financial disclosure is disabled for this release."
            )
        return cleaned_data


class InvestorRelationshipGrantInline(admin.TabularInline):
    model = InvestorRelationshipGrant
    form = InvestorRelationshipGrantInlineForm
    extra = 0
    fields = (
        "content_category",
        "status",
        "effective_from",
        "effective_until",
        "granted_by",
        "revoked_by",
        "revoked_at",
    )
    readonly_fields = ("revoked_at",)


@admin.register(InvestorRelationship)
class InvestorRelationshipAdmin(AuditTrackedModelAdmin):
    list_display = (
        "name",
        "account_user",
        "account_organization",
        "relationship_type",
        "scope",
        "status",
        "effective_from",
        "effective_until",
    )
    list_filter = ("organization", "relationship_type", "scope", "status")
    search_fields = (
        "name",
        "account_user__username",
        "account_user__email",
        "account_organization__name",
        "property_reference",
    )
    inlines = (InvestorRelationshipGrantInline,)


@admin.register(InvestorAudienceGroup)
class InvestorAudienceGroupAdmin(AuditTrackedModelAdmin):
    list_display = ("name", "organization", "updated_at")
    list_filter = ("organization",)
    search_fields = ("name", "organization__name")
    filter_horizontal = ("relationships",)
    readonly_fields = ("created_by", "created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InvestorUpdateApproverAssignment)
class InvestorUpdateApproverAssignmentAdmin(AuditTrackedModelAdmin):
    list_display = ("user", "organization", "development", "project", "is_active")
    list_filter = ("organization", "development", "project", "is_active")
    search_fields = ("user__username", "organization__name")
    readonly_fields = ("assigned_by", "created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InvestorUpdate)
class InvestorUpdateAdmin(AuditTrackedModelAdmin):
    list_display = (
        "title",
        "organization",
        "project",
        "status",
        "revision_number",
        "author",
        "created_at",
    )
    list_filter = ("organization", "status", "development", "project")
    search_fields = ("title", "body")
    filter_horizontal = ("audience_relationships", "audience_groups")
    readonly_fields = (
        "organization",
        "development",
        "project",
        "title",
        "body",
        "author",
        "status",
        "revision_number",
        "revision_reason",
        "previous_revision",
        "audience_relationships",
        "audience_groups",
        "published_recipients",
        "submitted_at",
        "reviewed_by",
        "reviewed_at",
        "review_comment",
        "published_by",
        "published_at",
        "withdrawn_by",
        "withdrawn_at",
        "withdrawal_reason",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InvestorMilestoneDisclosure)
class InvestorMilestoneDisclosureAdmin(AuditTrackedModelAdmin):
    list_display = (
        "milestone",
        "status",
        "created_by",
        "approved_by",
        "approved_at",
        "withdrawn_at",
    )
    list_filter = ("status", "milestone__project__organization")
    search_fields = ("milestone__name", "milestone__project__name")
    readonly_fields = (
        "milestone",
        "status",
        "created_by",
        "approved_by",
        "approved_at",
        "approved_name",
        "approved_target_date",
        "approved_achieved_date",
        "approved_work_package_id",
        "withdrawn_by",
        "withdrawn_at",
        "withdrawal_reason",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InvestorDocumentDisclosure)
class InvestorDocumentDisclosureAdmin(AuditTrackedModelAdmin):
    list_display = (
        "document_version",
        "status",
        "created_by",
        "approved_by",
        "approved_at",
        "withdrawn_at",
    )
    list_filter = (
        "status",
        "document_version__document__project__organization",
    )
    search_fields = (
        "document_version__document__title",
        "document_version__file_name",
    )
    filter_horizontal = (
        "audience_relationships",
        "audience_groups",
        "published_recipients",
    )
    readonly_fields = (
        "document_version",
        "status",
        "audience_relationships",
        "audience_groups",
        "published_recipients",
        "created_by",
        "approved_by",
        "approved_at",
        "approved_title",
        "approved_description",
        "approved_category_name",
        "withdrawn_by",
        "withdrawn_at",
        "withdrawal_reason",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InvestorUpdateNotification)
class InvestorUpdateNotificationAdmin(AuditTrackedModelAdmin):
    list_display = (
        "recipient",
        "notification_type",
        "title",
        "relationship",
        "created_at",
        "read_at",
    )
    list_filter = ("notification_type", "created_at")
    search_fields = ("recipient__username", "title", "message")
    readonly_fields = (
        "recipient",
        "relationship",
        "update",
        "document_disclosure",
        "notification_type",
        "title",
        "message",
        "read_at",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
