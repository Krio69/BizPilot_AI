import io
import os
import re
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

import requests
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.utils import timezone
from openpyxl import Workbook
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase

from . import models as m
from .finance import calculate
from .importer import spreadsheet

PASSWORD = "Kathmandu-Trail-2026"
REAL_WORKBOOK = Path(os.getenv("BIZPILOT_WORKBOOK", Path.home() / "Downloads" / "BizPilot_merged_data.xlsx"))


class Base(APITestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user("asha", "asha@example.org", PASSWORD)
        self.other = User.objects.create_user("bikash", "bikash@example.org", PASSWORD)
        self.admin = User.objects.create_superuser("root", "root@example.org", PASSWORD)
        self.business = m.Business.objects.create(owner=self.owner, name="Momo House")
        self.client.force_authenticate(self.owner)

    def url(self, suffix):
        return f"/api/businesses/{self.business.pk}/{suffix}"


class AccountTests(Base):
    def test_register_requires_consent_and_strong_password(self):
        self.client.force_authenticate(None)
        data = {"username": "new", "email": "new@example.org", "password": PASSWORD}
        self.assertIn("accept_terms", self.client.post("/api/auth/register/", data).data)
        weak = self.client.post("/api/auth/register/", {**data, "password": "password", "accept_terms": True})
        self.assertIn("password", weak.data)
        duplicate = self.client.post("/api/auth/register/", {**data, "email": "ASHA@example.org", "accept_terms": True})
        self.assertIn("email", duplicate.data)
        self.assertEqual(self.client.post("/api/auth/register/", {**data, "accept_terms": True}).status_code, 201)

    def test_login_throttled(self):
        self.client.force_authenticate(None)
        codes = [self.client.post("/api/auth/login/", {"username": "asha", "password": "no"}).status_code for _ in range(12)]
        self.assertEqual(codes[-1], 429)

    def test_password_reset_and_verification_links(self):
        self.client.force_authenticate(None)
        unknown = self.client.post("/api/auth/password-reset/", {"email": "nobody@example.org"})
        self.assertEqual((unknown.status_code, len(mail.outbox)), (200, 0))
        self.client.post("/api/auth/password-reset/", {"email": "asha@example.org"})
        uid, token = re.search(r"uid=([^&]+)&token=(\S+)", mail.outbox[0].body).groups()
        # A reset link must not work as an email verification link.
        self.assertEqual(self.client.post("/api/auth/verify-email/", {"uid": uid, "token": token}).status_code, 400)
        payload = {"uid": uid, "token": token, "password": "Another-Strong-Phrase-9"}
        self.assertEqual(self.client.post("/api/auth/password-reset/confirm/", payload).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/password-reset/confirm/", payload).status_code, 400)

    def test_token_expiry_logout_and_new_token(self):
        client = APIClient()
        key = client.post("/api/auth/login/", {"username": "asha", "password": PASSWORD}).data["token"]
        client.credentials(HTTP_AUTHORIZATION=f"Token {key}")
        self.assertEqual(client.get("/api/auth/me/").status_code, 200)
        Token.objects.filter(key=key).update(created=timezone.now() - timedelta(days=30))
        self.assertEqual(client.get("/api/auth/me/").status_code, 401)
        client.credentials()
        fresh = client.post("/api/auth/login/", {"username": "asha", "password": PASSWORD}).data["token"]
        self.assertNotEqual(fresh, key)
        client.credentials(HTTP_AUTHORIZATION=f"Token {fresh}")
        client.post("/api/auth/logout/")
        self.assertEqual(client.get("/api/auth/me/").status_code, 401)

    def test_export_and_delete(self):
        export = self.client.get("/api/auth/export/")
        self.assertEqual(export.data["businesses"][0]["business"]["name"], "Momo House")
        self.assertEqual(self.client.post("/api/auth/delete-account/", {"password": "wrong"}).status_code, 400)
        self.assertEqual(self.client.post("/api/auth/delete-account/", {"password": PASSWORD}).status_code, 204)
        self.assertFalse(m.Business.objects.exists())


class IsolationTests(Base):
    def test_other_users_cannot_reach_anything(self):
        report = self.client.post(self.url("reports/"), {}, format="json").data
        conversation = m.Conversation.objects.create(business=self.business, user=self.owner, title="private")
        self.client.force_authenticate(self.other)
        for suffix in ("summary/", "dashboard/", "questionnaire/", "reports/", "conversations/"):
            self.assertEqual(self.client.get(self.url(suffix)).status_code, 403, suffix)
        self.assertEqual(self.client.get(f"/api/reports/{report['id']}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/reports/{report['id']}/report.pdf").status_code, 404)
        self.assertEqual(self.client.get(self.url(f"conversations/{conversation.pk}/")).status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(self.url(f"conversations/{conversation.pk}/")).status_code, 404)

    def test_admin_endpoints_reject_normal_users(self):
        for path in ("stats/", "users/", "audit/", "quality/"):
            self.assertEqual(self.client.get(f"/api/admin/{path}").status_code, 403, path)
        self.assertEqual(self.client.patch(f"/api/admin/users/{self.other.pk}/", {"is_active": False}, format="json").status_code, 403)
        self.assertEqual(self.client.post("/api/admin/review/bulk/", {"ids": [1], "status": "Approved"}, format="json").status_code, 403)

    def test_bad_input_is_rejected_not_crashed(self):
        self.assertEqual(self.client.get("/api/expenses/?business=abc").status_code, 400)
        base = {"business": self.business.pk, "name": "x", "category": "c"}
        self.assertEqual(self.client.post("/api/expenses/", {**base, "minimum": -1}).status_code, 400)
        self.assertEqual(self.client.post("/api/expenses/", {**base, "minimum": 9, "maximum": 1}).status_code, 400)
        self.assertEqual(self.client.post("/api/staff/", {"business": self.business.pk, "position": "x", "monthly_salary": -5}).status_code, 400)


class QuestionnaireTests(Base):
    def test_save_resume_and_sync_without_reasking(self):
        first = self.client.get(self.url("questionnaire/")).data
        self.assertEqual(first["answers"]["name"], "Momo House")
        saved = self.client.put(self.url("questionnaire/"), {"answers": {
            "business_type": "Restaurant", "industry": "Hospitality", "monthly_rent": "40000",
            "revenue_expected": "300000", "district": "Lalitpur"}}, format="json")
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertGreater(saved.data["progress"], first["progress"])
        self.business.refresh_from_db()
        self.assertEqual(self.business.district, "Lalitpur")
        self.assertEqual(self.business.premises.monthly_rent, Decimal("40000"))
        self.assertEqual(self.business.finance.revenue, Decimal("300000"))

    def test_validation_and_completion(self):
        bad = self.client.put(self.url("questionnaire/"), {"answers": {"available_capital": "-5"}}, format="json")
        self.assertEqual(bad.status_code, 400)
        incomplete = self.client.put(self.url("questionnaire/"), {"answers": {}, "complete": True}, format="json")
        self.assertEqual(incomplete.status_code, 400)
        answers = {"business_type": "Restaurant", "industry": "Hospitality", "district": "Lalitpur",
                   "premises_type": "rented", "products": "Momo", "customers": "Students",
                   "expected_employees": "3", "objectives": "Break even"}
        done = self.client.put(self.url("questionnaire/"), {"answers": answers, "complete": True}, format="json")
        self.assertEqual(done.status_code, 200, done.data)
        self.assertIsNotNone(done.data["completed_at"])

    def test_existing_journey_uses_reported_total_once(self):
        self.business.stage = "existing"
        self.business.save()
        keys = [q["key"] for g in self.client.get(self.url("questionnaire/")).data["groups"] for q in g["questions"]]
        self.assertIn("monthly_revenue", keys)
        self.assertNotIn("launch_date", keys)
        self.client.put(self.url("questionnaire/"), {"answers": {"monthly_revenue": "500000", "monthly_expenses": "400000"}}, format="json")
        numbers = calculate(self.business)
        self.assertEqual((numbers["expense_basis"], numbers["profit"]), ("reported_total", Decimal("100000.00")))
        m.Expense.objects.create(business=self.business, name="Supplies", category="Operating", type="monthly", minimum=100, maximum=100)
        # Partial itemising keeps the reported total; it must not shrink costs to the one item entered.
        self.assertEqual(calculate(self.business)["monthly_max"], Decimal("400000.00"))


class FinanceTests(Base):
    def test_scenarios_break_even_and_owned_premises(self):
        m.Expense.objects.create(business=self.business, name="Oven", category="Assets", minimum=100, typical=120, maximum=200)
        m.PremisesPlan.objects.create(business=self.business, monthly_rent=1000, deposit_months=2, utilities=50)
        m.FinancialPlan.objects.create(business=self.business, revenue=5000, variable_cost=2000, contingency_percent=10)
        numbers = calculate(self.business)
        self.assertEqual(numbers["startup_with_contingency"], Decimal("2420.00"))
        self.assertEqual(numbers["scenarios"]["expected"]["startup"], Decimal("2332.00"))
        self.assertEqual(numbers["break_even_revenue"], Decimal("1750.00"))
        self.business.premises_type = "owned"
        self.business.save()
        owned = calculate(self.business)
        self.assertEqual((owned["deposit"], owned["rent_and_utilities"]), (Decimal("0.00"), Decimal("50.00")))


class ReportTests(Base):
    def test_versions_edit_and_pdf_for_both_journeys(self):
        for stage, count in (("new", 20), ("existing", 15)):
            self.business.stage = stage
            self.business.name = "Momo घर"
            self.business.save()
            report = self.client.post(self.url("reports/"), {}, format="json")
            self.assertEqual(report.status_code, 201, report.data)
            self.assertGreaterEqual(len(report.data["sections"]), count - 1)
        self.assertEqual(report.data["version"], 2)
        edited = self.client.patch(f"/api/reports/{report.data['id']}/", {"sections": [{"id": "summary", "body": "Mine <b>"}]}, format="json")
        self.assertEqual(edited.data["sections"][0]["source"], "edited")
        response = self.client.get(f"/api/reports/{report.data['id']}/report.pdf")
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))


