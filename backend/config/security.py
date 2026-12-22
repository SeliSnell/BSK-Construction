DEVELOPMENT_SECRET_KEY = "local-development-only-do-not-use-in-production"
DEVELOPMENT_DATABASE_PASSWORD = "bsk-city-dev-password"


def validate_deployment_security(
    *,
    debug: bool,
    secret_key: str,
    allow_public_signup: bool,
    database_password: str,
    allowed_hosts: list[str],
    cache_url: str,
    allow_public_signup_testing: bool = False,
) -> None:
    """Fail closed on local-only settings when Django debug mode is disabled."""
    if debug:
        return

    if (
        secret_key == DEVELOPMENT_SECRET_KEY
        or len(secret_key) < 50
        or len(set(secret_key)) < 5
    ):
        raise RuntimeError(
            "Set DJANGO_SECRET_KEY to a unique random value of at least 50 characters."
        )
    if allow_public_signup and not allow_public_signup_testing:
        raise RuntimeError(
            "Disable ALLOW_PUBLIC_SIGNUP outside trusted development environments."
        )
    if database_password in {"", DEVELOPMENT_DATABASE_PASSWORD}:
        raise RuntimeError(
            "Set POSTGRES_PASSWORD to a non-development value before deployment."
        )
    if not allowed_hosts or "*" in allowed_hosts:
        raise RuntimeError(
            "Set DJANGO_ALLOWED_HOSTS to explicit deployment hostnames."
        )
    if not cache_url:
        raise RuntimeError(
            "Set DJANGO_CACHE_URL to shared Redis for production API throttling."
        )
