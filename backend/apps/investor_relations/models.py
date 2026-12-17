import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.organizations.models import Organization
from apps.projects.models import Development, Project


class InvestorRelationship(models.Model):
    class RelationshipType(models.TextChoices):
        DEVELOPMENT_LEVEL = "development_level", "Development-level relationship"
        PROJECT_FINANCIER = "project_financier", "Project financier"
        PROPERTY_INTEREST = "property_interest", "Property/plot interest"
        DEVELOPMENT_PARTNER = "development_partner", "Development partner"

    class Scope(models.TextChoices):
        DEVELOPMENT = "development", "Development"
        PROJECT = "project", "Project"
        PROPERTY = "property", "Property/plot"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="investor_relationships",
        help_text="The BSK organization administering the relationship.",
    )
    account_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="investor_relationships",
    )
    account_organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="organization_investor_relationships",
        null=True,
        blank=True,
        help_text="Optional organization represented by the account.",
    )
    name = models.CharField(max_length=200)
    relationship_type = models.CharField(
        max_length=30,
        choices=RelationshipType.choices,
    )
    scope = models.CharField(max_length=20, choices=Scope.choices)
    development = models.ForeignKey(
        Development,
        on_delete=models.PROTECT,
        related_name="investor_relationships",
        null=True,
        blank=True,
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="investor_relationships",
        null=True,
        blank=True,
    )
    property_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Neutral property/plot reference until a property model is available.",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    effective_from = models.DateField(default=timezone.localdate)
    effective_until = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_investor_relationships",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_investor_relationships",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "name")
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True)
                    | models.Q(effective_until__gte=models.F("effective_from"))
                ),
                name="investor_relationship_effective_range",
            ),
        ]

    def clean(self):
        super().clean()
        if self.scope == self.Scope.DEVELOPMENT:
            if self.development_id is None:
                raise ValidationError({"development": "A development scope requires a development."})
            if self.project_id is not None or self.property_reference:
                raise ValidationError({"scope": "Development scope cannot include project or property targets."})
            if self.development.organization_id != self.organization_id:
                raise ValidationError({"development": "The development must belong to the administering organization."})
        elif self.scope == self.Scope.PROJECT:
            if self.project_id is None:
                raise ValidationError({"project": "A project scope requires a project."})
            if self.development_id is not None or self.property_reference:
                raise ValidationError({"scope": "Project scope cannot include development or property targets."})
            if self.project.organization_id != self.organization_id:
                raise ValidationError({"project": "The project must belong to the administering organization."})
        elif self.scope == self.Scope.PROPERTY:
            if not self.property_reference.strip():
                raise ValidationError({"property_reference": "A property/plot scope requires a neutral reference."})
            if self.development_id is not None or self.project_id is not None:
                raise ValidationError({"scope": "Property scope cannot include development or project targets."})
        if self.account_organization_id == self.organization_id:
            raise ValidationError({"account_organization": "The represented organization must not be the administering BSK organization."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def is_active_now(self, on_date=None):
        if self.status != self.Status.ACTIVE:
            return False
        today = on_date or timezone.localdate()
        return self.effective_from <= today and (
            self.effective_until is None or today <= self.effective_until
        )

    def __str__(self):
        return f"{self.name} — {self.account_user}"


class InvestorRelationshipGrant(models.Model):
    class ContentCategory(models.TextChoices):
        APPROVED_UPDATES = "approved_updates", "Approved updates"
        MILESTONES = "milestones", "Approved milestones"
        ANNOUNCEMENTS = "announcements", "Announcements"
        DOCUMENTS = "documents", "Authorized documents"
        FINANCIAL_SUMMARIES = "financial_summaries", "Authorized financial summaries"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    relationship = models.ForeignKey(
        InvestorRelationship,
        on_delete=models.CASCADE,
        related_name="grants",
    )
    content_category = models.CharField(
        max_length=30,
        choices=ContentCategory.choices,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    effective_from = models.DateField(default=timezone.localdate)
    effective_until = models.DateField(null=True, blank=True)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="granted_investor_relationship_grants",
    )
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="revoked_investor_relationship_grants",
    )
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("relationship__name", "content_category")
        constraints = [
            models.UniqueConstraint(
                fields=("relationship", "content_category"),
                name="unique_relationship_content_grant",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True)
                    | models.Q(effective_until__gte=models.F("effective_from"))
                ),
                name="investor_grant_effective_range",
            ),
        ]

    def is_active_now(self, on_date=None):
        if self.status != self.Status.ACTIVE:
            return False
        today = on_date or timezone.localdate()
        return self.effective_from <= today and (
            self.effective_until is None or today <= self.effective_until
        )