class FakeResponse:
    def __init__(self, status_code=200, data=None):
        self.status_code, self.data = status_code, data

    def json(self):
        return self.data


def reply(text):
    return FakeResponse(data={"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]})


@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model"})
class AdvisorTests(Base):
    def ask(self, **data):
        return self.client.post(self.url("advisor/"), {"question": "How do I start?", **data}, format="json")

    def test_conversation_history_is_sent_and_saved(self):
        with patch("requests.post", return_value=reply("Dine-in or takeaway?")) as post:
            first = self.ask()
            second = self.ask(conversation=first.data["conversation"])
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual([c["role"] for c in post.call_args.kwargs["json"]["contents"]], ["user", "model", "user"])
        self.assertIn("Momo House", post.call_args.kwargs["json"]["systemInstruction"]["parts"][0]["text"])
        self.assertEqual(m.Message.objects.count(), 4)
        self.assertEqual(m.AIUsage.objects.filter(outcome="ok").count(), 2)

    def test_unverified_figures_are_flagged(self):
        with patch("requests.post", return_value=reply("The fee is NPR 5000.")):
            self.assertIn("unverified", self.ask().data["answer"])

    def test_failures_are_safe_and_not_saved(self):
        cases = [
            (FakeResponse(429), "quota", 503), (FakeResponse(404), "model", 503), (FakeResponse(401), "auth", 503),
            (FakeResponse(data={"promptFeedback": {"blockReason": "SAFETY"}}), "blocked", 422),
            (FakeResponse(data={"candidates": []}), "empty", 502),
            (requests.Timeout(), "timeout", 504), (requests.ConnectionError("test-key"), "network", 503),
        ]
        for outcome, code, http in cases:
            kwargs = {"side_effect": outcome} if isinstance(outcome, Exception) else {"return_value": outcome}
            with self.subTest(code), patch("requests.post", **kwargs):
                response = self.ask()
                self.assertEqual((response.status_code, response.data["error"]), (http, code))
                self.assertNotIn("test-key", str(response.data))
        self.assertFalse(m.Message.objects.exists())


class ImportTests(Base):
    def workbook(self, fee=120):
        book = Workbook()
        sheet = book.active
        sheet.title = "Registration_fees"
        sheet.append(["fee_id", "sub_category", "entity_type", "application_type", "authority", "authority_level", "fee_npr", "confidence", "source_url"])
        sheet.append(["T-1", "Local registration", "All entity types", "New", "Test Office (KMC)", "Local", fee, "Secondary", "https://example.org/a"])
        out = io.BytesIO()
        book.save(out)
        out.seek(0)
        out.name = "t.xlsx"
        return out

    def test_reimport_conflict_supersede_and_location(self):
        spreadsheet(self.workbook(), commit=True, user=self.admin)
        self.assertEqual(spreadsheet(self.workbook(), commit=True, user=self.admin)["imported"], 0)
        first = m.ReferenceRecord.objects.get()
        self.client.force_authenticate(self.admin)
        self.client.post(f"/api/admin/review/{first.pk}/", {"status": "Approved"})
        changed = spreadsheet(self.workbook(150), commit=True, user=self.admin)
        self.assertEqual(changed["changed"], 1)
        second = m.ReferenceRecord.objects.latest("id")
        self.client.post("/api/admin/review/bulk/", {"ids": [second.pk], "status": "Approved"}, format="json")
        first.refresh_from_db()
        self.assertEqual(first.status, "Expired")
        self.client.force_authenticate(self.owner)
        listed = lambda: self.client.get(f"/api/references/?business={self.business.pk}").data["count"]  # noqa: E731
        self.business.municipality = "Pokhara Metropolitan City"
        self.business.save()
        self.assertEqual(listed(), 0)
        self.business.municipality = "Kathmandu"
        self.business.save()
        self.assertEqual(listed(), 1)
        self.assertNotIn("original", self.client.get("/api/references/").data["results"][0])

    def test_corrupt_upload(self):
        self.client.force_authenticate(self.admin)
        bad = io.BytesIO(b"not a zip")
        bad.name = "x.xlsx"
        self.assertEqual(self.client.post("/api/admin/import/", {"file": bad}, format="multipart").status_code, 400)

    @skipUnless(REAL_WORKBOOK.exists(), "BizPilot_merged_data.xlsx not available")
    def test_real_workbook(self):
        with REAL_WORKBOOK.open("rb") as handle:
            result = spreadsheet(handle, commit=True, user=self.admin)
        self.assertEqual(result["per_sheet"]["Items"], 372)
        self.assertEqual(result["per_sheet"]["Registration_fees"], 140)
        self.assertEqual(result["per_sheet"]["Premises_rules"], 3)
        records = m.ReferenceRecord.objects
        self.assertFalse(records.exclude(status="Pending Review").exists())
        self.assertGreater(records.filter(kind="Items", minimum__isnull=False).count(), 300)
        self.assertEqual(records.get(external_key="Registration_fees|REG-002").minimum, Decimal("4500"))
        self.assertEqual(records.get(name="Employer - gratuity").minimum, Decimal("8.33"))
        self.assertEqual(records.get(name="Statutory minimum remuneration - Monthly").minimum, Decimal("19550"))
        with REAL_WORKBOOK.open("rb") as handle:
            self.assertEqual(spreadsheet(handle, commit=True, user=self.admin)["imported"], 0)


class PlatformTests(Base):
    def test_dashboard_checklist_notifications_and_health(self):
        board = self.client.get(self.url("dashboard/")).data
        self.assertTrue(board["next_actions"])
        self.assertGreater(self.client.post(self.url("starter-checklist/")).data["created"], 0)
        self.assertEqual(self.client.post(self.url("starter-checklist/")).data["created"], 0)
        m.ComplianceTask.objects.create(business=self.business, title="Renew", due_date=timezone.localdate())
        self.assertIn("Renew", self.client.get("/api/notifications/").data[0]["text"])
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/health/").data, {"status": "ok", "database": "ok"})

    def test_admin_tools(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/admin/users/").data["count"], 3)
        self.client.patch(f"/api/admin/users/{self.other.pk}/", {"is_active": False}, format="json")
        self.assertEqual(self.client.get("/api/admin/audit/").data[0]["action"], "user.status")
        self.assertEqual(self.client.get("/api/admin/quality/").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/stats/").data["users"], 3)
