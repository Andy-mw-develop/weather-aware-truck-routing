"""
Django settings for the Weather-Aware Truck Routing API.

Every value that changes between environments (local / Render) is read from
environment variables. Locally they come from a `.env` file (see .env.example).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_list(name: str, default: str = "") -> list[str]:
    """Read a comma-separated env var as a list: "a,b" -> ["a", "b"]."""
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# --- Security ---------------------------------------------------------------
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "True") == "True"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# --- Apps -------------------------------------------------------------------
# This is an API-only project: no admin, no users, no templates.
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "routing",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  # must be first: adds CORS headers
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# We don't store anything yet, but Django expects a database setting.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# --- Django REST Framework ---------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "UNAUTHENTICATED_USER": None,  # no auth in this app
}

# --- CORS: which frontends may call this API ---------------------------------
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
if DEBUG:  # local development: any localhost port (Vite may pick 5174, 5175...)
    CORS_ALLOWED_ORIGIN_REGEXES = [r"^http://(localhost|127\.0\.0\.1):\d+$"]

# --- i18n / time ------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True  # all datetimes are timezone-aware (UTC internally)

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- External services -------------------------------------------------------
# OpenRouteService key (free at https://openrouteservice.org/dev/#/signup).
# If empty, the app falls back to the public OSRM demo server (car profile).
ORS_API_KEY = os.getenv("ORS_API_KEY", "")
HTTP_TIMEOUT_SECONDS = 20