class InvestorAudienceGroup(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="investor_audience_groups",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    relationships = models.ManyToManyField(
        InvestorRelationship,
        related_name="audience_groups",
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_investor_audience_groups",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "name"),
                name="unique_investor_audience_group_name",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.organization})"


class InvestorUpdateApproverAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="investor_update_approver_assignments",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="investor_update_approver_assignments",
    )
    development = models.ForeignKey(
        Development,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="investor_update_approver_assignments",
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="investor_update_approver_assignments",
    )
    is_active = models.BooleanField(default=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_investor_update_approvers",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("organization__name", "user__username")
        constraints = [
            models.CheckConstraint(
                condition=~(
                    models.Q(development__isnull=False)
                    & models.Q(project__isnull=False)
                ),
                name="investor_update_approver_single_scope",
            ),
            models.UniqueConstraint(
                fields=("organization", "user"),
                condition=(
                    models.Q(development__isnull=True)
                    & models.Q(project__isnull=True)
                ),
                name="unique_org_investor_update_approver",
            ),
            models.UniqueConstraint(
                fields=("organization", "user", "development"),
                condition=(
                    models.Q(development__isnull=False)
                    & models.Q(project__isnull=True)
                ),
                name="unique_development_investor_update_approver",
            ),
            models.UniqueConstraint(
                fields=("organization", "user", "project"),
                condition=(
                    models.Q(development__isnull=True)
                    & models.Q(project__isnull=False)
                ),
                name="unique_project_investor_update_approver",
            ),
        ]

    def clean(self):
        super().clean()
        if self.development_id and self.development.organization_id != self.organization_id:
            raise ValidationError(
                {"development": "The development must belong to this organization."}
            )
        if self.project_id and self.project.organization_id != self.organization_id:
            raise ValidationError(
                {"project": "The project must belong to this organization."}
            )
        if self.development_id and self.project_id:
            raise ValidationError(
                {"project": "Choose either a development or a project scope."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        scope = self.project or self.development or self.organization
        return f"{self.user} — {scope}"


class InvestorUpdate(models.Model):
    class ContentType(models.TextChoices):
        UPDATE = "update", "Investor update"
        ANNOUNCEMENT = "announcement", "Announcement"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Pending review"
        RETURNED = "returned", "Returned for correction"
        REJECTED = "rejected", "Rejected"
        APPROVED = "approved", "Approved for publication"
        PUBLISHED = "published", "Published"
        WITHDRAWN = "withdrawn", "Withdrawn"
        SUPERSEDED = "superseded", "Superseded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="investor_updates",
    )
    development = models.ForeignKey(
        Development,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="investor_updates",
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="investor_updates",
    )
    content_type = models.CharField(
        max_length=20,
        choices=ContentType.choices,
        default=ContentType.UPDATE,
        db_index=True,
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    revision_number = models.PositiveIntegerField(default=1)
    revision_reason = models.TextField(blank=True)
    previous_revision = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revisions",
    )
    audience_relationships = models.ManyToManyField(
        InvestorRelationship,
        related_name="targeted_updates",
        blank=True,
    )
    audience_groups = models.ManyToManyField(
        InvestorAudienceGroup,
        related_name="targeted_updates",
        blank=True,
    )
    published_recipients = models.ManyToManyField(
        InvestorRelationship,
        related_name="published_updates",
        blank=True,
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_investor_updates",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_investor_updates",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comment = models.TextField(blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_investor_updates",
    )
    published_at = models.DateTimeField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="withdrawn_investor_updates",
    )
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawal_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(development__isnull=False)
                    | models.Q(project__isnull=False)
                ),
                name="investor_update_requires_scope",
            ),
            models.UniqueConstraint(
                fields=("previous_revision", "revision_number"),
                condition=models.Q(previous_revision__isnull=False),
                name="unique_investor_update_revision_number",
            ),
        ]

    def clean(self):
        super().clean()
        if self.project_id:
            if self.project.organization_id != self.organization_id:
                raise ValidationError(
                    {"project": "The project must belong to this organization."}
                )
            project_development_id = self.project.development_phase.development_id
            if self.development_id and self.development_id != project_development_id:
                raise ValidationError(
                    {"development": "The development must contain the selected project."}
                )
            self.development_id = project_development_id
        elif self.development_id:
            if self.development.organization_id != self.organization_id:
                raise ValidationError(
                    {"development": "The development must belong to this organization."}
                )
        else:
            raise ValidationError(
                {"development": "Select a development or project scope."}
            )

        if self.previous_revision_id:
            previous = self.previous_revision
            if previous.organization_id != self.organization_id:
                raise ValidationError(
                    {"previous_revision": "A revision must remain within its organization."}
                )
            if self.revision_number != previous.revision_number + 1:
                raise ValidationError(
                    {"revision_number": "Revision numbers must increase by one."}
                )
        elif self.revision_number != 1:
            raise ValidationError(
                {"revision_number": "The first revision must be numbered 1."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} (v{self.revision_number})"


class InvestorUpdateNotification(models.Model):
    class Type(models.TextChoices):
        PUBLISHED = "published", "Update published"
        CORRECTED = "corrected", "Update corrected"
        WITHDRAWN = "withdrawn", "Update withdrawn"
        DOCUMENT_PUBLISHED = "document_published", "Document published"
        DOCUMENT_WITHDRAWN = "document_withdrawn", "Document withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="investor_update_notifications",
    )
    relationship = models.ForeignKey(
        InvestorRelationship,
        on_delete=models.PROTECT,
        related_name="update_notifications",
    )
    update = models.ForeignKey(
        InvestorUpdate,
        on_delete=models.PROTECT,
        related_name="notifications",
        null=True,
        blank=True,
    )
    document_disclosure = models.ForeignKey(
        "InvestorDocumentDisclosure",
        on_delete=models.PROTECT,
        related_name="notifications",
        null=True,
        blank=True,
    )
    notification_type = models.CharField(max_length=20, choices=Type.choices)
    title = models.CharField(max_length=200)
    message = models.CharField(max_length=500)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.UniqueConstraint(
                fields=("recipient", "relationship", "update", "notification_type"),
                name="unique_investor_update_notification",
            ),
            models.UniqueConstraint(
                fields=(
                    "recipient",
                    "relationship",
                    "document_disclosure",
                    "notification_type",
                ),
                condition=models.Q(document_disclosure__isnull=False),
                name="unique_investor_document_notification",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(update__isnull=False, document_disclosure__isnull=True)
                    | models.Q(update__isnull=True, document_disclosure__isnull=False)
                ),
                name="investor_notification_requires_one_content_source",
            ),
        ]

    def __str__(self):
        return f"{self.recipient}: {self.message}"


