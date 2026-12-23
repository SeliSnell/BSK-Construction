from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.organizations.models import Organization
from apps.projects.models import Project

from .models import AccessPermission, Role, RoleAssignment


class UserRegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    organization = serializers.UUIDField()
    role = serializers.SlugField(max_length=100)
    project = serializers.UUIDField(required=False, allow_null=True)

    def validate_username(self, value):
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
            pk=attrs["organization"], is_active=True
        ).first()
        if organization is None:
            raise serializers.ValidationError(
                {"organization": "Select an active organization."}
            )

        role = Role.objects.filter(code=attrs["role"], is_active=True).first()
        if role is None or role.code == "super-administrator":
            raise serializers.ValidationError(
                {"role": "Select an available user type."}
            )

        project_id = attrs.get("project")
        project = None
        if role.code == "contractor-subcontractor":
            project = Project.objects.filter(
                pk=project_id,
                organization=organization,
                is_active=True,
            ).first()
            if project is None:
                raise serializers.ValidationError(
                    {"project": "Contractor accounts must be scoped to an active project in the selected organization."}
                )
        elif project_id:
            raise serializers.ValidationError(
                {"project": "Only contractor accounts can select a project at registration."}
            )

        user = get_user_model()(username=attrs["username"])
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc

        attrs["organization_obj"] = organization
        attrs["role_obj"] = role
        attrs["project_obj"] = project
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user_model = get_user_model()
        password = validated_data.pop("password")
        validated_data.pop("password_confirm")
        organization = validated_data.pop("organization_obj")
        role = validated_data.pop("role_obj")
        project = validated_data.pop("project_obj")
        validated_data.pop("organization")
        validated_data.pop("role")
        validated_data.pop("project", None)
        user = user_model.objects.create_user(password=password, **validated_data)
        RoleAssignment.objects.create(
            user=user,
            organization=organization,
            role=role,
            project_id=project.pk if project else None,
        )
        return user

class CurrentUserSerializer(serializers.ModelSerializer):
    role_assignments = serializers.SerializerMethodField()
    platform_organizations = serializers.SerializerMethodField()
    platform_permissions = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "is_superuser",
            "role_assignments",
            "platform_organizations",
            "platform_permissions",
        )
        read_only_fields = fields

    def get_platform_organizations(self, user):
        if not user.is_superuser:
            return []
        return [
            {
                "id": str(organization.id),
                "code": organization.code,
                "name": organization.name,
            }
            for organization in Organization.objects.filter(is_active=True).order_by(
                "name"
            )
        ]

    def get_platform_permissions(self, user):
        if not user.is_superuser:
            return []
        return sorted(AccessPermission.objects.values_list("code", flat=True))

    def get_role_assignments(self, user):
        assignments = (
            user.role_assignments.filter(
                organization__is_active=True,
                role__is_active=True,
            )
            .select_related("organization", "role")
            .prefetch_related("role__permissions")
        )
        return [
            {
                "role": {
                    "code": assignment.role.code,
                    "name": assignment.role.name,
                },
                "organization": {
                    "id": str(assignment.organization_id),
                    "code": assignment.organization.code,
                    "name": assignment.organization.name,
                },
                "project_id": (
                    str(assignment.project_id) if assignment.project_id else None
                ),
                "permissions": sorted(
                    permission.code
                    for permission in assignment.role.permissions.all()
                ),
            }
            for assignment in assignments
        ]
