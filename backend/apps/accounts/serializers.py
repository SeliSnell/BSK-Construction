from django.contrib.auth import get_user_model
from rest_framework import serializers


class CurrentUserSerializer(serializers.ModelSerializer):
    role_assignments = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role_assignments",
        )
        read_only_fields = fields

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
