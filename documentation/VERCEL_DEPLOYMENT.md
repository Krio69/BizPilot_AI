# Deploying BizPilot AI on Vercel with Neon

One Vercel project serves both parts from one address: `/api/` goes to Django, everything else to the React app.

## 1. Check the Vercel project
- **Settings → General → Root Directory** must be the repository root (empty), where `vercel.json` is. It must not be `backend`.
- **Framework Preset** should be **Services** (a Vercel beta feature).
- A project address like `backend-….vercel.app` suggests the `backend` folder was imported as its own project. In that case import the repository again as a new project from the root.
- **Settings → Environment Variables → Enable access to System Environment Variables** must be on.

## 2. Environment variables
Vercel shares project variables between services. All of these are read by the **backend**. The **frontend needs none**, and nothing is exposed to the browser.

**First delete** any values copied from a local `.env`: `DEBUG=true`, anything containing `localhost` or `127.0.0.1`, `SERVE_FRONTEND`, and an empty `DATABASE_URL` (it can stop the Neon integration from setting its own).

### Required
| Name | Value |
|---|---|
| `DJANGO_SECRET_KEY` | A new random value. Generate it on your computer: `python -c "import secrets;print(secrets.token_urlsafe(60))"` |
| `DATABASE_URL` | The Neon **pooled** connection string. The Neon integration normally adds it; `POSTGRES_URL` is also accepted |

### Recommended
| Name | Value |
|---|---|
| `DEBUG` | `false` (debug pages are also forced off on Vercel) |
| `ALLOWED_HOSTS` | Your site's hostname without `https://`. Vercel's own hostnames are added automatically |
| `FRONTEND_URL` | `https://your-hostname`, used in emailed links |
| `CSRF_TRUSTED_ORIGINS` | `https://your-hostname` |

### Optional
| Name | Notes |
|---|---|
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Without a key the advisor gives rule-based guidance |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | Without `EMAIL_HOST` **no email is sent**: no verification and no password reset |
| `CORS_ALLOWED_ORIGINS` | Not needed: the frontend and API share one address |
| `DJANGO_ADMIN_ENABLED` | Leave unset (off). The app has its own admin dashboard. `/django-admin/` has no login rate limit |
| `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` | Defaults `true` and `3600` |
| `TOKEN_TTL_HOURS`, `AUTH_THROTTLE`, `ADVISOR_THROTTLE`, `ADVISOR_DAILY_LIMIT` | Defaults `72`, `10/min`, `15/min`, `200/day` |

Set the database variable for **Production** only, unless previews get their own Neon branch. Otherwise preview deployments write to your live data.

## 3. Prepare the database (once, from your computer)
Migrations do not run during deployment or requests. In PowerShell, from the `backend` folder, using Neon's **direct** (not pooled) connection string:

```powershell
$env:DATABASE_URL = Read-Host "Paste the Neon direct connection string"
..\.venv\Scripts\python.exe manage.py shell -c "from django.db import connection; print(connection.vendor)"
```
It must print `postgresql`. If it prints anything else, stop. Then:
```powershell
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py createcachetable bizpilot_cache
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py showmigrations core
Remove-Item Env:DATABASE_URL
```
`createcachetable` is required: rate limits are stored there, and the health check fails without it.

Your local `db.sqlite3` is not touched and its contents are **not** copied. The online site starts empty: sign in as the new administrator, import the Excel workbook, and review and approve the records again.

After a future model change, run `migrate` the same way, after taking a backup.

## 4. Deploy
Push to GitHub (Vercel builds automatically). After changing a variable, use **Deployments → Redeploy**; old deployments keep old values.

## 5. Check the live site
1. `https://your-hostname/api/health/` shows `{"status":"ok","database":"ok"}`.
2. The home page loads. Open a page such as `/login` and refresh it.
3. Register, log in, add a cost, check the figures.
4. Sign in as administrator and import the workbook.
5. Ask the advisor a question.
6. Create a report with a Nepali business name and open the PDF.
7. A wrong address such as `/api/nothing/` shows no Django debug page.
8. The browser console shows no blocked-content (CSP) errors.

## 6. Backup and restore
Use the direct connection string and PostgreSQL client tools matching the server's version:
```bash
pg_dump --format=custom --file=bizpilot.dump "<direct connection string>"
pg_restore --clean --if-exists --no-owner --dbname="<direct connection string>" bizpilot.dump
```
`--clean` replaces existing data, so restore into a new Neon branch first and check it. Neon also offers point-in-time restore; how far back depends on your plan.

## Limitations
- **Not yet verified on Vercel:** routing, page refresh, security headers and the build itself. Use the checks above.
- Vercel limits a request to about 4.5 MB, so larger workbooks fail even though the app allows 10 MB. The current workbook is about 0.1 MB.
- Choose a Vercel function region close to your Neon region, or every query is slow. The first request after a quiet period is slower.
- Services is a beta feature and may change.
- Check that your Vercel plan's terms allow your use.
- No error monitoring is set up. Logs are in the Vercel dashboard.

If Services causes trouble, a single small server is the alternative described in [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).
