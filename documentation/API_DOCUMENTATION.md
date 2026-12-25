# API

Base `/api/`. JSON bodies must be objects. Send `Authorization: Token <token>` except where marked public. Lists are paginated `{count,next,previous,results}` (100 per page).

## Accounts
| Method and path | Notes |
|---|---|
| POST `auth/register/` (public) | `username, email, password, role (entrepreneur/owner), accept_terms` |
| POST `auth/login/` (public), `auth/logout/` | Returns `{token,user}` |
| GET/PATCH `auth/me/` | Changing `email` also needs `current_password` |
| POST `auth/password-reset/`, `auth/password-reset/confirm/`, `auth/verify-email/` (public) | Email links carry `uid` and `token` |
| POST `auth/change-password/`, `auth/resend-verification/`, `auth/delete-account/` | |
| GET `auth/export/` | All of the user's data as JSON |

## Business data
`businesses/`, `expenses/`, `staff/`, `premises/`, `financial-plans/`, `plans/`, `tasks/` support GET, POST, PATCH, DELETE; filter child records with `?business=id`. Expense `source` is set by the server. `financial-plans.assumptions` accepts only `revenue_low`, `revenue_high`, `reported_monthly_expenses`.

| Under `businesses/{id}/` | |
|---|---|
| GET `summary/`, `dashboard/` | Calculations, roadmap, warnings |
| GET/PUT `questionnaire/` | PUT `{answers, complete}` |
| POST `starter-checklist/` | |
| GET/POST `reports/` | POST `{include_ai}` |
| POST `advisor/` | `{question, conversation?}` |
| GET `conversations/`; GET/DELETE `conversations/{cid}/` | Author only |
| POST `generate-plan/`; GET `plan.pdf` | Free-form plan draft |

`reports/{id}/` GET, PATCH `{sections:[{id,body}]}`, DELETE; `reports/{id}/report.pdf`. `references/?kind=&search=&business=` (approved only for non-admins). `notifications/`. `health/` (public).

## Administrators only
POST `admin/import/` (multipart `file`, `commit`, `sheets`), `admin/review/{id}/`, `admin/review/bulk/`; GET `admin/stats/`, `admin/quality/`, `admin/audit/`; GET `batches/`. All return 401 without a token and 403 to non-administrators.

| Method and path | Notes |
|---|---|
| GET `admin/users/` | Paginated, 20 per page. `search, role (administrator/entrepreneur/owner), status (active/inactive), joined_from, joined_to, page` |
| GET/PATCH `admin/users/{id}/` | Includes businesses and setup progress. PATCH `{is_active?, role?}`; role rules are in the admin guide |
| GET `admin/businesses/` | Paginated, 20 per page. `search, industry, province, stage, setup (completed/incomplete), page` |
| GET `admin/businesses/{id}/` | Profile, setup progress and record counts |
| GET `admin/dashboard/overview/` | User, business, report and pending-record counts |
| GET `admin/dashboard/user-growth/?period=day\|week\|month` | New and total users per period |
| GET `admin/dashboard/user-distribution/`, `business-distribution/`, `platform-activity/` | `[{name,count}]` series |
| GET `admin/dashboard/activity/?limit=1..100` | `[{at,user,type,business,status}]` |
| GET `admin/dashboard/data/`, `system/` | Reference data status; database and environment status (no secrets) |

`businesses/{id}/dashboard/` also returns `setup`, `compliance` and `activity`.

## Status codes
400 validation, 401 not signed in or expired, 403 not yours or not permitted, 404 missing or hidden, 422 AI blocked the request, 429 rate limited, 502/503/504 AI service problem.
