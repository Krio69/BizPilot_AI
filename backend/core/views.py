"""Business-scoped API. Accounts live in accounts.py and administration in admin_api.py."""
import logging
from datetime import timedelta

from django.db.models import Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from . import models as m
from . import pdf, questionnaire, reports
from . import serializers as s
from .ai import advisor as ai
from .ai.provider import AIError
from .finance import calculate
from .planning import dashboard
from .references import applicable

logger = logging.getLogger(__name__)


class AdvisorThrottle(UserRateThrottle):
    scope = "advisor"


def as_id(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError("Invalid identifier.")


def own_business(user, pk):
    queryset = m.Business.objects.all() if user.is_staff else m.Business.objects.filter(owner=user)
    try:
        return queryset.get(pk=pk)
    except (m.Business.DoesNotExist, ValueError, TypeError):
        raise PermissionDenied("Business unavailable")


class BusinessView(viewsets.ModelViewSet):
    serializer_class = s.BusinessSerializer

    def get_queryset(self):
        queryset = m.Business.objects.all()
        if not self.request.user.is_staff:
            queryset = queryset.filter(owner=self.request.user)
        return queryset.order_by("-created_at", "-id")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ScopedView(viewsets.ModelViewSet):
    def get_queryset(self):
        queryset = self.serializer_class.Meta.model.objects.all()
        if not self.request.user.is_staff:
            queryset = queryset.filter(business__owner=self.request.user)
        business_id = self.request.query_params.get("business")
        if business_id:
            queryset = queryset.filter(business_id=as_id(business_id))
        return queryset.order_by("-created_at", "-id")

    def _check_target(self, request):
        # Refuse another owner's business before validation can reveal anything about it.
        if request.data.get("business") not in (None, ""):
            own_business(request.user, request.data["business"])

    def create(self, request, *args, **kwargs):
        self._check_target(request)
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        self._check_target(request)
        return super().update(request, *args, **kwargs)

    def perform_create(self, serializer):
        own_business(self.request.user, serializer.validated_data["business"].id)
        serializer.save()

    def perform_update(self, serializer):
        business = serializer.validated_data.get("business", serializer.instance.business)
        own_business(self.request.user, business.id)
        serializer.save()


class ExpenseView(ScopedView):
    serializer_class = s.ExpenseSerializer


class StaffView(ScopedView):
    serializer_class = s.StaffSerializer


class PremisesView(ScopedView):
    serializer_class = s.PremisesSerializer


class FinanceView(ScopedView):
    serializer_class = s.FinancialSerializer


class PlanView(ScopedView):
    serializer_class = s.PlanSerializer


class TaskView(ScopedView):
    serializer_class = s.TaskSerializer


class ReferenceView(viewsets.ReadOnlyModelViewSet):
    serializer_class = s.ReferenceSerializer

    def get_queryset(self):
        params = self.request.query_params
        queryset = m.ReferenceRecord.objects.all()
        if not self.request.user.is_staff:
            queryset = queryset.filter(status="Approved")
        for field in ("kind", "status"):
            if params.get(field):
                queryset = queryset.filter(**{field: params[field]})
        if params.get("search"):
            term = params["search"][:100]
            queryset = queryset.filter(Q(name__icontains=term) | Q(category__icontains=term))
        if params.get("business"):
            business = own_business(self.request.user, params["business"])
            queryset = queryset.filter(id__in=[r.id for r in applicable(business)])
        return queryset.order_by("kind", "id")


class BatchView(viewsets.ReadOnlyModelViewSet):
    serializer_class = s.BatchSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = m.ImportBatch.objects.all().order_by("-created_at", "-id")


@api_view(["GET"])
def summary(request, pk):
    return Response(calculate(own_business(request.user, pk)))


@api_view(["GET"])
def business_dashboard(request, pk):
    return Response(dashboard(own_business(request.user, pk)))


@api_view(["GET", "PUT"])
def questionnaire_view(request, pk):
    business = own_business(request.user, pk)
    if request.method == "PUT":
        questionnaire.save_answers(business, request.data.get("answers"), bool(request.data.get("complete")))
        business.refresh_from_db()
    return Response(questionnaire.state(business))


@api_view(["POST"])
def starter_checklist(request, pk):
    """Create compliance tasks from applicable approved records, plus generic verification steps."""
    business = own_business(request.user, pk)
    wanted = [("Confirm the required registrations with the relevant authority", None),
              ("Confirm tax registration and filing duties", None),
              ("Ask the local ward office about permits for this activity", None)]
    general = [r for r in applicable(business, "Registration_fees")
               if r.category.lower() != "penalty" and (r.legal_structure or r.category == "Tax registration")]
    wanted += [(f"Review: {r.name}"[:200], r) for r in general[:12]]
    existing = set(business.tasks.values_list("title", flat=True))
    created = [m.ComplianceTask.objects.create(business=business, title=title, reference=ref)
               for title, ref in wanted if title not in existing]
    return Response({"created": len(created)}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def notifications(request):
    items = list(m.Notification.objects.filter(user=request.user).order_by("-created_at").values("id", "text", "read")[:30])
    today = timezone.localdate()
    due = m.ComplianceTask.objects.filter(
        business__owner=request.user, complete=False, due_date__lte=today + timedelta(days=14)
    ).select_related("business").order_by("due_date")[:20]
    for task in due:
        state = "overdue" if task.due_date < today else "due"
        items.insert(0, {"id": f"task-{task.id}", "read": False,
                         "text": f"{task.business.name}: '{task.title}' {state} {task.due_date}"})
    return Response(items)


# ---- Legacy single business plan (kept for compatibility) ----

SECTIONS = [
    "Executive summary", "Business description", "Products and services", "Target market",
    "Market research", "Competitor analysis", "Marketing strategy", "Operational plan",
    "Staffing plan", "Startup budget", "Financial projections", "Risk analysis", "Growth strategy",
]


@api_view(["POST"])
def generate_plan(request, pk):
    business = own_business(request.user, pk)
    numbers = calculate(business)
    snippets = {
        "Executive summary": f"{business.name} is a {business.stage} business in {business.location or business.district or business.country}. This draft requires owner review.",
        "Business description": f"Industry: {business.industry or 'To be defined'}. Objectives: {business.objectives or 'To be defined'}.",
        "Staffing plan": f"Expected employees: {business.expected_employees}. Review pay and statutory obligations.",
        "Startup budget": f"User-input based high startup estimate: NPR {numbers['startup_max']}.",
        "Financial projections": f"User-input based monthly profit estimate: NPR {numbers['profit']}. This is not a guaranteed result.",
        "Risk analysis": "Evaluate market demand, cash flow, competition, operating expenses, licensing and compliance risks.",
    }
    plan, _ = m.BusinessPlan.objects.get_or_create(business=business)
    plan.sections = {
        name: plan.sections.get(name) or snippets.get(name, "To be researched and completed by the business owner.")
        for name in SECTIONS
    }
    plan.save()
    return Response(s.PlanSerializer(plan).data)


@api_view(["GET"])
def plan_pdf(request, pk):
    business = own_business(request.user, pk)
    plan = m.BusinessPlan.objects.filter(business=business).first()
    if plan is None:
        raise ValidationError("Generate a business plan first")
    draft = m.BusinessReport(
        business=business, version=1, title="Business Plan", updated_at=plan.updated_at,
        sections=[{"id": str(i), "title": k, "body": str(v), "source": "user"} for i, (k, v) in enumerate(plan.sections.items())],
    )
    return FileResponse(pdf.render(draft), as_attachment=True, filename="business-plan.pdf", content_type="application/pdf")


# ---- Versioned reports ----

def own_report(user, pk):
    queryset = m.BusinessReport.objects.select_related("business")
    if not user.is_staff:
        queryset = queryset.filter(business__owner=user)
    report = queryset.filter(pk=pk).first()
    if not report:
        raise NotFound("Report not found")
    return report


class AIReportThrottle(AdvisorThrottle):
    """Reports that call the AI count against the advisor limit; other report requests do not."""

    def allow_request(self, request, view):
        if request.method == "POST" and request.data.get("include_ai") is True:
            return super().allow_request(request, view)
        return True


class AdvisorDailyThrottle(UserRateThrottle):
    scope = "advisor_day"


@api_view(["GET", "POST"])
@throttle_classes([UserRateThrottle, AIReportThrottle])
def report_list(request, pk):
    business = own_business(request.user, pk)
    if request.method == "GET":
        return Response(list(business.reports.order_by("-version").values("id", "version", "title", "created_at", "updated_at")))
    report, notice = reports.create_report(business, request.user, include_ai=request.data.get("include_ai") is True)
    return Response({**s.ReportSerializer(report).data, "notice": notice}, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
def report_detail(request, pk):
    report = own_report(request.user, pk)
    if request.method == "DELETE":
        report.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if request.method == "PATCH":
        edits = request.data.get("sections")
        if not isinstance(edits, list):
            raise ValidationError({"sections": "Expected a list of sections."})
        reports.apply_edits(report, edits)
    return Response(s.ReportSerializer(report).data)


@api_view(["GET"])
def report_pdf(request, pk):
    report = own_report(request.user, pk)
    return FileResponse(pdf.render(report), as_attachment=True,
                        filename=f"bizpilot-report-v{report.version}.pdf", content_type="application/pdf")


# ---- AI Business Advisor ----
# Conversations are private to their author, including from administrators.

def own_conversation(user, business, pk):
    conversation = m.Conversation.objects.filter(pk=as_id(pk), business=business, user=user).first()
    if not conversation:
        raise NotFound("Conversation not found")
    return conversation


@api_view(["GET"])
def conversations(request, pk):
    business = own_business(request.user, pk)
    queryset = m.Conversation.objects.filter(business=business, user=request.user).order_by("-updated_at")[:50]
    return Response(s.ConversationSerializer(queryset, many=True).data)


@api_view(["GET", "DELETE"])
def conversation_detail(request, pk, conversation_id):
    conversation = own_conversation(request.user, own_business(request.user, pk), conversation_id)
    if request.method == "DELETE":
        conversation.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    messages = conversation.messages.order_by("id")
    return Response({**s.ConversationSerializer(conversation).data,
                     "messages": s.MessageSerializer(messages, many=True).data})


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
@throttle_classes([AdvisorThrottle, AdvisorDailyThrottle])
def advisor(request, pk):
    business = own_business(request.user, pk)
    question = str(request.data.get("question", "")).strip()[:1500]
    if not question:
        raise ValidationError("Question required")
    conversation = None
    if request.data.get("conversation"):
        conversation = own_conversation(request.user, business, request.data["conversation"])

    references = ai.references_for(business, question)[:8]
    if not ai.get_provider().is_configured():
        return Response({"configured": False, "answer": ai.offline_answer(business), "approved_references": references})
    try:
        conversation, message = ai.ask(business, request.user, question, conversation,
                                       nepali=request.headers.get("X-Language") == "ne")
    except AIError as exc:
        return Response({"configured": True, "error": exc.code, "answer": exc.message,
                         "approved_references": references}, status=exc.http_status)
    return Response({
        "configured": True,
        "answer": message.content,
        "conversation": conversation.id,
        "approved_references": message.references,
        "disclaimer": ai.DISCLAIMER,
    })
