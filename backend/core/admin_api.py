"""Staff-only endpoints. Every view enforces authorization on the server."""
import os
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from . import models as m
from . import serializers as s
from .importer import spreadsheet

STATUSES = ("Approved", "Rejected", "Expired", "Pending Review")
admin_only = permission_classes([permissions.IsAdminUser])


def audit(actor, action, target, **detail):
    m.AuditLog.objects.create(actor=actor, action=action, target=str(target), detail=detail)


@api_view(["POST"])
@admin_only
def import_excel(request):
    file = request.FILES.get("file")
    if not file or not file.name.lower().endswith(".xlsx"):
        raise ValidationError({"file": "Upload an .xlsx workbook"})
    sheets = request.data.getlist("sheets") if hasattr(request.data, "getlist") else []
    try:
        return Response(spreadsheet(file, sheets=sheets, commit=request.data.get("commit") == "true", user=request.user))
    except ValueError as exc:
        raise ValidationError({"file": str(exc)})


def approval_problem(record):
    if record.kind == "Registration_fees":
        if not record.source_url or not record.authority:
            return "Regulatory approval requires source URL and authority"
        if record.data_quality.lower() == "not found":
            return "This row is a recorded data gap and cannot be approved"
    return None


@transaction.atomic
def apply_review(record, verdict, comment, reviewer):
    problem = approval_problem(record) if verdict == "Approved" else None
    if problem:
        raise ValidationError(problem)
    record.status, record.reviewer, record.reviewer_comment = verdict, reviewer, comment[:1000]
    if verdict == "Approved":
        record.last_verified = timezone.localdate()
    record.save()
    m.DataReview.objects.create(record=record, reviewer=reviewer, status=verdict, comment=record.reviewer_comment)
    audit(reviewer, "reference.review", record.id, status=verdict)
    if verdict == "Approved" and record.external_key:
        # A newer version of the same workbook row replaces the older approved one.
        for old in m.ReferenceRecord.objects.filter(external_key=record.external_key, status="Approved").exclude(pk=record.pk):
            old.status = "Expired"
            old.save(update_fields=["status", "updated_at"])
            audit(reviewer, "reference.superseded", old.id, replaced_by=record.id)


def verdict_from(request):
    verdict = request.data.get("status")
    if verdict not in STATUSES:
        raise ValidationError("Invalid review status")
    return verdict


@api_view(["POST"])
@admin_only
def review(request, pk):
    record = m.ReferenceRecord.objects.filter(pk=pk).first()
    if not record:
        raise ValidationError("Record not found")
    apply_review(record, verdict_from(request), str(request.data.get("comment", "")), request.user)
    return Response(s.ReferenceSerializer(record, context={"request": request}).data)


@api_view(["POST"])
@admin_only
def bulk_review(request):
    verdict = verdict_from(request)
    ids = request.data.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 200 or not all(isinstance(i, int) for i in ids):
        raise ValidationError({"ids": "Select between 1 and 200 records."})
    updated, skipped = 0, []
    for record in m.ReferenceRecord.objects.filter(pk__in=ids):
        try:
            apply_review(record, verdict, str(request.data.get("comment", "")), request.user)
            updated += 1
        except ValidationError as exc:
            skipped.append({"id": record.id, "reason": str(exc.detail[0])})
    return Response({"updated": updated, "skipped": skipped})


@api_view(["GET"])
@admin_only
def stats(request):
    month = m.AIUsage.objects.filter(created_at__gte=timezone.now() - timedelta(days=30))
    totals = month.aggregate(requests=Count("id"), failures=Count("id", filter=~Q(outcome="ok")),
                             prompt_tokens=Sum("prompt_tokens"), output_tokens=Sum("output_tokens"))
    return Response({
        "users": User.objects.count(),
        "businesses": m.Business.objects.count(),
        "records": m.ReferenceRecord.objects.count(),
        "pending": m.ReferenceRecord.objects.filter(status="Pending Review").count(),
        "approved": m.ReferenceRecord.objects.filter(status="Approved").count(),
        "reports": m.BusinessReport.objects.count(),
        "recent_reviews": list(m.DataReview.objects.order_by("-created_at").values("record_id", "status", "comment", "created_at")[:20]),
        "ai_last_30_days": {k: v or 0 for k, v in totals.items()},
    })


@api_view(["GET"])
@admin_only
def quality(request):
    records = m.ReferenceRecord.objects.all()
    report = []
    for kind, _ in m.ReferenceRecord.KIND:
        subset = records.filter(kind=kind)
        report.append({
            "kind": kind,
            "total": subset.count(),
            "approved": subset.filter(status="Approved").count(),
            "missing_source_url": subset.filter(source_url="").count(),
            "missing_amount": subset.filter(minimum__isnull=True, maximum__isnull=True).count(),
            "flagged": subset.exclude(review_flags="").count(),
            "stale": subset.filter(status="Approved", last_verified__lt=timezone.localdate() - timedelta(days=365)).count(),
        })
    return Response(report)


@api_view(["GET"])
@admin_only
def audit_log(request):
    entries = m.AuditLog.objects.select_related("actor").order_by("-id")[:200]
    return Response([{"id": e.id, "actor": e.actor.username if e.actor else "-", "action": e.action,
                      "target": e.target, "detail": e.detail, "created_at": e.created_at} for e in entries])


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return Response({"status": "error", "database": "unavailable"}, status=503)
    try:
        cache.set("health", 1, 30)  # fails if the database cache table was never created
    except Exception:
        return Response({"status": "error", "database": "ok", "cache": "unavailable"}, status=503)
    data = {"status": "ok", "database": "ok"}
    if request.user.is_authenticated and request.user.is_staff:
        data.update(engine=connection.vendor, ai_configured=bool(os.getenv("GEMINI_API_KEY")),
                    ai_model=os.getenv("GEMINI_MODEL", ""))
    return Response(data)
