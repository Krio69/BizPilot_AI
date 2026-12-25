# Deployment

For Vercel with Neon, see [VERCEL_DEPLOYMENT.md](VERCEL_DEPLOYMENT.md). The single-server setup below was tested only on Windows with SQLite and waitress; Linux and a real HTTPS proxy are untested.

## Suggested setup for a small budget
One small virtual server: Caddy (automatic HTTPS) → waitress → Django, with PostgreSQL on the same machine. Compare current prices before choosing a provider. A Windows server works with the same commands.

## Steps
1. Install Python 3.13, Node.js, PostgreSQL, Caddy and a Devanagari font (Linux: Noto Sans Devanagari).
2. Copy the source (the release zip has no secrets or data). Then:
```bash
python -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-production.txt
(cd frontend && npm ci && npm run build)
```
3. Set environment values (in `.env`, readable only by the service account):
```
DEBUG=false
DJANGO_SECRET_KEY=<new random value, 40+ characters>
ALLOWED_HOSTS=your.domain
FRONTEND_URL=https://your.domain
CORS_ALLOWED_ORIGINS=https://your.domain
DATABASE_URL=postgresql://bizpilot:PASSWORD@localhost:5432/bizpilot
SERVE_FRONTEND=true
GEMINI_API_KEY=...
EMAIL_HOST=...   (plus user, password, DEFAULT_FROM_EMAIL)
```
4. `python backend/manage.py migrate && python backend/manage.py createsuperuser && python backend/manage.py check --deploy`
5. Start (from `backend/`), as a service that restarts on failure:
```bash
waitress-serve --listen=127.0.0.1:8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers="x-forwarded-for x-forwarded-proto" core.wsgi:application
```
The two trusted-proxy options are required. Without them every request redirects to itself. Keep `NUM_PROXIES=0` with this command.

6. Caddyfile:
```
your.domain {
    reverse_proxy 127.0.0.1:8000
}
```
7. Check `https://your.domain/api/health/`, register a test account, generate a PDF.

After HTTPS has worked for a while, raise `SECURE_HSTS_SECONDS` (for example 31536000). `check --deploy` also warns about HSTS subdomains and preload; leave them unless every subdomain is HTTPS.

## Backups
PostgreSQL, daily, copied off the server:
```bash
pg_dump --format=custom --file=bizpilot-$(date +%F).dump "$DATABASE_URL"
pg_restore --clean --if-exists --dbname="$DATABASE_URL" bizpilot-YYYY-MM-DD.dump   # restore
```
SQLite: `python backend/manage.py backup_db`. Practise a restore before launch.

## Updating and rolling back
Back up, keep the previous release folder, install, `migrate`, build, restart, check health. To roll back, start the previous folder; if a migration ran, restore the backup taken before it.

## Moving SQLite data to PostgreSQL
Not tested. Rehearse on a copy (`dumpdata` then `loaddata`) and compare row counts.

## Monitoring
Logs go to the console; keep them with your service manager. Add an uptime check on `/api/health/` and an error monitoring service before launch.
