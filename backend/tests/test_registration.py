from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, RoleAssignment
from apps.organizations.models import Organization
from apps.projects.models import (
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
)


TEST_REST_FRAMEWORK = {
    **settings.REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "registration": "100/hour",
    },
}


@override_settings(ALLOW_PUBLIC_SIGNUP=True, REST_FRAMEWORK=TEST_REST_FRAMEWORK)
class UserRegistrationTests(APITestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.organization = Organization.objects.create(
            name="Registration Test Organization",
            code="registration-test",
        )
        development = Development.objects.create(
            organization=cls.organization,
            name="Test Development",
            code="test-development",
        )
        phase = DevelopmentPhase.objects.create(
            development=development,
            name="Test Phase",
            code="test-phase",
        )
        category = ProjectCategory.objects.create(
            organization=cls.organization,
            name="Test Category",
            code="test-category",
        )
        cls.project = Project.objects.create(
            organization=cls.organization,
            development_phase=phase,
            category=category,
            name="Test Project",
            code="test-project",
        )

    def payload(self, **overrides):
        data = {
            "username": "new-project-user",
            "email": "new-user@example.test",
            "first_name": "New",
            "last_name": "User",
            "password": "Unique-Construction-2026!",
            "password_confirm": "Unique-Construction-2026!",
            "organization": str(self.organization.pk),
            "role": "project-manager",
        }
        return {**data, **overrides}

    def test_signup_options_include_active_organizations_and_non_admin_roles(self):
        response = self.client.get(reverse("accounts:signup_options"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["data"]["enabled"])
        self.assertIn(
            str(self.organization.pk),
            [str(item["id"]) for item in response.data["data"]["organizations"]],
        )
        role_codes = [item["code"] for item in response.data["data"]["roles"]]
        self.assertIn("contractor-subcontractor", role_codes)
        self.assertNotIn("super-administrator", role_codes)
        self.assertEqual(
            [str(item["id"]) for item in response.data["data"]["projects"]],
            [str(self.project.pk)],
        )

    def test_registration_creates_user_and_organization_role_assignment(self):
        response = self.client.post(
            reverse("accounts:register"), self.payload(), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = get_user_model().objects.get(username="new-project-user")
        self.assertTrue(user.check_password("Unique-Construction-2026!"))
        assignment = RoleAssignment.objects.get(user=user)
        self.assertEqual(assignment.organization, self.organization)
        self.assertEqual(assignment.role.code, "project-manager")
        self.assertEqual(
            response.data["data"]["role_assignments"][0]["role"]["code"],
            "project-manager",
        )
        login_response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {
                "username": "new-project-user",
                "password": "Unique-Construction-2026!",
            },
            format="json",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)

    def test_every_seeded_non_admin_role_can_be_selected_at_registration(self):
        role_codes = list(
            Role.objects.filter(is_active=True)
            .exclude(code="super-administrator")
            .values_list("code", flat=True)
        )
        for index, role_code in enumerate(role_codes):
            extra = {"project": str(self.project.pk)} if role_code == "contractor-subcontractor" else {}
            response = self.client.post(
                reverse("accounts:register"),
                self.payload(
                    username=f"signup-role-{index}",
                    email=f"signup-role-{index}@example.test",
                    role=role_code,
                    **extra,
                ),
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_201_CREATED, role_code)
            self.assertEqual(
                RoleAssignment.objects.get(user__username=f"signup-role-{index}").role.code,
                role_code,
            )
        contractor_assignment = RoleAssignment.objects.get(
            user__username=f"signup-role-{role_codes.index('contractor-subcontractor')}"
        )
        self.assertEqual(str(contractor_assignment.project_id), str(self.project.pk))

    def test_contractor_registration_requires_a_project_in_the_selected_organization(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.payload(role="contractor-subcontractor"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            get_user_model().objects.filter(username="new-project-user").exists()
        )

    def test_registration_rejects_super_administrator_role(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.payload(role="super-administrator"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            get_user_model().objects.filter(username="new-project-user").exists()
        )

    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.payload(password_confirm="Different-Password-2026!"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_registration_rejects_duplicate_username_case_insensitively(self):
        get_user_model().objects.create_user(
            username="New-Project-User", password="Already-Exists-2026!"
        )

        response = self.client.post(
            reverse("accounts:register"), self.payload(), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


@override_settings(ALLOW_PUBLIC_SIGNUP=False, REST_FRAMEWORK=TEST_REST_FRAMEWORK)
class DisabledUserRegistrationTests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_signup_options_report_disabled_and_registration_is_rejected(self):
        options = self.client.get(reverse("accounts:signup_options"))
        response = self.client.post(
            reverse("accounts:register"), {"username": "blocked"}, format="json"
        )

        self.assertFalse(options.data["data"]["enabled"])
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