class InvestorDocumentDisclosure(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Awaiting approval"
        PUBLISHED = "published", "Published"
        WITHDRAWN = "withdrawn", "Withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document_version = models.ForeignKey(
        "documents.DocumentVersion",
        on_delete=models.PROTECT,
        related_name="investor_disclosures",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    audience_relationships = models.ManyToManyField(
        InvestorRelationship,
        related_name="targeted_document_disclosures",
        blank=True,
    )
    audience_groups = models.ManyToManyField(
        InvestorAudienceGroup,
        related_name="targeted_document_disclosures",
        blank=True,
    )
    published_recipients = models.ManyToManyField(
        InvestorRelationship,
        related_name="published_document_disclosures",
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_investor_document_disclosures",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_investor_document_disclosures",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_title = models.CharField(max_length=200, blank=True)
    approved_description = models.TextField(blank=True)
    approved_category_name = models.CharField(max_length=100, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="withdrawn_investor_document_disclosures",
    )
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawal_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self):
        return f"{self.document_version} ({self.status})"


class InvestorMilestoneDisclosure(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Awaiting approval"
        PUBLISHED = "published", "Published"
        WITHDRAWN = "withdrawn", "Withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    milestone = models.OneToOneField(
        "projects.Milestone",
        on_delete=models.PROTECT,
        related_name="investor_disclosure",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_investor_milestone_disclosures",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_investor_milestone_disclosures",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_name = models.CharField(max_length=200, blank=True)
    approved_target_date = models.DateField(null=True, blank=True)
    approved_achieved_date = models.DateField(null=True, blank=True)
    approved_work_package_id = models.UUIDField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="withdrawn_investor_milestone_disclosures",
    )
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawal_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("milestone__target_date", "milestone__name")

    def __str__(self):
        return f"{self.milestone} ({self.status})"
