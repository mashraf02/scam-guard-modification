"""Shared settings. Environment-specific overrides live in dev.py / prod.py."""
import os
import sys
from datetime import timedelta
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
# Tests never read .env: real API keys must not leak into (or be used by) the test suite.
if not (len(sys.argv) > 1 and sys.argv[1] == "test"):
    load_dotenv(BASE_DIR.parent / ".env")
    load_dotenv(BASE_DIR / ".env")


def env(key, default=None):
    return os.getenv(key, default)


def env_bool(key, default=False):
    return str(os.getenv(key, str(default))).lower() in {"1", "true", "yes", "on"}


def env_list(key, default=""):
    return [x.strip() for x in os.getenv(key, default).split(",") if x.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "drf_spectacular",
    "apps.core",
    "apps.accounts",
    "apps.site_config",
    "apps.intelligence",
    "apps.reports",
    "apps.community",
    "apps.moderation",
    "apps.notifications",
    "apps.analytics",
    "apps.awareness",
    "apps.recovery",
    "apps.news",
    "apps.video",
    "apps.integrations",
    "apps.ai_assistant",
    "apps.sources",
    "apps.classifier",
    "apps.scams",
    "apps.collector",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.RequestIdMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
AUTH_USER_MODEL = "accounts.User"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {
    "default": dj_database_url.parse(
        env("DATABASE_URL", f"sqlite:///{BASE_DIR / 'db.sqlite3'}"), conn_max_age=60
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", BASE_DIR / "media"))
# Private evidence is never served by the web server; access goes through signed, permission-checked URLs.
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", BASE_DIR / "private_media"))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
UPLOAD_LIMITS_MB = {"image": 8, "video": 40, "document": 10}
VIDEO_MAX_SECONDS = int(env("VIDEO_MAX_SECONDS", "90"))
EVIDENCE_URL_TTL_SECONDS = 300
CLAMAV_HOST = env("CLAMAV_HOST", "")
CLAMAV_PORT = int(env("CLAMAV_PORT", "3310"))

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:5173")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("rest_framework_simplejwt.authentication.JWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticatedOrReadOnly",),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 12,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min", "user": "300/min",
        "auth": "10/min", "submit": "20/hour", "guest_submit": "5/hour", "ai": "20/min",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}
REFRESH_COOKIE = {"key": "sg_refresh", "path": "/api/v1/auth/", "httponly": True, "samesite": "Lax", "secure": False}

SPECTACULAR_SETTINGS = {
    "TITLE": "ScamGuard API",
    "DESCRIPTION": "Bangladesh scam intelligence, community reporting and recovery guidance.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# Shared cache: connector locks, per-host rate limits and robots.txt cache must be shared by every worker.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": env("REDIS_URL"),
                      "KEY_PREFIX": "sg"}} if env("REDIS_URL", "") else {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "scamguard"}}
CELERY_BROKER_URL = env("REDIS_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env("REDIS_URL", "redis://localhost:6379/0")
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = False
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    "dispatch-due-jobs": {"task": "apps.integrations.tasks.dispatch_due_jobs", "schedule": 60.0},
    "dispatch-due-connectors": {"task": "apps.collector.tasks.dispatch_due_connectors", "schedule": 60.0},
    "retry-unprocessed-submissions": {"task": "apps.scams.tasks.retry_unprocessed_submissions", "schedule": 600.0},
    "recover-stale-collector-runs": {"task": "apps.collector.tasks.recover_stale_runs", "schedule": 900.0},
    "share-alerts-to-facebook-page": {"task": "apps.sources.tasks.share_to_facebook", "schedule": 3600.0},
}
# Celery keeps the schedule in code and each connector's next_run_at in PostgreSQL,
# so monitoring resumes automatically after a restart.
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "ScamGuard <no-reply@scamguard.local>")
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:5173")

AI_PROVIDER = env("AI_PROVIDER", "anthropic")  # anthropic | ollama | none
OLLAMA_URL = env("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = env("OLLAMA_MODEL", "qwen2.5:7b")
# Fernet key for API credentials entered in the admin. Generate with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
CREDENTIALS_ENCRYPTION_KEY = env("CREDENTIALS_ENCRYPTION_KEY", "")
CLASSIFIER_MODEL_DIR = Path(env("CLASSIFIER_MODEL_DIR", BASE_DIR / "classifier_models"))
CONNECTOR_ALERT_AFTER_FAILURES = int(env("CONNECTOR_ALERT_AFTER_FAILURES", "3"))
# Every collecting connector runs at least this often (minutes). Default: hourly.
COLLECTION_INTERVAL_MINUTES = int(env("COLLECTION_INTERVAL_MINUTES", "60"))
# Sharing to ScamGuard's own Facebook Page (needs META_PAGE_ID + META_PAGE_ACCESS_TOKEN)
META_PAGE_MAX_POSTS_PER_DAY = int(env("META_PAGE_MAX_POSTS_PER_DAY", "6"))
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = env("ANTHROPIC_MODEL", "claude-haiku-5-5")
YOUTUBE_API_KEY = env("YOUTUBE_API_KEY", "")

STATS_MIN_GROUP_SIZE = int(env("STATS_MIN_GROUP_SIZE", "3"))

USE_S3 = env_bool("USE_S3", False)
if USE_S3:
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": {
            "bucket_name": env("S3_PUBLIC_BUCKET"), "endpoint_url": env("S3_ENDPOINT_URL") or None,
            "querystring_auth": False, "default_acl": None}},
        "private": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": {
            "bucket_name": env("S3_PRIVATE_BUCKET"), "endpoint_url": env("S3_ENDPOINT_URL") or None,
            "querystring_auth": True, "querystring_expire": EVIDENCE_URL_TTL_SECONDS, "default_acl": "private"}},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "private": {"BACKEND": "django.core.files.storage.FileSystemStorage",
                    "OPTIONS": {"location": str(PRIVATE_MEDIA_ROOT), "base_url": None}},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "apps.core.logging.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {"django.server": {"level": "WARNING"}},
}
