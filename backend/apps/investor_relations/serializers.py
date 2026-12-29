from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.organizations.models import Organization
from apps.projects.models import Development, Project
from apps.accounts.models import RoleAssignment
from apps.projects.models import Milestone
from apps.documents.models import DocumentVersion
from apps.accounts.permissions import user_has_permission

from .models import (
    InvestorAudienceGroup,
    InvestorDocumentDisclosure,
    InvestorRelationship,
    InvestorRelationshipGrant,
    InvestorMilestoneDisclosure,
    InvestorUpdate,
    InvestorUpdateApproverAssignment,
    InvestorUpdateNotification,
)
from .permissions import (
    has_update_approval_authority,
    has_milestone_approval_authority,
    has_scoped_approval_authority,
)
from .services import (
    investor_document_disclosure_is_current,
    milestone_disclosure_is_current,
    milestone_has_approved_evidence,
    resolve_document_audience,
)


class InvestorAccountSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "is_active",
            "date_joined",
        )
        read_only_fields = fields

    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip() or obj.username


class InvestorAccountCreateSerializer(serializers.Serializer):
    organization = serializers.UUIDField()
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_username(self, value):
        value = value.strip()
        user_model = get_user_model()
        if user_model.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already registered.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        user_model = get_user_model()
        if value and user_model.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("This email address is already registered.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        organization = Organization.objects.filter(
            pk=attrs["organization"],
            is_active=True,
        ).first()
        if organization is None:
            raise serializers.ValidationError(
                {"organization": "Select an active organization."}
            )
        user_candidate = get_user_model()(
            username=attrs["username"],
            email=attrs["email"],
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
        )
        try:
            validate_password(attrs["password"], user=user_candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        attrs["organization_obj"] = organization
        return attrs

    def create(self, validated_data):
        user_model = get_user_model()
        password = validated_data.pop("password")
        validated_data.pop("password_confirm")
        validated_data.pop("organization")
        validated_data.pop("organization_obj")
        return user_model.objects.create_user(
            password=password,
            is_staff=False,
            is_superuser=False,
            is_active=True,
            **validated_data,
        )


class InvestorRelationshipSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )
    account_user = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
    )
    account_user_username = serializers.CharField(
        source="account_user.username",
        read_only=True,
    )
    account_user_email = serializers.CharField(
        source="account_user.email",
        read_only=True,
    )
    account_user_name = serializers.SerializerMethodField()
    account_organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    development = serializers.PrimaryKeyRelatedField(
        queryset=Development.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    development_name = serializers.CharField(
        source="development.name",
        read_only=True,
        default=None,
    )
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    project_code = serializers.CharField(
        source="project.code",
        read_only=True,
        default=None,
    )
    project_name = serializers.CharField(
        source="project.name",
        read_only=True,
        default=None,
    )

    class Meta:
        model = InvestorRelationship
        fields = (
            "id",
            "organization",
            "account_user",
            "account_user_username",
            "account_user_name",
            "account_user_email",
            "account_organization",
            "name",
            "relationship_type",
            "scope",
            "development",
            "development_name",
            "project",
            "project_code",
            "project_name",
            "property_reference",
            "status",
            "effective_from",
            "effective_until",
            "notes",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "account_user_username",
            "account_user_name",
            "account_user_email",
            "development_name",
            "project_code",
            "project_name",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        )

    def get_account_user_name(self, obj):
        user = obj.account_user
        return f"{user.first_name} {user.last_name}".strip() or user.username

    def validate(self, attrs):
        values = {
            field: attrs.get(field, getattr(self.instance, field, None))
            for field in (
                "organization",
                "account_user",
                "account_organization",
                "name",
                "relationship_type",
                "scope",
                "development",
                "project",
                "property_reference",
                "status",
                "effective_from",
                "effective_until",
            )
        }
        candidate = InvestorRelationship(**values)
        if self.instance is not None:
            candidate.pk = self.instance.pk
        try:
            candidate.full_clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict or exc.messages)
        return attrs


class InvestorRelationshipGrantSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestorRelationshipGrant
        fields = (
            "id",
            "relationship",
            "content_category",
            "status",
            "effective_from",
            "effective_until",
            "granted_by",
            "revoked_by",
            "revoked_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "granted_by",
            "revoked_by",
            "revoked_at",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        content_category = attrs.get(
            "content_category",
            getattr(self.instance, "content_category", None),
        )
        grant_status = attrs.get(
            "status",
            getattr(self.instance, "status", InvestorRelationshipGrant.Status.ACTIVE),
        )
        if (
            content_category == InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES
            and grant_status == InvestorRelationshipGrant.Status.ACTIVE
        ):
            raise serializers.ValidationError(
                {"content_category": "Investor financial disclosure is disabled for this release."}
            )
        effective_from = attrs.get(
            "effective_from",
            getattr(self.instance, "effective_from", None),
        )
        effective_until = attrs.get(
            "effective_until",
            getattr(self.instance, "effective_until", None),
        )
        if effective_from and effective_until and effective_until < effective_from:
            raise serializers.ValidationError(
                {"effective_until": "Effective end date cannot be before effective start date."}
            )
        return attrs


class InvestorAudienceGroupSerializer(serializers.ModelSerializer):
    relationships = serializers.PrimaryKeyRelatedField(
        queryset=InvestorRelationship.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = InvestorAudienceGroup
        fields = (
            "id",
            "organization",
            "name",
            "description",
            "relationships",
            "created_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def validate(self, attrs):
        organization = attrs.get(
            "organization",
            getattr(self.instance, "organization", None),
        )
        if (
            self.instance
            and organization.pk != self.instance.organization_id
        ):
            raise serializers.ValidationError(
                {"organization": "An audience group's organization cannot be changed."}
            )
        relationships = attrs.get(
            "relationships",
            self.instance.relationships.all() if self.instance else [],
        )
        if any(relationship.organization_id != organization.pk for relationship in relationships):
            raise serializers.ValidationError(
                {"relationships": "All group relationships must belong to its organization."}
            )
        return attrs


class InvestorUpdateApproverAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestorUpdateApproverAssignment
        fields = (
            "id",
            "organization",
            "user",
            "development",
            "project",
            "is_active",
            "assigned_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "assigned_by", "created_at", "updated_at")

    def validate(self, attrs):
        organization = attrs.get(
            "organization",
            getattr(self.instance, "organization", None),
        )
        if (
            self.instance
            and organization.pk != self.instance.organization_id
        ):
            raise serializers.ValidationError(
                {"organization": "An approver assignment's organization cannot be changed."}
            )
        user = attrs.get("user", getattr(self.instance, "user", None))
        development = attrs.get(
            "development",
            getattr(self.instance, "development", None),
        )
        project = attrs.get("project", getattr(self.instance, "project", None))
        if development and development.organization_id != organization.pk:
            raise serializers.ValidationError(
                {"development": "The development must belong to this organization."}
            )
        if project and project.organization_id != organization.pk:
            raise serializers.ValidationError(
                {"project": "The project must belong to this organization."}
            )
        if development and project:
            raise serializers.ValidationError(
                {"project": "Choose either a development or a project scope."}
            )
        if user and not RoleAssignment.objects.filter(
            user=user,
            organization=organization,
            organization__is_active=True,
            role__is_active=True,
        ).exists():
            raise serializers.ValidationError(
                {"user": "Approvers must have an active internal role in this organization."}
            )
        return attrs


class InvestorUpdateSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )
    development = serializers.PrimaryKeyRelatedField(
        queryset=Development.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    audience_relationships = serializers.PrimaryKeyRelatedField(
        queryset=InvestorRelationship.objects.all(),
        many=True,
        required=False,
    )
    audience_groups = serializers.PrimaryKeyRelatedField(
        queryset=InvestorAudienceGroup.objects.all(),
        many=True,
        required=False,
    )
    can_edit = serializers.SerializerMethodField()
    can_submit = serializers.SerializerMethodField()
    can_review = serializers.SerializerMethodField()
    can_publish = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()
    can_revise = serializers.SerializerMethodField()

    class Meta:
        model = InvestorUpdate
        fields = (
            "id",
            "organization",
            "development",
            "project",
            "content_type",
            "title",
            "body",
            "status",
            "revision_number",
            "revision_reason",
            "previous_revision",
            "audience_relationships",
            "audience_groups",
            "published_recipients",
            "author",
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
            "can_edit",
            "can_submit",
            "can_review",
            "can_publish",
            "can_withdraw",
            "can_revise",
        )
        read_only_fields = (
            "id",
            "status",
            "revision_number",
            "revision_reason",
            "previous_revision",
            "published_recipients",
            "author",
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
            "can_edit",
            "can_submit",
            "can_review",
            "can_publish",
            "can_withdraw",
            "can_revise",
        )

    def validate(self, attrs):
        organization = attrs.get(
            "organization",
            getattr(self.instance, "organization", None),
        )
        content_type = attrs.get(
            "content_type",
            getattr(self.instance, "content_type", InvestorUpdate.ContentType.UPDATE),
        )
        if (
            self.instance
            and organization.pk != self.instance.organization_id
        ):
            raise serializers.ValidationError(
                {"organization": "An update's organization cannot be changed."}
            )
        if (
            self.instance
            and self.instance.previous_revision_id
            and content_type != self.instance.previous_revision.content_type
        ):
            raise serializers.ValidationError(
                {"content_type": "A correction must keep the original content type."}
            )
        project = attrs.get("project", getattr(self.instance, "project", None))
        development = attrs.get(
            "development",
            getattr(self.instance, "development", None),
        )
        relationships = attrs.get(
            "audience_relationships",
            self.instance.audience_relationships.all() if self.instance else [],
        )
        groups = attrs.get(
            "audience_groups",
            self.instance.audience_groups.all() if self.instance else [],
        )
        if project and project.organization_id != organization.pk:
            raise serializers.ValidationError(
                {"project": "The project must belong to this organization."}
            )
        if development and development.organization_id != organization.pk:
            raise serializers.ValidationError(
                {"development": "The development must belong to this organization."}
            )
        if project and development and project.development_phase.development_id != development.pk:
            raise serializers.ValidationError(
                {"development": "The development must contain the selected project."}
            )
        if not project and not development:
            raise serializers.ValidationError(
                {"development": "Select a development or project scope."}
            )
        if any(relationship.organization_id != organization.pk for relationship in relationships):
            raise serializers.ValidationError(
                {"audience_relationships": "Audience relationships must belong to this organization."}
            )
        if any(group.organization_id != organization.pk for group in groups):
            raise serializers.ValidationError(
                {"audience_groups": "Audience groups must belong to this organization."}
            )
        return attrs

    def get_can_edit(self, update):
        user = self.context["request"].user
        return (
            update.author_id == user.pk
            and update.status in {
                InvestorUpdate.Status.DRAFT,
                InvestorUpdate.Status.RETURNED,
            }
            and (
                user_has_permission(
                    user,
                    "investor-relations-manage",
                    update.organization_id,
                    update.project_id,
                )
                or user_has_permission(
                    user,
                    "investor-updates-draft",
                    update.organization_id,
                    update.project_id,
                )
            )
        )

    def get_can_submit(self, update):
        return self.get_can_edit(update)

    def get_can_review(self, update):
        user = self.context["request"].user
        return (
            update.status == InvestorUpdate.Status.SUBMITTED
            and update.author_id != user.pk
            and has_update_approval_authority(user, update)
        )

    def get_can_publish(self, update):
        user = self.context["request"].user
        return (
            update.status == InvestorUpdate.Status.APPROVED
            and update.author_id != user.pk
            and has_update_approval_authority(user, update)
        )

    def get_can_withdraw(self, update):
        return (
            update.status == InvestorUpdate.Status.PUBLISHED
            and has_update_approval_authority(
                self.context["request"].user,
                update,
            )
        )

    def get_can_revise(self, update):
        user = self.context["request"].user
        return (
            update.status in {
                InvestorUpdate.Status.PUBLISHED,
                InvestorUpdate.Status.WITHDRAWN,
                InvestorUpdate.Status.REJECTED,
            }
            and not update.revisions.exists()
            and user_has_permission(
                user,
                "investor-relations-manage",
                update.organization_id,
                update.project_id,
            )
        )


class InvestorPublishedUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestorUpdate
        fields = (
            "id",
            "title",
            "body",
            "content_type",
            "development",
            "project",
            "revision_number",
            "published_at",
        )


class InvestorUpdateNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestorUpdateNotification
        fields = (
            "id",
            "update",
            "document_disclosure",
            "relationship",
            "notification_type",
            "title",
            "message",
            "read_at",
            "created_at",
        )
        read_only_fields = fields


class InvestorDocumentDisclosureSerializer(serializers.ModelSerializer):
    document_version = serializers.PrimaryKeyRelatedField(
        queryset=DocumentVersion.objects.select_related(
            "document__project__development_phase__development",
            "document__category",
        ),
    )
    document_id = serializers.UUIDField(
        source="document_version.document_id",
        read_only=True,
    )
    document_title = serializers.CharField(
        source="document_version.document.title",
        read_only=True,
    )
    version_number = serializers.IntegerField(
        source="document_version.version_number",
        read_only=True,
    )
    file_name = serializers.CharField(
        source="document_version.file_name",
        read_only=True,
    )
    project_id = serializers.UUIDField(
        source="document_version.document.project_id",
        read_only=True,
    )
    project_name = serializers.CharField(
        source="document_version.document.project.name",
        read_only=True,
    )
    project_code = serializers.CharField(
        source="document_version.document.project.code",
        read_only=True,
    )
    audience_relationships = serializers.PrimaryKeyRelatedField(
        queryset=InvestorRelationship.objects.all(),
        many=True,
        required=False,
    )
    audience_groups = serializers.PrimaryKeyRelatedField(
        queryset=InvestorAudienceGroup.objects.all(),
        many=True,
        required=False,
    )
    audience_names = serializers.SerializerMethodField()
    published_recipient_names = serializers.SerializerMethodField()
    is_current = serializers.SerializerMethodField()
    can_approve = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()

    class Meta:
        model = InvestorDocumentDisclosure
        fields = (
            "id",
            "document_version",
            "document_id",
            "document_title",
            "version_number",
            "file_name",
            "project_id",
            "project_name",
            "project_code",
            "status",
            "audience_relationships",
            "audience_groups",
            "audience_names",
            "published_recipient_names",
            "created_by",
            "approved_by",
            "approved_at",
            "approved_title",
            "approved_description",
            "approved_category_name",
            "withdrawn_by",
            "withdrawn_at",
            "withdrawal_reason",
            "is_current",
            "can_approve",
            "can_withdraw",
            "created_at",
            "updated_at",
        )
        read_only_fields = tuple(
            field
            for field in fields
            if field not in {"document_version", "audience_relationships", "audience_groups"}
        )

    def get_audience_names(self, disclosure):
        return list(
            disclosure.audience_relationships.order_by("name").values_list(
                "name",
                flat=True,
            )
        )

    def get_published_recipient_names(self, disclosure):
        return list(
            disclosure.published_recipients.order_by("name").values_list(
                "name",
                flat=True,
            )
        )

    def get_is_current(self, disclosure):
        return investor_document_disclosure_is_current(disclosure)

    def get_can_approve(self, disclosure):
        user = self.context["request"].user
        document = disclosure.document_version.document
        if (
            disclosure.created_by_id == user.pk
            or disclosure.status
            not in {
                InvestorDocumentDisclosure.Status.DRAFT,
                InvestorDocumentDisclosure.Status.WITHDRAWN,
            }
            or disclosure.document_version.version_number != document.latest_version
            or not has_scoped_approval_authority(
                user,
                document.project.organization_id,
                document.project_id,
                document.project.development_phase.development_id,
            )
        ):
            return False
        try:
            resolve_document_audience(disclosure)
        except serializers.ValidationError:
            return False
        return True

    def get_can_withdraw(self, disclosure):
        document = disclosure.document_version.document
        return (
            disclosure.status == InvestorDocumentDisclosure.Status.PUBLISHED
            and has_scoped_approval_authority(
                self.context["request"].user,
                document.project.organization_id,
                document.project_id,
                document.project.development_phase.development_id,
            )
        )


class InvestorMilestoneDisclosureSerializer(serializers.ModelSerializer):
    milestone = serializers.PrimaryKeyRelatedField(
        queryset=Milestone.objects.select_related("project"),
    )
    milestone_name = serializers.CharField(source="milestone.name", read_only=True)
    milestone_status = serializers.CharField(source="milestone.status", read_only=True)
    milestone_achieved_date = serializers.DateField(
        source="milestone.achieved_date",
        read_only=True,
    )
    has_approved_evidence = serializers.SerializerMethodField()
    is_current = serializers.SerializerMethodField()
    can_approve = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()

    class Meta:
        model = InvestorMilestoneDisclosure
        fields = (
            "id",
            "milestone",
            "milestone_name",
            "milestone_status",
            "milestone_achieved_date",
            "status",
            "created_by",
            "approved_by",
            "approved_at",
            "withdrawn_by",
            "withdrawn_at",
            "withdrawal_reason",
            "has_approved_evidence",
            "is_current",
            "can_approve",
            "can_withdraw",
            "created_at",
            "updated_at",
        )
        read_only_fields = tuple(
            field for field in fields if field != "milestone"
        )

    def get_has_approved_evidence(self, disclosure):
        return milestone_has_approved_evidence(disclosure.milestone)

    def get_is_current(self, disclosure):
        return milestone_disclosure_is_current(disclosure)

    def get_can_approve(self, disclosure):
        user = self.context["request"].user
        return (
            disclosure.created_by_id != user.pk
            and (
                disclosure.status
                in {
                    InvestorMilestoneDisclosure.Status.DRAFT,
                    InvestorMilestoneDisclosure.Status.WITHDRAWN,
                }
                or (
                    disclosure.status == InvestorMilestoneDisclosure.Status.PUBLISHED
                    and not milestone_disclosure_is_current(disclosure)
                )
            )
            and milestone_has_approved_evidence(disclosure.milestone)
            and has_milestone_approval_authority(user, disclosure.milestone)
        )

    def get_can_withdraw(self, disclosure):
        user = self.context["request"].user
        return (
            disclosure.status == InvestorMilestoneDisclosure.Status.PUBLISHED
            and has_milestone_approval_authority(user, disclosure.milestone)
        )
