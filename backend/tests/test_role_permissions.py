import uuid
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.accounts.permissions import (
    ScopedRolePermission,
    filter_projects_for_permission,
    user_has_permission,
)
from apps.accounts.serializers import CurrentUserSerializer
from apps.organizations.models import Department, Organization


class ScopedRolePermissionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="project-manager",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Development Org",
            code="development-org",
        )
        self.other_organization = Organization.objects.create(
            name="Other Org",
            code="other-org",
        )
        self.permission = AccessPermission.objects.get(code="projects-view")
        self.role = Role.objects.create(
            code="test-project-manager",
            name="Test Project Manager",
        )
        self.role.permissions.add(self.permission)

    def test_organization_assignment_grants_only_organization_scope(self):
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
        )

        self.assertTrue(
            user_has_permission(
                self.user,
                self.permission.code,
                self.organization.id,
            )
        )
        self.assertTrue(
            user_has_permission(
                self.user,
                self.permission.code,
                self.organization.id,
                uuid.uuid4(),
            )
        )
        self.assertFalse(
            user_has_permission(
                self.user,
                self.permission.code,
                self.other_organization.id,
            )
        )

    def test_project_assignment_is_limited_to_that_project(self):
        project_id = uuid.uuid4()
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
            project_id=project_id,
        )

        self.assertTrue(
            user_has_permission(
                self.user,
                self.permission.code,
                self.organization.id,
                project_id,
            )
        )
        self.assertFalse(
            user_has_permission(
                self.user,
                self.permission.code,
                self.organization.id,
                uuid.uuid4(),
            )
        )
        self.assertFalse(
            user_has_permission(
                self.user,
                self.permission.code,
                self.organization.id,
            )
        )

    def test_project_queryset_filter_matches_project_and_organization_pair(self):
        organization_department = Department.objects.create(
            organization=self.organization,
            name="Operations",
            code="operations",
        )
        assigned_department = Department.objects.create(
            organization=self.other_organization,
            name="Site Team",
            code="site-team",
        )
        unassigned_department = Department.objects.create(
            organization=self.other_organization,
            name="Finance",
            code="finance",
        )
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
        )
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.other_organization,
            project_id=assigned_department.id,
        )

        visible_ids = set(
            filter_projects_for_permission(
                Department.objects.all(),
                self.user,
                self.permission.code,
            ).values_list("id", flat=True)
        )

        self.assertEqual(
            visible_ids,
            {organization_department.id, assigned_department.id},
        )
        self.assertNotIn(unassigned_department.id, visible_ids)

    def test_scoped_permission_checks_project_object_scope(self):
        project_id = uuid.uuid4()
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
            project_id=project_id,
        )
        permission = ScopedRolePermission()
        request = SimpleNamespace(user=self.user)
        view = SimpleNamespace(
            required_permission=self.permission.code,
            get_object_permission_scope=lambda project: (
                project.organization_id,
                project.pk,
            ),
        )

        assigned_project = SimpleNamespace(
            pk=project_id,
            organization_id=self.organization.id,
        )
        other_project = SimpleNamespace(
            pk=uuid.uuid4(),
            organization_id=self.organization.id,
        )

        self.assertTrue(
            permission.has_object_permission(request, view, assigned_project)
        )
        self.assertFalse(
            permission.has_object_permission(request, view, other_project)
        )

    def test_scoped_permission_requires_explicit_permission_code(self):
        permission = ScopedRolePermission()
        request = SimpleNamespace(user=self.user)
        view = SimpleNamespace(
            organization_id=self.organization.id,
            project_id=None,
        )

        self.assertFalse(permission.has_permission(request, view))

        view.required_permission = self.permission.code
        self.assertFalse(
            permission.has_permission(
                SimpleNamespace(user=AnonymousUser()),
                view,
            )
        )

    def test_inactive_role_or_organization_revokes_access(self):
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
        )

        self.role.is_active = False
        self.role.save(update_fields=("is_active",))
        self.assertFalse(
            user_has_permission(
                self.user,
                self.permission.code,
                self.organization.id,
            )
        )

        self.role.is_active = True
        self.role.save(update_fields=("is_active",))
        self.organization.is_active = False
        self.organization.save(update_fields=("is_active",))
        self.assertFalse(
            user_has_permission(
                self.user,
                self.permission.code,
                self.organization.id,
            )
        )

    def test_current_user_exposes_only_active_scoped_role_assignments(self):
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
        )

        profile = CurrentUserSerializer(self.user).data

        self.assertEqual(len(profile["role_assignments"]), 1)
        assignment = profile["role_assignments"][0]
        self.assertEqual(assignment["role"]["code"], "test-project-manager")
        self.assertEqual(
            assignment["organization"]["id"],
            str(self.organization.id),
        )
        self.assertEqual(assignment["permissions"], ["projects-view"])

        self.organization.is_active = False
        self.organization.save(update_fields=("is_active",))
        self.assertEqual(
            CurrentUserSerializer(self.user).data["role_assignments"],
            [],
        )

    def test_seeded_project_manager_role_has_expected_baseline_permission(self):
        role = Role.objects.get(code="project-manager")
        self.assertTrue(role.is_system)
        self.assertTrue(role.permissions.filter(code="projects-manage").exists())
