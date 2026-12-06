from rest_framework import serializers

from apps.organizations.models import Department, Organization

from .models import Worker


class WorkerSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    full_name = serializers.ReadOnlyField()

    class Meta:
        model = Worker
        fields = (
            "id",
            "organization",
            "department",
            "employee_id",
            "first_name",
            "last_name",
            "full_name",
            "job_title",
            "employment_type",
            "status",
            "phone",
            "email",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "full_name", "created_at", "updated_at")

    def validate(self, attrs):
        organization = attrs.get(
            "organization",
            getattr(self.instance, "organization", None),
        )
        department = attrs.get(
            "department",
            getattr(self.instance, "department", None),
        )
        if department is not None and organization is not None:
            if department.organization_id != organization.pk:
                raise serializers.ValidationError(
                    {"department": "Department does not belong to the selected organization."}
                )
        return attrs
