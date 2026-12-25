"""Regression tests for defects found during the release-readiness review."""
import io
import sqlite3
import tempfile
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.contrib import admin as django_admin
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APIClient

from . import models as m
from .finance import calculate
from .test_platform import PASSWORD, Base, reply


class MalformedInputTests(Base):
    def test_json_that_is_not_an_object_is_rejected(self):
        anonymous = APIClient()
        for path in ("/api/auth/login/", "/api/auth/register/", "/api/auth/password-reset/"):
            self.assertEqual(anonymous.post(path, [1, 2], format="json").status_code, 400, path)
        self.assertEqual(self.client.post(self.url("advisor/"), [1], format="json").status_code, 400)

    def test_non_text_credentials_do_not_crash(self):
        anonymous = APIClient()
        response = anonymous.post("/api/auth/login/", {"username": {"a": 1}, "password": 5}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_malformed_json_fields_are_rejected(self):
        for assumptions in ([1], "text", {"revenue_low": {"x": 1}}, {"revenue_low": "-4"}):
            response = self.client.post("/api/financial-plans/", {"business": self.business.pk, "assumptions": assumptions}, format="json")
            self.assertEqual(response.status_code, 400, assumptions)
        response = self.client.post("/api/plans/", {"business": self.business.pk, "sections": [1]}, format="json")
        self.assertEqual(response.status_code, 400)
        report = self.client.post(self.url("reports/"), {}, format="json").data
        edited = self.client.patch(f"/api/reports/{report['id']}/", {"sections": [{"id": ["x"], "body": "y"}]}, format="json")
        self.assertEqual(edited.status_code, 200)

    def test_absurd_quantity_is_rejected(self):
        response = self.client.post("/api/expenses/", {"business": self.business.pk, "name": "x", "category": "c",
                                                       "quantity": "999999999999", "maximum": "99999999999999"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_other_owners_business_is_refused_before_validation(self):
        foreign = m.Business.objects.create(owner=self.other, name="Theirs")
        m.PremisesPlan.objects.create(business=foreign)
        for target in (foreign.pk, 999999):
            response = self.client.post("/api/premises/", {"business": target}, format="json")
            self.assertEqual(response.status_code, 403, response.data)


class ThrottleTests(Base):
    def test_forwarded_header_cannot_bypass_login_limit(self):
        cache.clear()
        anonymous = APIClient()
        codes = [anonymous.post("/api/auth/login/", {"username": "asha", "password": "no"},
                                HTTP_X_FORWARDED_FOR=f"10.0.0.{i}").status_code for i in range(12)]
        self.assertEqual(codes[-1], 429)


class FinanceHonestyTests(Base):
    def test_partial_itemising_never_understates_costs(self):
        self.business.stage = "existing"
        self.business.save()
        m.FinancialPlan.objects.create(business=self.business, revenue=500000,
                                       assumptions={"reported_monthly_expenses": "400000"})
        m.Expense.objects.create(business=self.business, name="Supplies", category="Operating",
                                 type="monthly", minimum=100, maximum=100)
        numbers = calculate(self.business)
        self.assertEqual(numbers["monthly_max"], Decimal("400000.00"))
        self.assertEqual(numbers["profit"], Decimal("100000.00"))
        self.assertEqual(numbers["expense_basis"], "reported_with_items")
        self.assertEqual(sum(numbers["breakdown"].values()), Decimal("400000.00"))
        # Once the itemised costs exceed the reported total, the items are used on their own.
        m.Expense.objects.create(business=self.business, name="Stock", category="Operating",
                                 type="monthly", minimum=450000, maximum=450000)
        numbers = calculate(self.business)
        self.assertEqual((numbers["monthly_max"], numbers["expense_basis"]), (Decimal("450100.00"), "itemised"))


class QuestionnaireClearTests(Base):
    def test_blanking_an_answer_clears_the_saved_value(self):
        url = self.url("questionnaire/")
        self.client.put(url, {"answers": {"revenue_expected": "900", "revenue_low": "100", "district": "Lalitpur"}}, format="json")
        state = self.client.put(url, {"answers": {"revenue_expected": "", "revenue_low": "", "district": "", "name": ""}}, format="json").data
        for key in ("revenue_expected", "revenue_low", "district"):
            self.assertEqual(state["answers"].get(key, ""), "", key)
        self.business.refresh_from_db()
        self.assertEqual((self.business.district, self.business.name), ("", "Momo House"))


class ProvenanceTests(Base):
    def reference(self):
        return m.ReferenceRecord.objects.create(kind="Items", name="Oven", status="Approved", minimum=100,
                                                maximum=200, data_quality="Market estimate")

    def add(self, **extra):
        record = self.reference()
        body = {"business": self.business.pk, "name": "Oven", "category": "Assets and equipment",
                "minimum": "100", "maximum": "200", "reference": record.pk, **extra}
        return record, self.client.post("/api/expenses/", body, format="json")

    def test_cost_from_approved_record_is_labelled(self):
        record, response = self.add()
        self.assertEqual(response.data["source"], f"Approved reference #{record.pk} (Market estimate)")

    def test_changed_amount_is_labelled_as_user_entered(self):
        record, response = self.add(maximum="500")
        self.assertEqual(response.data["source"], f"User-entered, based on reference #{record.pk}")

    def test_edited_ai_section_keeps_its_origin(self):
        report = m.BusinessReport.objects.create(
            business=self.business, version=1, kind="new", title="t",
            sections=[{"id": "ai", "title": "AI", "body": "old", "source": "ai"}])
        for body in ("new", "newer"):
            data = self.client.patch(f"/api/reports/{report.pk}/", {"sections": [{"id": "ai", "body": body}]}, format="json").data
        self.assertEqual((data["sections"][0]["source"], data["sections"][0]["original_source"]), ("edited", "ai"))

    def test_reports_disclose_assumptions(self):
        m.FinancialPlan.objects.create(business=self.business, revenue=5000, contingency_percent=10)
        for stage in ("new", "existing"):
            self.business.stage = stage
            self.business.save()
            sections = {s["id"]: s for s in self.client.post(self.url("reports/"), {}, format="json").data["sections"]}
            self.assertIn("Contingency: 10", sections["assumptions"]["body"], stage)


class AccountHardeningTests(Base):
    def test_email_change_needs_the_password(self):
        refused = self.client.patch("/api/auth/me/", {"email": "new@example.org"}, format="json")
        self.assertEqual(refused.status_code, 400)
        allowed = self.client.patch("/api/auth/me/", {"email": "new@example.org", "current_password": PASSWORD}, format="json")
        self.assertEqual((allowed.status_code, allowed.data["email"]), (200, "new@example.org"))
        unchanged = self.client.patch("/api/auth/me/", {"email": "new@example.org", "first_name": "A"}, format="json")
        self.assertEqual(unchanged.status_code, 200)


@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model"})
class AIReportTests(Base):
    def test_ai_figures_are_flagged_in_reports(self):
        with patch("requests.post", return_value=reply("- Budget NPR 9000 for the licence.")):
            data = self.client.post(self.url("reports/"), {"include_ai": True}, format="json").data
        body = next(s["body"] for s in data["sections"] if s["id"] == "ai")
        self.assertIn("unverified", body)

    def test_ai_reports_share_the_advisor_rate_limit(self):
        cache.clear()
        with patch("requests.post", return_value=reply("- Do research.")):
            codes = [self.client.post(self.url("reports/"), {"include_ai": True}, format="json").status_code
                     for _ in range(17)]
        self.assertEqual(codes[-1], 429)


class OperationsTests(Base):
    def test_adaptive_questions_follow_the_industry(self):
        url = self.url("questionnaire/")
        hidden = self.client.put(url, {"answers": {"industry": "IT and software"}}, format="json").data
        shown = self.client.put(url, {"answers": {"industry": "Hospitality"}}, format="json").data
        question = next(q for g in shown["groups"] for q in g["questions"] if q["key"] == "service_mode")
        self.assertEqual(question["show_if"], {"industry": "Hospitality"})
        self.assertIsNotNone(hidden)

    def test_approved_records_cannot_be_edited_in_django_admin(self):
        record = m.ReferenceRecord.objects.create(kind="Items", name="Oven", status="Approved")
        admin_class = django_admin.site._registry[m.ReferenceRecord]
        self.assertIn("minimum", admin_class.get_readonly_fields(None, record))
        record.status = "Pending Review"
        self.assertIn("status", admin_class.get_readonly_fields(None, record))
        self.assertNotIn("minimum", admin_class.get_readonly_fields(None, record))

    def test_backup_command_writes_a_verified_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "live.sqlite3"
            with closing(sqlite3.connect(source)) as connection:
                connection.execute("create table t(x)")
                connection.commit()
            config = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": source}}
            out = io.StringIO()
            with override_settings(DATABASES=config):
                call_command("backup_db", to=str(Path(folder) / "out"), stdout=out)
            self.assertIn("verified", out.getvalue())
            self.assertEqual(len(list((Path(folder) / "out").glob("*.sqlite3"))), 1)


@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model"})
class GroundingTests(Base):
    def test_comparisons_are_computed_for_the_model(self):
        self.business.investment_budget, self.business.available_capital = 1500000, 800000
        self.business.save()
        with patch("requests.post", return_value=reply("ok")) as post:
            self.client.post(self.url("advisor/"), {"question": "Can I afford it?"}, format="json")
        prompt = post.call_args.kwargs["json"]["systemInstruction"]["parts"][0]["text"]
        self.assertIn("NPR 700,000 more than the capital", prompt)
        self.assertIn('"STARTUP_ITEMS": 0', prompt)

    def test_only_matching_price_items_are_sent(self):
        for name in ("Flex banner printing", "Deep freezer"):
            m.ReferenceRecord.objects.create(kind="Items", name=name, status="Approved", minimum=1)
        rule = m.ReferenceRecord.objects.create(kind="Premises_rules", name="Rent tax", status="Approved")
        with patch("requests.post", return_value=reply("The cost is NPR 5.")):
            data = self.client.post(self.url("advisor/"), {"question": "Which freezer should I buy?"}, format="json").data
        self.assertEqual({r["name"] for r in data["approved_references"]}, {"Deep freezer", rule.name})

    def test_unentered_amounts_are_not_reported_as_zero(self):
        self.business.stage = "existing"
        self.business.save()
        m.FinancialPlan.objects.create(business=self.business, revenue=5000)
        sections = {s["id"]: s for s in self.client.post(self.url("reports/"), {}, format="json").data["sections"]}
        self.assertIn("Available capital: Not entered", sections["financial"]["body"])
        self.assertEqual(sections["financial"]["table"]["rows"][0][1], "None entered")


class LegalStructureTests(Base):
    def test_only_listed_structures_are_accepted(self):
        url = f"/api/businesses/{self.business.pk}/"
        self.assertEqual(self.client.patch(url, {"legal_structure": "Okay"}, format="json").status_code, 400)
        for value in ("Partnership Firm", ""):
            self.assertEqual(self.client.patch(url, {"legal_structure": value}, format="json").status_code, 200, value)
        m.Business.objects.filter(pk=self.business.pk).update(legal_structure="Old text")
        unchanged = self.client.patch(url, {"legal_structure": "Old text", "name": "New name"}, format="json")
        self.assertEqual(unchanged.status_code, 200, unchanged.data)
