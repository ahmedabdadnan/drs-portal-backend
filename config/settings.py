import os
from pathlib import Path
from datetime import timedelta
import dj_database_url
from django.urls import reverse_lazy
from django.templatetags.static import static
from django.utils.translation import gettext_lazy as _
from dotenv import load_dotenv

from .template import TEMPLATE_CONFIG, THEME_LAYOUT_DIR, THEME_VARIABLES

load_dotenv()  # take environment variables from .env.

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.0/howto/deployment/checklist/


# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get("SECRET_KEY", default='')


# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get("DEBUG", 'True').lower() in ['true', 'yes', '1']
DATABASE_URL = os.environ.get("DATABASE_URL", "postgres://ai_user:strong_password@postgres:5432/ai_system")

# https://docs.djangoproject.com/en/dev/ref/settings/#allowed-hosts
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:5005",
    "http://127.0.0.1:5005",
]


# Current DJANGO_ENVIRONMENT
ENVIRONMENT = os.environ.get("DJANGO_ENVIRONMENT", default="local")


# Application definition

INSTALLED_APPS = [
    "unfold",
    "unfold.contrib.filters",  # optional, if special filters are needed
    "unfold.contrib.forms",  # optional, if special form elements are needed
    "unfold.contrib.inlines",  # optional, if special inlines are needed
    "unfold.contrib.import_export",  # optional, if django-import-export package is used
   # "unfold.contrib.guardian",  # optional, if django-guardian package is used
    "unfold.contrib.simple_history",  # optional, if django-simple-history package is used
    "unfold.contrib.location_field",  # optional, if django-location-field package is used
   # "unfold.contrib.constance",  # optional, if django-constance package is used
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",

    # - My Apps
    # -----------------------

    "core.apps.CoreConfig",
    "apps.departments",
    "apps.users",
    "apps.projects",
    "apps.documents",
    "apps.ingestion",
    "apps.ai_config",
    "apps.audit",
    "apps.companies",

    # - Packages
    # -----------------------

    # "simple_history",
    # "admin_extra_buttons",
    # "import_export"
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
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
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "config.context_processors.language_code",
                "config.context_processors.my_setting",
                "config.context_processors.get_cookie",
                "config.context_processors.environment",
            ],
            "libraries": {
                "theme": "web_project.template_tags.theme",
            },
            "builtins": [
                "django.templatetags.static",
                "web_project.template_tags.theme",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# https://docs.djangoproject.com/en/5.0/ref/settings/#databases

DATABASES = {
    "default": dj_database_url.config(
        default=DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True
    )
}


# Password validation
# https://docs.djangoproject.com/en/5.0/ref/settings/#auth-password-validators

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


# Internationalization
# https://docs.djangoproject.com/en/5.0/topics/i18n/

# Enable i18n and set the list of supported languages
LANGUAGES = [
    ("en", _("English")),
    ("fr", _("French")),
    ("ar", _("Arabic")),
    ("de", _("German")),
    # Add more languages as needed
]

# Set default language
# ! Make sure you have cleared the browser cache after changing the default language
LANGUAGE_CODE = "en"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True

LOCALE_PATHS = [
    BASE_DIR / "locale",
]
# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.0/howto/static-files/

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"


STATICFILES_DIRS = [
    BASE_DIR / "src" / "assets",
]

# Default URL on which Django application runs for specific environment
BASE_URL = os.environ.get("BASE_URL", default="http://127.0.0.1:8000")


# Default primary key field type
# https://docs.djangoproject.com/en/5.0/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Template Settings
# ------------------------------------------------------------------------------

THEME_LAYOUT_DIR = THEME_LAYOUT_DIR
TEMPLATE_CONFIG = TEMPLATE_CONFIG
THEME_VARIABLES = THEME_VARIABLES

# Your stuff...
# ------------------------------------------------------------------------------
CELERY_BROKER_URL = "redis://redis:6379/0"
CELERY_RESULT_BACKEND = "redis://redis:6379/0"
INGESTION_VAULT_MASTER_KEY = os.environ.get("INGESTION_VAULT_MASTER_KEY", "dev-only-change-me")
ORCHESTRATOR_URL = os.environ.get(
    "ORCHESTRATOR_URL", "http://fastapi-orchestrator.ai-orchestrator.svc.cluster.local:8000"
)
ORCHESTRATOR_INTERNAL_TOKEN = os.environ.get("ORCHESTRATOR_INTERNAL_TOKEN", "dev-internal-token")
ORCHESTRATOR_INTERNAL_TOKENS = [token.strip() for token in os.environ.get("ORCHESTRATOR_INTERNAL_TOKENS", "").split(",") if token.strip()]
# Reject bearer secrets shorter than this (0 = disabled). Mitigates accidental weak static tokens in prod.
ORCHESTRATOR_INTERNAL_TOKEN_MIN_LENGTH = int(os.environ.get("ORCHESTRATOR_INTERNAL_TOKEN_MIN_LENGTH", "12"))
# DRF throttle for /api/v1/ai-config/* internal routes (IP-based). Use "0", "off", or "none" to disable.
INTERNAL_AI_CONFIG_THROTTLE_RATE = os.environ.get("INTERNAL_AI_CONFIG_THROTTLE_RATE", "3000/min")
FIELD_ENCRYPTION_KEY = os.environ.get("FIELD_ENCRYPTION_KEY", "6M3clE6YfIg7J3lCNfZ_OZxQ4GzQ6k2gXUhtX6FaVnY=")

AUTH_USER_MODEL = "users.User"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.users.authentication.VersionedJWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": False,
    "UPDATE_LAST_LOGIN": True,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "AI Portal API",
    "DESCRIPTION": "JWT and RBAC-protected API for AI Portal",
    "VERSION": "1.0.0",
    "DISABLE_ERRORS_AND_WARNINGS": True,
}

