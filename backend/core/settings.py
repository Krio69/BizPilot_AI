import os
import sys
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")


def env(name, default=""):
    """An environment value; an empty one counts as not set."""
    return os.getenv(name, "").strip() or default


def env_bool(name, default=False):
    return env(name, str(default)).lower() in ("1", "true", "yes")


def env_list(name, default=""):
    return [item.strip().rstrip("/") for item in env(name, default).split(",") if item.strip()]


# Vercel sets these when "system environment variables" are exposed to the project.
ON_VERCEL = bool(env("VERCEL") or env("VERCEL_ENV"))
# The hostnames Vercel gave this deployment, so no deployment URL has to be written into the code.
VERCEL_HOSTS = [host for host in (env(name) for name in (
    "VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL")) if host] if ON_VERCEL else []

# A deployed site never shows debug pages, even if DEBUG=true was copied from a local .env.
DEBUG = env_bool("DEBUG") and (not ON_VERCEL or env("VERCEL_ENV") == "development")
TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not (DEBUG or TESTING):
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY when DEBUG is false.")
    SECRET_KEY = "development-only-change-this-key"
elif not (DEBUG or TESTING) and (len(SECRET_KEY) < 40 or SECRET_KEY.startswith("replace-")):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a long random value in production.")

ALLOWED_HOSTS = list(dict.fromkeys(
    env_list("ALLOWED_HOSTS", "" if ON_VERCEL else "localhost,127.0.0.1") + VERCEL_HOSTS))

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "core",
]
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
SERVE_FRONTEND = env_bool("SERVE_FRONTEND") and not ON_VERCEL  # Vercel serves the frontend itself
# The Django admin has no login rate limit, so it is off in production unless asked for.
ADMIN_SITE_ENABLED = env_bool("DJANGO_ADMIN_ENABLED", DEBUG or TESTING)

if find_spec("whitenoise"):
    MIDDLEWARE.insert(MIDDLEWARE.index("core.middleware.SecurityHeadersMiddleware") + 1,
                      "whitenoise.middleware.WhiteNoiseMiddleware")
if SERVE_FRONTEND:
    if not find_spec("whitenoise") or not (FRONTEND_DIST / "index.html").is_file():
        raise ImproperlyConfigured("SERVE_FRONTEND needs whitenoise installed and a built frontend (npm run build).")
    WHITENOISE_ROOT = FRONTEND_DIST

ROOT_URLCONF = "core.urls"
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
            ]
        },
    }
]
WSGI_APPLICATION = "core.wsgi.application"

# POSTGRES_URL is the other name the Vercel database integrations use.
database_url = env("DATABASE_URL") or env("POSTGRES_URL")
if database_url:
    url = urlparse(database_url)
    if url.scheme not in ("postgres", "postgresql") or not url.hostname:
        raise ImproperlyConfigured("DATABASE_URL must look like postgresql://user:password@host/database")
    options = {k: v[0] for k, v in parse_qs(url.query).items()}
    if ON_VERCEL or url.hostname.endswith(".neon.tech"):
        options.setdefault("sslmode", "require")
    options.setdefault("connect_timeout", "10")
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(url.path.lstrip("/")),
            "USER": unquote(url.username or ""),
            "PASSWORD": unquote(url.password or ""),
            "HOST": url.hostname,
            "PORT": url.port or 5432,
            # Serverless instances are frozen between requests, so they must not hold connections open.
            "CONN_MAX_AGE": 0 if ON_VERCEL else 60,
            "CONN_HEALTH_CHECKS": True,
            # Connection poolers in transaction mode (Neon "-pooler" hosts) cannot keep cursors.
            "DISABLE_SERVER_SIDE_CURSORS": ON_VERCEL or "-pooler" in url.hostname,
            "OPTIONS": options,
        }
    }
elif ON_VERCEL:
    raise ImproperlyConfigured("Set DATABASE_URL. Vercel's filesystem is temporary, so SQLite cannot be used.")
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.getenv("SQLITE_PATH") or BASE_DIR / "db.sqlite3",
        }
    }

# Rate limits are counted in the cache. Vercel runs many short-lived instances, so the count has to be
# shared through the database. Create the table once: manage.py createcachetable bizpilot_cache
if ON_VERCEL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "bizpilot_cache"}}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "core.authentication.ExpiringTokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PARSER_CLASSES": [
        "core.parsers.ObjectJSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    # Number of reverse proxies in front of Django. With 0, a client-sent X-Forwarded-For header
    # is ignored, so it cannot be used to dodge the login rate limit.
    "NUM_PROXIES": int(env("NUM_PROXIES", "1" if ON_VERCEL else "0")),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 100,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "user": "300/min",
        "auth": env("AUTH_THROTTLE", "10/min"),
        "advisor": env("ADVISOR_THROTTLE", "15/min"),
        "advisor_day": env("ADVISOR_DAILY_LIMIT", "200/day"),
    },
}
if not DEBUG:
    REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = ["rest_framework.renderers.JSONRenderer"]

TOKEN_TTL_HOURS = int(env("TOKEN_TTL_HOURS", "72"))

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "" if ON_VERCEL else "http://localhost:5173")
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(env_list("CSRF_TRUSTED_ORIGINS") + [f"https://{h}" for h in VERCEL_HOSTS]))
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:5173").rstrip("/")
if ON_VERCEL and env("VERCEL_PROJECT_PRODUCTION_URL") and urlparse(FRONTEND_URL).hostname in ("localhost", "127.0.0.1"):
    FRONTEND_URL = f"https://{env('VERCEL_PROJECT_PRODUCTION_URL')}"  # keeps emailed links usable

# Without SMTP settings, emails are printed in the Django console (local development). On Vercel they are
# dropped instead, because a printed password-reset link in the server logs would open the account.
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else f"django.core.mail.backends.{'dummy' if ON_VERCEL else 'console'}.EmailBackend"
)
EMAIL_TIMEOUT = 15  # a mail server that does not answer must not hang a request
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "no-reply@localhost")

FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 8 * 60 * 60
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
if not DEBUG and not TESTING:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = int(env("SECURE_HSTS_SECONDS", "3600"))
    if ON_VERCEL or env_bool("TRUST_PROXY_SSL_HEADER"):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "CRITICAL" if TESTING else "INFO"},
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kathmandu"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if TESTING:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # speed only
