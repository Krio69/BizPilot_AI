"""Platform-wide analytics and management for administrators.

Every number is aggregated from stored records; nothing is estimated or sampled. Conversation
contents are never read here.
"""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import connection, transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework import permissions
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from . import models as m
from . import questionnaire

admin_only = permission_classes([permissions.IsAdminUser])
ROLES = ("administrator", "entrepreneur", "owner")
PAGE_SIZE = 20


def role_of(user):
    if user.is_staff:
        return "administrator"
    profile = getattr(user, "profile", None)
    return profile.role if profile else "entrepreneur"


def local_midnight(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def page_of(request, queryset, serialise):
    paginator = PageNumberPagination()
    paginator.page_size = PAGE_SIZE
    rows = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response([serialise(row) for row in rows])


# ---- Overview and analytics ----

@api_view(["GET"])
@admin_only
def overview(request):
    today = timezone.localdate()
    since = lambda day: Count("id", filter=Q(date_joined__gte=local_midnight(day)))  # noqa: E731
    users = User.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
        administrators=Count("id", filter=Q(is_staff=True)),
        new_today=since(today),
        new_week=since(today - timedelta(days=today.weekday())),
        new_month=since(today.replace(day=1)),
    )
    return Response({
        "users": users,
        "businesses": m.Business.objects.count(),
        "completed_setups": m.QuestionnaireResponse.objects.filter(completed_at__isnull=False).count(),
        "reports": m.BusinessReport.objects.count(),
        "plan_drafts": m.BusinessPlan.objects.count(),
        "pending_records": m.ReferenceRecord.objects.filter(status="Pending Review").count(),
    })


PERIODS = {"day": (TruncDay, 30), "week": (TruncWeek, 12), "month": (TruncMonth, 12)}


