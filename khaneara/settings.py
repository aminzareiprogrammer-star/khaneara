
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
import mimetypes

mimetypes.add_type("text/javascript", ".js", strict=True)
BASE_DIR = Path(__file__).resolve().parent.parent


# --------------------------------------------------
# Environment variables
# --------------------------------------------------

def env_bool(name, default=False):
    return os.environ.get(
        name, str(default)
    ).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [
        item.strip()
        for item in os.environ.get(name, default).split(",")
        if item.strip()
    ]


# --------------------------------------------------
# Security
# --------------------------------------------------

DEBUG = env_bool("DJANGO_DEBUG", True)

_DEV_KEY = "dev-only-insecure-key-change-me"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", _DEV_KEY)

if not DEBUG and SECRET_KEY == _DEV_KEY:
    raise ImproperlyConfigured(
        "در حالت production باید DJANGO_SECRET_KEY تنظیم شود."
    )

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,testserver"
)

CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS"
)


# --------------------------------------------------
# Applications
# --------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "accounts",
    "shop",
    "pages",
]


# --------------------------------------------------
# Middleware
# --------------------------------------------------

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# --------------------------------------------------
# URL configuration
# --------------------------------------------------

ROOT_URLCONF = "khaneara.urls"

WSGI_APPLICATION = "khaneara.wsgi.application"


# --------------------------------------------------
# Templates
# --------------------------------------------------

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "shop.context_processors.boot",
            ],
        },
    },
]


# --------------------------------------------------
# Database
# --------------------------------------------------


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'khaneara_db',
        'USER': 'postgres',
        'PASSWORD': 'Amin@123456',
        'HOST': '127.0.0.1',
        'PORT': '5432',
    }
}



# --------------------------------------------------
# Custom User & Authentication
# --------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "accounts.backends.IdentifierBackend",
]

LOGIN_URL = "accounts:auth"
LOGIN_REDIRECT_URL = "shop:home"
LOGOUT_REDIRECT_URL = "shop:home"


# --------------------------------------------------
# Password validation
# --------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# --------------------------------------------------
# Language & Time
# --------------------------------------------------

LANGUAGE_CODE = "fa"

TIME_ZONE = "Asia/Tehran"

USE_I18N = True

USE_TZ = True


# --------------------------------------------------
# Static & Media
# --------------------------------------------------

STATIC_URL = "/static/"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"

MEDIA_ROOT = BASE_DIR / "media"


# --------------------------------------------------
# Default primary key
# --------------------------------------------------

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --------------------------------------------------
# Sessions
# --------------------------------------------------

SESSION_COOKIE_AGE = 60 * 60 * 24 * 30

SESSION_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = "Lax"


# --------------------------------------------------
# Email
# --------------------------------------------------

if DEBUG and not os.environ.get("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)

DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL",
    "خانه‌آرا <no-reply@khaneara.local>"
)


# --------------------------------------------------
# Production Security
# --------------------------------------------------

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    SECURE_HSTS_SECONDS = int(
        os.environ.get("DJANGO_HSTS_SECONDS", "0")
    )

    SECURE_CONTENT_TYPE_NOSNIFF = True

    if env_bool("DJANGO_BEHIND_PROXY", False):
        SECURE_PROXY_SSL_HEADER = (
            "HTTP_X_FORWARDED_PROTO",
            "https"
        )


# --------------------------------------------------
# Shop Configuration
# --------------------------------------------------

SHOP = {
    "SHIPPING_FLAT": int(
        os.environ.get("SHOP_SHIPPING_FLAT", "300000")
    ),

    "FREE_SHIPPING_OVER": int(
        os.environ.get("SHOP_FREE_SHIPPING_OVER", "15000000")
    ),

    "MAX_QTY_PER_LINE": 20,
}


# --------------------------------------------------
# Payment Gateway
# --------------------------------------------------

PAYMENT_GATEWAY = os.environ.get(
    "PAYMENT_GATEWAY",
    "sandbox"
)

PAYMENT_ALLOW_SANDBOX = env_bool(
    "PAYMENT_ALLOW_SANDBOX",
    DEBUG
)

ZARINPAL_MERCHANT_ID = os.environ.get(
    "ZARINPAL_MERCHANT_ID",
    ""
)

ZARINPAL_SANDBOX = env_bool(
    "ZARINPAL_SANDBOX",
    False
)
