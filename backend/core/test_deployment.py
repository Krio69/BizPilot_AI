"""Production settings as Vercel would load them. Each case starts a fresh Python process."""
import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BACKEND = Path(__file__).resolve().parent.parent
SITE = "bizpilot.example.app"
PROBE = """
import json, django
django.setup()
from django.conf import settings as s
from django.test import Client
client = Client()
get = lambda host, **extra: client.get("/api/auth/me/", HTTP_HOST=host, **extra).status_code
db = s.DATABASES["default"]
print(json.dumps({
    "debug": s.DEBUG, "hosts": s.ALLOWED_HOSTS, "engine": db["ENGINE"], "options": db.get("OPTIONS", {}),
    "max_age": db.get("CONN_MAX_AGE"), "cache": s.CACHES["default"]["BACKEND"], "email": s.EMAIL_BACKEND,
    "frontend": s.FRONTEND_URL, "cors": s.CORS_ALLOWED_ORIGINS, "proxies": s.REST_FRAMEWORK["NUM_PROXIES"],
    "https": get("%(site)s", HTTP_X_FORWARDED_PROTO="https"), "http": get("%(site)s"),
    "unknown": get("attacker.example", HTTP_X_FORWARDED_PROTO="https"),
}))
""" % {"site": SITE}

# Every name the settings read, emptied so that a developer's .env cannot change the result.
BLANK = dict.fromkeys((
    "DEBUG", "ALLOWED_HOSTS", "DATABASE_URL", "POSTGRES_URL", "CORS_ALLOWED_ORIGINS", "CSRF_TRUSTED_ORIGINS",
    "FRONTEND_URL", "DJANGO_ADMIN_ENABLED", "SECURE_SSL_REDIRECT", "SECURE_HSTS_SECONDS", "SERVE_FRONTEND",
    "EMAIL_HOST", "EMAIL_PORT", "NUM_PROXIES", "TRUST_PROXY_SSL_HEADER", "VERCEL", "VERCEL_ENV", "VERCEL_URL",
    "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL",
), "")
VERCEL = {
    "VERCEL": "1", "VERCEL_ENV": "production", "VERCEL_PROJECT_PRODUCTION_URL": SITE,
    "DJANGO_SECRET_KEY": "x1" * 30,
    "DATABASE_URL": "postgresql://user:secret@ep-test-pooler.neon.tech/bizpilot",
}


def load(**values):
    env = {**os.environ, **BLANK, "DJANGO_SETTINGS_MODULE": "core.settings", **values}
    return subprocess.run([sys.executable, "-c", PROBE], cwd=BACKEND, env=env, capture_output=True, text=True,
                          timeout=120)


class VercelSettingsTests(SimpleTestCase):
    def test_deployment_is_safe_without_extra_variables(self):
        # DEBUG=true and localhost values are what a copied .env example would bring along.
        result = load(**VERCEL, DEBUG="true", FRONTEND_URL="http://localhost:5173", EMAIL_PORT="")
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        data = json.loads(result.stdout.splitlines()[-1])
        self.assertFalse(data["debug"])
        self.assertEqual(data["hosts"], [SITE])
        self.assertEqual(data["engine"], "django.db.backends.postgresql")
        self.assertEqual(data["options"]["sslmode"], "require")
        self.assertEqual(data["max_age"], 0)
        self.assertIn("DatabaseCache", data["cache"])
        self.assertIn("dummy", data["email"])
        self.assertEqual(data["frontend"], f"https://{SITE}")
        self.assertEqual(data["cors"], [])
        self.assertEqual(data["proxies"], 1)
        # 401: reached the API. A forwarded HTTPS request must not be redirected again.
        self.assertEqual((data["https"], data["http"], data["unknown"]), (401, 301, 400))

    def test_refuses_to_start_without_a_database(self):
        result = load(**{**VERCEL, "DATABASE_URL": ""})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Set DATABASE_URL", result.stderr)

    def test_refuses_the_example_secret_key(self):
        result = load(**{**VERCEL, "DJANGO_SECRET_KEY": "replace-with-long-random-generated-secret"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", result.stderr)

    def test_a_bad_database_url_does_not_leak_the_password(self):
        result = load(**{**VERCEL, "DATABASE_URL": "mysql://user:hunter2@host/db"})
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("hunter2", result.stderr)