def bucket_starts(period, count, today):
    if period == "day":
        return [today - timedelta(days=i) for i in range(count)][::-1]
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return [monday - timedelta(weeks=i) for i in range(count)][::-1]
    months = [today.year * 12 + today.month - 1 - i for i in range(count)][::-1]
    return [today.replace(year=n // 12, month=n % 12 + 1, day=1) for n in months]


@api_view(["GET"])
@admin_only
def user_growth(request):
    period = request.query_params.get("period", "day")
    if period not in PERIODS:
        raise ValidationError({"period": "Choose day, week or month."})
    truncate, count = PERIODS[period]
    starts = bucket_starts(period, count, timezone.localdate())
    first = local_midnight(starts[0])
    rows = (User.objects.filter(date_joined__gte=first)
            .annotate(bucket=truncate("date_joined")).values("bucket").annotate(count=Count("id")))
    found = {timezone.localtime(r["bucket"]).date(): r["count"] for r in rows}
    total = User.objects.filter(date_joined__lt=first).count()
    points = []
    for start in starts:
        total += found.get(start, 0)
        points.append({"start": str(start), "new": found.get(start, 0), "total": total})
    return Response({"period": period, "new_in_range": sum(p["new"] for p in points), "points": points})


@api_view(["GET"])
@admin_only
def user_distribution(request):
    administrators = User.objects.filter(is_staff=True).count()
    owners = User.objects.filter(is_staff=False, profile__role="owner").count()
    rows = [("Entrepreneurs", User.objects.filter(is_staff=False).count() - owners),
            ("Existing business owners", owners), ("Administrators", administrators)]
    return Response([{"name": name, "count": count} for name, count in rows if count])


def grouped(field, limit=10):
    """Counts by a free-text field, ignoring case and spacing; small groups are combined."""
    totals, names = {}, {}
    for row in m.Business.objects.values(field).annotate(count=Count("id")):
        text = " ".join(str(row[field] or "").split())
        key = text.casefold()
        names.setdefault(key, text or "Not specified")
        totals[key] = totals.get(key, 0) + row["count"]
    ordered = sorted(totals, key=lambda k: (-totals[k], names[k]))
    result = [{"name": names[k], "count": totals[k]} for k in ordered[:limit]]
    rest = sum(totals[k] for k in ordered[limit:])
    if rest:
        result.append({"name": "All others", "count": rest})
    return result


@api_view(["GET"])
@admin_only
def business_distribution(request):
    return Response({
        "industry": grouped("industry"),
        "business_type": grouped("business_type", limit=5),
        "province": grouped("province"),
        "district": grouped("district"),
        "municipality": grouped("municipality"),
    })


@api_view(["GET"])
@admin_only
def platform_activity(request):
    counts = [
        ("Business profiles", m.Business.objects.count()),
        ("Setups completed", m.QuestionnaireResponse.objects.filter(completed_at__isnull=False).count()),
        ("Reports generated", m.BusinessReport.objects.count()),
        ("Plan drafts", m.BusinessPlan.objects.count()),
        ("Cost items recorded", m.Expense.objects.count()),
        ("AI requests", m.AIUsage.objects.count()),
        ("Excel imports", m.ImportBatch.objects.count()),
        ("Record reviews", m.DataReview.objects.count()),
    ]
    return Response([{"name": name, "count": count} for name, count in counts if count])


def recent_events(limit):
    """A merged feed built from timestamps the application already stores."""
    events = []

    def add(when, user, kind, business="", status="Completed"):
        events.append({"at": when, "user": user.username if user else "Deleted user",
                       "type": kind, "business": business, "status": status})

    for user in User.objects.order_by("-date_joined")[:limit]:
        add(user.date_joined, user, "User registration", status="Active" if user.is_active else "Inactive")
    for business in m.Business.objects.select_related("owner").order_by("-created_at")[:limit]:
        add(business.created_at, business.owner, "Business profile created", business.name)
    for item in (m.QuestionnaireResponse.objects.filter(completed_at__isnull=False)
                 .select_related("business__owner").order_by("-completed_at")[:limit]):
        add(item.completed_at, item.business.owner, "Business setup completed", item.business.name)
    for report in m.BusinessReport.objects.select_related("business__owner").order_by("-created_at")[:limit]:
        add(report.created_at, report.business.owner, "Report generated", report.business.name, f"Version {report.version}")
    for plan in m.BusinessPlan.objects.select_related("business__owner").order_by("-created_at")[:limit]:
        add(plan.created_at, plan.business.owner, "Plan draft created", plan.business.name)
    for batch in m.ImportBatch.objects.select_related("uploaded_by").order_by("-created_at")[:limit]:
        add(batch.created_at, batch.uploaded_by, "Excel upload", status=f"{batch.total_rows} rows")

    labels = {"reference.review": "Data review", "user.status": "Account status change",
              "user.role": "Role change", "account.delete": "Account deleted"}
    for entry in m.AuditLog.objects.filter(action__in=labels).select_related("actor").order_by("-id")[:limit]:
        if entry.action == "reference.review":
            state = entry.detail.get("status", "Reviewed")
        elif entry.action == "user.status":
            state = "Activated" if entry.detail.get("is_active") else "Deactivated"
        else:
            state = entry.detail.get("role", "Completed")
        add(entry.created_at, entry.actor, labels[entry.action], status=state)

    events.sort(key=lambda event: event["at"], reverse=True)
    return events[:limit]


@api_view(["GET"])
@admin_only
def activity(request):
    try:
        limit = min(max(int(request.query_params.get("limit", 10)), 1), 100)
    except ValueError:
        raise ValidationError({"limit": "Expected a number."})
    return Response(recent_events(limit))


@api_view(["GET"])
@admin_only
def data_summary(request):
    by_status = {row["status"]: row["count"]
                 for row in m.ReferenceRecord.objects.values("status").annotate(count=Count("id"))}
    records = m.ReferenceRecord.objects.all()
    year_ago = timezone.localdate() - timedelta(days=365)
    warnings = [
        ("Records without a source link", records.filter(source_url="").count()),
        ("Records without an amount", records.filter(minimum__isnull=True, maximum__isnull=True).count()),
        ("Records flagged in the workbook", records.exclude(review_flags="").count()),
        ("Approved records not re-checked for a year", records.filter(status="Approved", last_verified__lt=year_ago).count()),
    ]
    return Response({
        "total": sum(by_status.values()),
        "statuses": {name: by_status.get(name, 0) for name in ("Approved", "Pending Review", "Rejected", "Expired", "Draft")},
        "batches": list(m.ImportBatch.objects.order_by("-created_at", "-id")
                        .values("id", "filename", "total_rows", "created_at")[:5]),
        "warnings": [{"text": text, "count": count} for text, count in warnings if count],
    })


@api_view(["GET"])
@admin_only
def system(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        database = "Connected"
    except Exception:
        database = "Unavailable"
    last = m.ImportBatch.objects.order_by("-created_at", "-id").first()
    failures = (m.AIUsage.objects.exclude(outcome="ok").filter(created_at__gte=timezone.now() - timedelta(days=7))
                .values("outcome").annotate(count=Count("id")).order_by("-count"))
    return Response({
        "database": database,
        "database_engine": connection.vendor,
        "environment": "Development" if settings.DEBUG else "Production",
        "last_import": last.created_at if last else None,
        "pending_records": m.ReferenceRecord.objects.filter(status="Pending Review").count(),
        "inactive_users": User.objects.filter(is_active=False).count(),
        # Only AI failures are stored; other server errors are in the server logs.
        "ai_errors_7_days": list(failures),
    })


# ---- Users ----

def user_row(user):
    return {
        "id": user.pk, "username": user.username, "name": user.get_full_name(), "email": user.email,
        "role": role_of(user), "is_active": user.is_active, "is_superuser": user.is_superuser,
        "date_joined": user.date_joined, "last_login": user.last_login,
        "business_count": getattr(user, "business_count", None),
    }


def setup_status(business):
    record = getattr(business, "questionnaire", None)
    if record and record.completed_at:
        return "Completed"
    return "In progress" if record and record.answers else "Not started"


def business_row(business):
    place = ", ".join(x for x in (business.municipality, business.district, business.province) if x)
    return {
        "id": business.pk, "name": business.name, "owner": business.owner.username, "owner_id": business.owner_id,
        "industry": business.industry, "business_type": business.business_type, "stage": business.stage,
        "legal_structure": business.legal_structure, "location": place, "created_at": business.created_at,
        "setup_status": setup_status(business),
    }


def date_param(params, name):
    value = params.get(name)
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError({name: "Use the format YYYY-MM-DD."})


@api_view(["GET"])
@admin_only
def users(request):
    params = request.query_params
    queryset = (User.objects.select_related("profile").annotate(business_count=Count("businesses"))
                .order_by("-date_joined", "-id"))
    term = params.get("search", "").strip()[:100]
    if term:
        queryset = queryset.filter(Q(username__icontains=term) | Q(email__icontains=term)
                                   | Q(first_name__icontains=term) | Q(last_name__icontains=term))
    role = params.get("role")
    if role == "administrator":
        queryset = queryset.filter(is_staff=True)
    elif role == "owner":
        queryset = queryset.filter(is_staff=False, profile__role="owner")
    elif role == "entrepreneur":
        queryset = queryset.filter(is_staff=False).exclude(profile__role="owner")
    elif role:
        raise ValidationError({"role": "Unknown role."})
    if params.get("status") in ("active", "inactive"):
        queryset = queryset.filter(is_active=params["status"] == "active")
    joined_from, joined_to = date_param(params, "joined_from"), date_param(params, "joined_to")
    if joined_from:
        queryset = queryset.filter(date_joined__gte=local_midnight(joined_from))
    if joined_to:
        queryset = queryset.filter(date_joined__lt=local_midnight(joined_to + timedelta(days=1)))
    return page_of(request, queryset, user_row)


@transaction.atomic
def change_user(actor, user, data):
    """Activate, deactivate or change the role of another account."""
    if user == actor:
        # This also guarantees the platform can never be left without the acting administrator.
        raise PermissionDenied("You cannot change your own role or status.")
    if user.is_staff and not actor.is_superuser:
        raise PermissionDenied("Only a super-administrator can change an administrator.")
    active, role = data.get("is_active"), data.get("role")
    if active is None and role is None:
        raise ValidationError({"detail": "Send is_active or role."})
    if active is not None and not isinstance(active, bool):
        raise ValidationError({"is_active": "Expected true or false."})
    if role is not None and role not in ROLES:
        raise ValidationError({"role": "Choose administrator, entrepreneur or owner."})

    if active is not None and active != user.is_active:
        user.is_active = active
        user.save(update_fields=["is_active"])
        m.AuditLog.objects.create(actor=actor, action="user.status", target=str(user.pk), detail={"is_active": active})
        if not active:
            Token.objects.filter(user=user).delete()

    if role is not None and role != role_of(user):
        if (role == "administrator" or user.is_staff) and not actor.is_superuser:
            raise PermissionDenied("Only a super-administrator can grant or remove administrator access.")
        previous = role_of(user)
        user.is_staff = role == "administrator"
        if not user.is_staff:
            user.is_superuser = False
            m.Profile.objects.update_or_create(user=user, defaults={"role": role})
        user.save(update_fields=["is_staff", "is_superuser"])
        Token.objects.filter(user=user).delete()  # the next sign-in picks up the new role
        m.AuditLog.objects.create(actor=actor, action="user.role", target=str(user.pk),
                                  detail={"role": role, "previous": previous})
    return user


@api_view(["GET", "PATCH"])
@admin_only
def user_detail(request, pk):
    user = User.objects.select_related("profile").filter(pk=pk).first()
    if not user:
        raise NotFound("User not found")
    if request.method == "PATCH":
        user = change_user(request.user, user, request.data)
        user = User.objects.select_related("profile").get(pk=user.pk)
    businesses = []
    for business in user.businesses.select_related("owner", "questionnaire").order_by("-created_at"):
        businesses.append(business_row(business) | {"setup_progress": questionnaire.state(business)["progress"]})
    profile = getattr(user, "profile", None)
    return Response(user_row(user) | {
        "business_count": len(businesses),
        "email_verified": bool(profile and profile.email_verified),
        "businesses": businesses,
    })


# ---- Businesses ----

@api_view(["GET"])
@admin_only
def businesses(request):
    params = request.query_params
    queryset = m.Business.objects.select_related("owner", "questionnaire").order_by("-created_at", "-id")
    term = params.get("search", "").strip()[:100]
    if term:
        queryset = queryset.filter(Q(name__icontains=term) | Q(owner__username__icontains=term)
                                   | Q(business_type__icontains=term) | Q(district__icontains=term)
                                   | Q(municipality__icontains=term))
    for field in ("industry", "province", "stage"):
        if params.get(field):
            queryset = queryset.filter(**{f"{field}__iexact": params[field][:100]})
    status = params.get("setup")
    if status == "completed":
        queryset = queryset.filter(questionnaire__completed_at__isnull=False)
    elif status == "incomplete":
        queryset = queryset.exclude(questionnaire__completed_at__isnull=False)
    elif status:
        raise ValidationError({"setup": "Choose completed or incomplete."})
    return page_of(request, queryset, business_row)


@api_view(["GET"])
@admin_only
def business_detail(request, pk):
    business = m.Business.objects.select_related("owner", "questionnaire").filter(pk=pk).first()
    if not business:
        raise NotFound("Business not found")
    return Response(business_row(business) | {
        "setup_progress": questionnaire.state(business)["progress"],
        "objectives": business.objectives,
        "expected_employees": business.expected_employees,
        "premises_type": business.premises_type,
        "counts": {
            "cost_items": business.expenses.count(), "staff_positions": business.staff.count(),
            "tasks": business.tasks.count(), "tasks_done": business.tasks.filter(complete=True).count(),
            "reports": business.reports.count(),
        },
    })
