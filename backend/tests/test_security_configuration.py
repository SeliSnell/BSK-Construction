from django.test import SimpleTestCase

from config.security import validate_deployment_security


class DeploymentSecurityConfigurationTests(SimpleTestCase):
    def validate(self, **overrides):
        values = {
            "debug": False,
            "secret_key": "AaBbCc123!" * 5,
            "allow_public_signup": False,
            "database_password": "unique-production-db-password",
            "allowed_hosts": ["api.example.test"],
            "cache_url": "redis://cache.example.test:6379/2",
        }
        values.update(overrides)
        return validate_deployment_security(**values)

    def test_accepts_explicit_production_secrets_and_hosts(self):
        self.assertIsNone(self.validate())

    def test_rejects_short_or_reused_secret(self):
        for secret in (
            "local-development-only-do-not-use-in-production",
            "short-secret",
            "x" * 60,
        ):
            with self.subTest(secret=secret), self.assertRaisesMessage(
                RuntimeError,
                "DJANGO_SECRET_KEY",
            ):
                self.validate(secret_key=secret)

    def test_rejects_self_registration_in_production(self):
        with self.assertRaisesMessage(RuntimeError, "ALLOW_PUBLIC_SIGNUP"):
            self.validate(allow_public_signup=True)

    def test_allows_self_registration_only_with_testing_override(self):
        self.assertIsNone(
            self.validate(
                allow_public_signup=True,
                allow_public_signup_testing=True,
            )
        )

    def test_rejects_local_database_password_in_production(self):
        for password in ("", "bsk-city-dev-password"):
            with self.subTest(password=password), self.assertRaisesMessage(
                RuntimeError,
                "POSTGRES_PASSWORD",
            ):
                self.validate(database_password=password)

    def test_rejects_wildcard_or_missing_hosts_in_production(self):
        for hosts in ([], ["*"]):
            with self.subTest(hosts=hosts), self.assertRaisesMessage(
                RuntimeError,
                "DJANGO_ALLOWED_HOSTS",
            ):
                self.validate(allowed_hosts=hosts)

    def test_rejects_missing_shared_cache_in_production(self):
        with self.assertRaisesMessage(RuntimeError, "DJANGO_CACHE_URL"):
            self.validate(cache_url="")

    def test_allows_documented_local_development_settings(self):
        self.assertIsNone(
            self.validate(
                debug=True,
                secret_key="local-development-only-do-not-use-in-production",
                allow_public_signup=True,
                database_password="bsk-city-dev-password",
                allowed_hosts=["*"],
            )
        )
