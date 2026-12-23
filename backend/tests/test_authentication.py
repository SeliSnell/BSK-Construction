from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


class AuthenticationApiTests(APITestCase):
    username = "site-engineer"
    password = "Strong-Password-2026!"

    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        get_user_model().objects.create_user(
            username=cls.username,
            email="engineer@example.test",
            password=cls.password,
            first_name="Site",
            last_name="Engineer",
        )

    def obtain_tokens(self):
        response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {"username": self.username, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["data"]

    def test_login_returns_access_and_refresh_tokens_in_api_envelope(self):
        response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {"username": self.username, "password": self.password},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Authentication successful.")
        self.assertIsNone(response.data["errors"])
        self.assertIn("access", response.data["data"])
        self.assertIn("refresh", response.data["data"])

    def test_invalid_credentials_return_standard_error_envelope(self):
        response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {"username": self.username, "password": "incorrect"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIsNone(response.data["data"])
        self.assertIsNone(response.data["errors"])
        self.assertTrue(response.data["message"])

    def test_login_endpoint_throttles_repeated_attempts(self):
        url = reverse("accounts:token_obtain_pair")
        payload = {"username": self.username, "password": "incorrect"}

        responses = [self.client.post(url, payload, format="json") for _ in range(11)]

        self.assertTrue(
            all(
                response.status_code == status.HTTP_401_UNAUTHORIZED
                for response in responses[:10]
            )
        )
        self.assertEqual(responses[10].status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_current_user_requires_token_and_returns_safe_identity_fields(self):
        anonymous_response = self.client.get(reverse("accounts:current_user"))
        self.assertEqual(
            anonymous_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertIn("message", anonymous_response.data)

        tokens = self.obtain_tokens()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = self.client.get(reverse("accounts:current_user"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["data"],
            {
                "id": response.data["data"]["id"],
                "username": self.username,
                "email": "engineer@example.test",
                "first_name": "Site",
                "last_name": "Engineer",
                "is_superuser": False,
                "role_assignments": [],
                "platform_organizations": [],
                "platform_permissions": [],
            },
        )

    def test_current_user_exposes_platform_access_for_superuser_without_assignments(self):
        from apps.accounts.models import AccessPermission
        from apps.organizations.models import Organization

        active_org = Organization.objects.create(
            name="Active Platform Org",
            code="active-platform-org",
            is_active=True,
        )
        Organization.objects.create(
            name="Inactive Platform Org",
            code="inactive-platform-org",
            is_active=False,
        )
        superuser = get_user_model().objects.create_superuser(
            username="platform-admin",
            email="admin@example.test",
            password=self.password,
        )
        self.client.force_authenticate(user=superuser)

        response = self.client.get(reverse("accounts:current_user"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertTrue(data["is_superuser"])
        self.assertEqual(data["role_assignments"], [])
        self.assertEqual(
            data["platform_organizations"],
            [
                {
                    "id": str(active_org.id),
                    "code": active_org.code,
                    "name": active_org.name,
                }
            ],
        )
        self.assertEqual(
            data["platform_permissions"],
            sorted(AccessPermission.objects.values_list("code", flat=True)),
        )
        self.assertIn("projects-view", data["platform_permissions"])
        self.assertIn("organizations-manage", data["platform_permissions"])

    def test_logout_blacklists_refresh_token(self):
        tokens = self.obtain_tokens()
        response = self.client.post(
            reverse("accounts:logout"),
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Logged out successfully.")
        self.assertIsNone(response.data["errors"])

        refresh_response = self.client.post(
            reverse("accounts:token_refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        self.assertEqual(
            refresh_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_refresh_rotates_and_blacklists_previous_refresh_token(self):
        tokens = self.obtain_tokens()
        response = self.client.post(
            reverse("accounts:token_refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Token refreshed.")
        self.assertNotEqual(response.data["data"]["refresh"], tokens["refresh"])
        self.assertIn("access", response.data["data"])

        reused_response = self.client.post(
            reverse("accounts:token_refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        self.assertEqual(
            reused_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_password_validators_reject_common_password(self):
        with self.assertRaises(DjangoValidationError):
            validate_password("password", get_user_model()(username=self.username))
