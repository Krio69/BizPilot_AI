# Administrator guide

Create an administrator with `python backend\manage.py createsuperuser` and sign in to the app. Administrators land on the **Admin control centre** (`/admin/dashboard`). It is separate from the business workspace: an administrator account does not see the guided setup or planning tools, even for businesses it created earlier. Use a normal account for your own business.

| Sidebar | Use |
|---|---|
| Overview | User and business counts, charts, recent activity, pending approvals, data and system status |
| User Management | Search and filter by name, email, role, status and registration date; open a user to see their businesses and setup progress, deactivate or reactivate, and change role |
| Business Management | Search and filter all businesses; view only |
| Analytics | User growth (daily, weekly, monthly), users by role, industry, type, location and platform activity |
| Data Management | Record counts by status, latest batches, quality per worksheet. **Review**: filter, inspect, approve, reject or expire. **Import**: **Preview**, then **Import to review queue** |
| Activity Logs | Latest platform activity and the audit trail of administrative actions |
| Settings | Your own account |

## Roles
- Only a super-administrator (`createsuperuser`) can grant or remove the administrator role, or change another staff account.
- Nobody can change their own role or deactivate themselves, so the last administrator cannot lock themselves out.
- A role change or deactivation signs the person out and is recorded in the audit trail.

## Review rules
- Open the source and check authority, place, legal form and date **before** approving. Secondary sources are not official confirmation; the app labels them "confirm".
- Registration rows without an authority and source URL cannot be approved.
- Approving a changed row expires the older approved version. Unchanged rows are skipped on re-import.
- The workbook is read, never modified or stored.

## Django admin
`/django-admin/` is available in local development (port 8000). It is off in production unless `DJANGO_ADMIN_ENABLED=true`; if you enable it, restrict it by IP at the proxy because it has no login rate limit. Approval status cannot be changed there and approved records are read-only.

## Backups
`python backend\manage.py backup_db` writes a verified copy to `backups\`. To restore, stop the server, keep the current file under another name, and copy the backup to `backend\db.sqlite3`.
