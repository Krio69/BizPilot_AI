# Changelog

## Vercel deployment fixes
- Debug pages off and HTTPS handled correctly on Vercel; Vercel hostnames accepted automatically.
- PostgreSQL (Neon) required on Vercel; rate limits stored in the database.
- Page refresh and security headers for the frontend; Nepali PDF font bundled; unused pandas removed.
- Setup steps in documentation/VERCEL_DEPLOYMENT.md.

## 2026-12-24: Nepali interface and form errors
- English / नेपाली switch on the sign-in screen and in the top bar. The translations have not been checked by a native-speaker reviewer.
- In Nepali, the AI advisor is asked to reply in Nepali.
- Still in English: PDF reports and their text, imported reference records, privacy and terms pages.
- Fields rejected on save or sign-in are now marked in red.

## 2026-12-24: separate administrator dashboard
No database schema change and no new migration.

### Fixed
- Administrators were shown the business owner's dashboard: there was only one dashboard route, and `/admin/dashboard` fell through to it.

### Added
- Admin control centre with its own layout: overview, user and business management, analytics, data management, activity logs, settings.
- Administrator-only statistics, user and business endpoints.
- Access-denied page for non-administrators; return to the requested page after signing in.
- User dashboard: business type, monthly costs and revenue, incomplete-setup prompt, compliance progress, recent activity, quick actions.

### Changed
- The user dashboard is at `/dashboard`. The old `/admin` tabs are replaced by the admin pages.
- `admin/users/` is now paginated.
- Administrator accounts no longer see the business workspace.

## 2026-12-24: hardening and release preparation
No database schema change and no new migration.

### Fixed
- Itemising one monthly cost replaced an owner's reported total, overstating profit. The unitemised remainder now stays counted.
- The advisor could compare amounts wrongly. Comparisons are now calculated on the server and passed to it.
- Irrelevant price-list items were shown to the advisor as references.
- Login rate limit could be bypassed with a forged `X-Forwarded-For` header.
- Malformed requests (lists instead of objects, wrong types, huge quantities) caused server errors.
- AI report generation was not covered by the advisor rate limit; AI figures in reports were not flagged.
- Editing an AI-written report section removed its AI label.
- Blanking a questionnaire answer did not clear the saved value.
- Changing the account email did not require the password.
- Tables and reference lists stopped at 100 rows.
- Nepali text in PDFs was drawn with misplaced vowel signs.
- Unentered amounts appeared as "NPR 0" in reports.
- Approved reference records could be altered in Django admin without review.
- Legal structure in the business profile accepted any text; it is now a list.
- Colour contrast and keyboard/screen-reader labelling issues.

### Added
- Approved price list on the Business costs page, with each cost's origin recorded.
- "Assumptions and data sources" report section.
- Industry-specific questions and a category question.
- Single-service production mode, security headers, `backup_db` command, daily AI limit.
- Error boundary, AI bold-text rendering, browser journey tests.

### Changed
- Django REST Framework 3.18.3 (security advisories). Added `uharfbuzz`; production extras `waitress`, `whitenoise`.
- `/django-admin/` is off when `DEBUG=false` unless `DJANGO_ADMIN_ENABLED=true`.

## 2026-12-23: platform upgrade
Guided questionnaire, two journeys, dashboards, advisor service layer, versioned reports, review workflow (migration `0002`).
