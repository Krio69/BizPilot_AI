# BizPilot AI feature inventory

Based on the source code on 24 December 2026. "Implemented" means working end to end and covered by automated tests or the browser journeys.

## Implemented

| Feature | Where in the code |
|---|---|
| Registration, sign-in, expiring tokens, password change and reset, data export, account deletion | `backend/core/accounts.py`, `authentication.py` |
| Server-enforced roles (entrepreneur, existing owner, administrator) | `admin_dashboard.py`, `views.py` |
| User dashboard: figures, roadmap, risks, suggestions, compliance progress, recent activity | `planning.py`, `pages/Dashboard.jsx` |
| Administrator dashboard, charts, user management, business list and detail, activity logs | `admin_dashboard.py`, `frontend/src/admin/` |
| Guided setup questionnaire with industry-specific questions | `questionnaire.py`, `pages/Onboarding.jsx` |
| Multiple business profiles per user | `models.Business`, `pages/Account.jsx` |
| Cost items with quantity and low/typical/high values; approved price list | `models.Expense`, `pages/Planning.jsx`, `PriceList.jsx` |
| Financial engine: startup, monthly, profit, funding gap, break-even, payback, scenarios | `finance.py` |
| Startup and performance reports, editing, versions, PDF (including Nepali text) | `reports.py`, `pdf.py` |
| AI advisor with history, daily limit and usage records (Google Gemini) | `ai/` |
| Optional AI recommendations section in reports | `reports.py` |
| English / Nepali interface switch (reports and reference records stay in English) | `frontend/src/i18n/` |
| Excel import: preview, validation, duplicates, change detection, approval, audit | `importer.py`, `admin_api.py` |

## Partly implemented

| Feature | What works | What does not |
|---|---|---|
| Registration and compliance | Approved records shown; checklist with due dates | Coverage depends on what has been verified; no automatic renewal tracking |
| Employment planning | Positions, salaries, benefits and overtime entered by the user | Social Security Fund, overtime law and leave are reference text, not calculated |
| Premises planning | Rent, deposit, utilities, maintenance, rental tax figure | Annual rent increase is stored but not used; rental tax is not computed |
| Cash flow | Monthly net profit and first-month closing cash | No month-by-month or multi-year projection |
| Business plan draft | Editable sections, PDF | Filled from a template, not written by AI |
| Notifications | In-app list and compliance due dates | No e-mail or SMS reminders |
| E-mail verification and reset | Code is present | Needs an SMTP provider; verification is not required to use the app |
| Administrator business management | Search, filter, view | No editing |
| Activity logs | Registrations, profiles, reports, reviews, account changes | Sign-ins are not logged |
| PostgreSQL | Selected with `DATABASE_URL` | Never tested; SQLite is in use |

## Not implemented (future scope)

Market research and competitor data, more countries, Nepali reports and reference data, multi-user teams, multi-factor sign-in, mobile app, external integrations, advanced forecasting, performance monitoring.

## Notes on the request

- `pandas` is listed in `requirements.txt` but is not imported; the importer uses `openpyxl`.
- The project folder is not a Git repository, so Git is not listed as a tool.
- No project logo file exists; slides use the diamond wordmark shown in the application.
