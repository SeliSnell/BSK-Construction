from datetime import timedelta
import os
from pathlib import Path
import warnings

from config.security import validate_deployment_security


BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "local-development-only-do-not-use-in-production",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() in {"1", "true", "yes"}
ALLOW_PUBLIC_SIGNUP = os.environ.get(
    "ALLOW_PUBLIC_SIGNUP", "false"
).lower() in {"1", "true", "yes"}
ALLOW_PUBLIC_SIGNUP_TESTING = os.environ.get(
    "DJANGO_ALLOW_PUBLIC_SIGNUP_TESTING", "false"
).lower() in {"1", "true", "yes"}
if not DEBUG and ALLOW_PUBLIC_SIGNUP and ALLOW_PUBLIC_SIGNUP_TESTING:
    warnings.warn(
        "Public self-registration testing mode is enabled; disable it before real production use.",
        RuntimeWarning,
        stacklevel=1,
    )
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "apps.accounts.apps.AccountsConfig",
    "apps.organizations.apps.OrganizationsConfig",
    "apps.audit.apps.AuditConfig",
    "apps.projects.apps.ProjectsConfig",
    "apps.site_operations.apps.SiteOperationsConfig",
    "apps.workforce.apps.WorkforceConfig",
    "apps.contractors.apps.ContractorsConfig",
    "apps.procurement.apps.ProcurementConfig",
    "apps.inventory.apps.InventoryConfig",
    "apps.finance.apps.FinanceConfig",
    "apps.issues.apps.IssuesConfig",
    "apps.quality.apps.QualityConfig",
    "apps.documents.apps.DocumentsConfig",
    "apps.reporting.apps.ReportingConfig",
    "apps.investor_relations.apps.InvestorRelationsConfig",
]

REST_FRAMEWORK = {
    # The reporting API uses `format` to select a downloadable file type. Leave
    # DRF's query-string renderer override disabled so `?format=pdf|xlsx` reaches
    # the view instead of triggering a renderer lookup and a 404.
    "URL_FORMAT_OVERRIDE": None,
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "EXCEPTION_HANDLER": "config.api.exceptions.api_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "config.api.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_RATES": {
        "registration": "10/hour",
        "login": "10/minute",
        "token_refresh": "60/minute",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

MIDDLEWARE = [
    "config.request_context.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DB_ENGINE = os.environ.get("DB_ENGINE", "sqlite").lower()
if DB_ENGINE == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "bsk_city"),
            "USER": os.environ.get("DB_USER", "bsk_city"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
        }
    }
elif DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    raise ValueError("DB_ENGINE must be either 'sqlite' or 'postgresql'.")

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Accra"
USE_I18N = True
USE_TZ = True

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
ALLOW_INSECURE_HTTP_TESTING = os.environ.get(
    "DJANGO_ALLOW_INSECURE_HTTP_TESTING", "false"
).lower() in {"1", "true", "yes"}
if ALLOW_INSECURE_HTTP_TESTING:
    warnings.warn(
        "HTTP testing mode is enabled; do not use real credentials or operational data.",
        RuntimeWarning,
        stacklevel=1,
    )
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not DEBUG and not ALLOW_INSECURE_HTTP_TESTING
SESSION_COOKIE_SECURE = not DEBUG and not ALLOW_INSECURE_HTTP_TESTING
CSRF_COOKIE_SECURE = not DEBUG and not ALLOW_INSECURE_HTTP_TESTING
SECURE_HSTS_SECONDS = (
    0
    if DEBUG or ALLOW_INSECURE_HTTP_TESTING
    else int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

DJANGO_LOG_LEVEL = os.environ.get("DJANGO_LOG_LEVEL", "INFO").upper()
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_id": {"()": "config.request_context.RequestIdFilter"},
    },
    "formatters": {
        "console": {
            "format": "%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s",
            "datefmt": "%Y-%m-%dT%H:%M:%S%z",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "console",
            "filters": ["request_id"],
        },
    },
    "root": {"handlers": ["console"], "level": DJANGO_LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.server": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "config.api": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "config.health": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "config.requests": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

CELERY_BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL",
    os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
)
CELERY_RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND",
    os.environ.get("REDIS_URL", "redis://localhost:6379/1"),
)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

if DEBUG:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "bsk-city-local-throttles",
        }
    }
else:
    DJANGO_CACHE_URL = os.environ.get("DJANGO_CACHE_URL", "").strip()
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": DJANGO_CACHE_URL,
        }
    }

STATIC_URL = "static/"
STATIC_ROOT = Path(os.environ.get("DJANGO_STATIC_ROOT", str(BASE_DIR / "staticfiles")))
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(
    os.environ.get("DJANGO_MEDIA_ROOT", str(BASE_DIR / "media"))
)
MAX_UPLOAD_SIZE_BYTES = int(
    os.environ.get("MAX_UPLOAD_SIZE_BYTES", str(10 * 1024 * 1024))
)
if MAX_UPLOAD_SIZE_BYTES < 1:
    raise ValueError("MAX_UPLOAD_SIZE_BYTES must be positive.")

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        "OPTIONS": {
            "file_permissions_mode": 0o644,
            "directory_permissions_mode": 0o755,
        },
    },
}
FILE_UPLOAD_PERMISSIONS = 0o640
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

validate_deployment_security(
    debug=DEBUG,
    secret_key=SECRET_KEY,
    allow_public_signup=ALLOW_PUBLIC_SIGNUP,
    allow_public_signup_testing=ALLOW_PUBLIC_SIGNUP_TESTING,
    database_password=(
        DATABASES["default"].get("PASSWORD", "") if DB_ENGINE == "postgresql" else ""
    ),
    allowed_hosts=ALLOWED_HOSTS,
    cache_url=os.environ.get("DJANGO_CACHE_URL", "").strip(),
)
