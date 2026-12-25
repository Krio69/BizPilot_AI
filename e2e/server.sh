#!/usr/bin/env bash
# Production-mode server on a disposable database (Git Bash). Never touches backend/db.sqlite3.
# Build the frontend first: (cd frontend && npm run build)
set -e
HERE="$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)"
cd "$HERE/../backend"
PY=../.venv/Scripts/python.exe; [ -x "$PY" ] || PY=../.venv/bin/python
mkdir -p "$HERE/out"
export DEBUG=false SERVE_FRONTEND=true SECURE_SSL_REDIRECT=false DATABASE_URL= SQLITE_PATH="$HERE/out/e2e.sqlite3"
export ALLOWED_HOSTS=127.0.0.1 AUTH_THROTTLE=100/min
export DJANGO_SECRET_KEY="$("$PY" -c 'import secrets;print(secrets.token_urlsafe(60))')"
rm -f "$HERE/out/e2e.sqlite3"
"$PY" manage.py migrate -v0
DJANGO_SUPERUSER_PASSWORD='Disposable-Admin-Phrase-42' "$PY" manage.py createsuperuser --noinput --username e2eadmin --email admin@example.org
exec "$PY" -m waitress --listen=127.0.0.1:8765 core.wsgi:application