UNFOLD = {
    "SITE_TITLE": _("AI Portal — Authority System"),
    "SITE_HEADER": _("AI Portal"),
    "SITE_SUBHEADER": _("Document Intelligence & Governance"),
    "SITE_SYMBOL": "shield",
    "SITE_URL": "/",
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": False,
    "SHOW_BACK_BUTTON": True,
    "ENVIRONMENT": "config.utils.get_environment_name",
    "THEME": None,
    "DASHBOARD_CALLBACK": "core.dashboard.dashboard_callback",
    "LOGIN": {"image": lambda request: static("admin/img/login-bg.jpg")},
    "BORDER_RADIUS": "6px",
    "SIDEBAR": {
        "show_search": True,
        "command_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": _("Dashboard"),
                "separator": True,
                "collapsible": False,
                "items": [{"title": _("Home"), "icon": "dashboard", "link": reverse_lazy("admin:index")}],
            },
            {
                "title": _("Identity & Access"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": _("Users"), "icon": "person", "link": reverse_lazy("admin:users_user_changelist")},
                    {"title": _("Departments"), "icon": "apartment", "link": reverse_lazy("admin:departments_department_changelist")},
                ],
            },
            {
                "title": _("RBAC"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": _("Roles"), "icon": "shield", "link": reverse_lazy("admin:users_role_changelist")},
                    {"title": _("Permissions"), "icon": "lock", "link": reverse_lazy("admin:users_permission_changelist")},
                    {"title": _("Role Assignments"), "icon": "assignment_ind", "link": reverse_lazy("admin:users_roleassignment_changelist")},
                ],
            },
            {
                "title": _("Companies"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": _("Companies"), "icon": "business", "link": reverse_lazy("admin:companies_company_changelist")},
                    {"title": _("Memberships"), "icon": "group", "link": reverse_lazy("admin:companies_companymembership_changelist")},
                    {"title": _("Cert Types"), "icon": "verified", "link": reverse_lazy("admin:companies_certificationtype_changelist")},
                    {"title": _("Certifications"), "icon": "workspace_premium", "link": reverse_lazy("admin:companies_companycertification_changelist")},
                ],
            },
            {
                "title": _("Projects"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": _("Projects"), "icon": "folder_open", "link": reverse_lazy("admin:projects_project_changelist")},
                    {"title": _("Project Memberships"), "icon": "group_work", "link": reverse_lazy("admin:projects_projectmembership_changelist")},
                    {"title": _("Company Access"), "icon": "share", "link": reverse_lazy("admin:projects_projectcompanyaccess_changelist")},
                ],
            },
            {
                "title": _("Document Management"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": _("Documents"), "icon": "description", "link": reverse_lazy("admin:documents_document_changelist")},
                    {"title": _("Versions"), "icon": "history", "link": reverse_lazy("admin:documents_documentversion_changelist")},
                    {"title": _("Chunks"), "icon": "view_module", "link": reverse_lazy("admin:documents_documentchunk_changelist")},
                    {"title": _("Categories"), "icon": "category", "link": reverse_lazy("admin:documents_category_changelist")},
                    {"title": _("Tags"), "icon": "label", "link": reverse_lazy("admin:documents_tag_changelist")},
                ],
            },
            {
                "title": _("Ingestion Pipeline"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": _("Data Sources"), "icon": "hub", "link": reverse_lazy("admin:ingestion_datasource_changelist")},
                    {"title": _("Vault Entries"), "icon": "key", "link": reverse_lazy("admin:ingestion_secretvaultentry_changelist")},
                    {"title": _("Source Sync Jobs"), "icon": "sync", "link": reverse_lazy("admin:ingestion_sourcesyncjob_changelist")},
                    {"title": _("Source Items"), "icon": "dataset", "link": reverse_lazy("admin:ingestion_sourceitem_changelist")},
                    {
                        "title": _("Ingestion Jobs"),
                        "icon": "manufacturing",
                        "link": reverse_lazy("admin:ingestion_ingestionjob_changelist"),
                        "badge": "apps.ingestion.admin_utils.get_active_jobs_badge",
                        "badge_variant": "info",
                    },
                    {
                        "title": _("Dead Letters"),
                        "icon": "report_problem",
                        "link": lambda request: f"{reverse_lazy('admin:ingestion_ingestionjob_changelist')}?is_dead_letter__exact=1",
                        "badge": "apps.ingestion.admin_utils.get_dead_letter_badge",
                        "badge_variant": "danger",
                    },
                    {"title": _("Pipeline Config"), "icon": "tune", "link": reverse_lazy("admin:ingestion_ingestionpipelineconfig_changelist")},
                ],
            },
            {
                "title": _("AI Configuration"),
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": _("Model Providers"), "icon": "dns", "link": reverse_lazy("admin:ai_config_modelprovider_changelist")},
                    {"title": _("Model Registry"), "icon": "smart_toy", "link": reverse_lazy("admin:ai_config_modelregistration_changelist")},
                    {"title": _("Orchestrator Config"), "icon": "tune", "link": reverse_lazy("admin:ai_config_orchestratorconfig_changelist")},
                    {
                        "title": _("Agents"),
                        "icon": "support_agent",
                        "link": reverse_lazy("admin:ai_config_agentdefinition_changelist"),
                        "badge": "apps.ai_config.admin_utils.get_pending_sync_badge",
                        "badge_variant": "warning",
                    },
                    {"title": _("Request Logs"), "icon": "monitoring", "link": reverse_lazy("admin:ai_config_orchestratorrequestlog_changelist")},
                ],
            },
        ],
    },
    "TABS": [
        {
            "models": ["companies.company", "companies.companymembership", "companies.certificationtype", "companies.companycertification"],
            "items": [
                {"title": _("Companies"), "icon": "business", "link": reverse_lazy("admin:companies_company_changelist")},
                {"title": _("Memberships"), "icon": "group", "link": reverse_lazy("admin:companies_companymembership_changelist")},
                {"title": _("Cert Types"), "icon": "verified", "link": reverse_lazy("admin:companies_certificationtype_changelist")},
                {"title": _("Certifications"), "icon": "workspace_premium", "link": reverse_lazy("admin:companies_companycertification_changelist")},
            ],
        },
        {
            "models": ["projects.project", "projects.projectmembership", "projects.projectcompanyaccess"],
            "items": [
                {"title": _("Projects"), "icon": "folder_open", "link": reverse_lazy("admin:projects_project_changelist")},
                {"title": _("Members"), "icon": "group_work", "link": reverse_lazy("admin:projects_projectmembership_changelist")},
                {"title": _("Company Access"), "icon": "share", "link": reverse_lazy("admin:projects_projectcompanyaccess_changelist")},
            ],
        },
        {
            "models": [
                "ai_config.modelprovider",
                "ai_config.modelregistration",
                "ai_config.orchestratorconfig",
                "ai_config.agentdefinition",
                "ai_config.orchestratorrequestlog",
            ],
            "items": [
                {"title": _("Providers"), "icon": "dns", "link": reverse_lazy("admin:ai_config_modelprovider_changelist")},
                {"title": _("Models"), "icon": "smart_toy", "link": reverse_lazy("admin:ai_config_modelregistration_changelist")},
                {"title": _("Config"), "icon": "tune", "link": reverse_lazy("admin:ai_config_orchestratorconfig_changelist")},
                {"title": _("Agents"), "icon": "support_agent", "link": reverse_lazy("admin:ai_config_agentdefinition_changelist")},
                {"title": _("Logs"), "icon": "monitoring", "link": reverse_lazy("admin:ai_config_orchestratorrequestlog_changelist")},
            ],
        },
    ],
}
