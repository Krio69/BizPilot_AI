"""Configuration-driven questionnaire. Add or edit questions here; the UI renders them."""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import models as m
from .finance import to_decimal

PROVINCES = ["Koshi", "Madhesh", "Bagmati", "Gandaki", "Lumbini", "Karnali", "Sudurpashchim"]
INDUSTRIES = ["Hospitality", "Trading and retail", "Manufacturing", "IT and software", "Consulting", "Agriculture", "Education", "Health", "Tourism", "Other"]
STRUCTURES = ["Not decided", "Sole Proprietorship (industry)", "Sole Proprietorship (trading / service)", "Partnership Firm", "Private Limited Company", "Public Limited Company", "Non-profit Company"]
BOTH = ("new", "existing")


def question(key, label, kind="text", journeys=BOTH, required=False, **extra):
    return {"key": key, "label": label, "type": kind, "journeys": journeys, "required": required, **extra}


GROUPS = [
    ("concept", "Your business", [
        question("name", "What business do you want to start? (working name)", required=True, journeys=("new",), maps="business.name"),
        question("existing_name", "What is your business called?", required=True, journeys=("existing",), maps="business.name"),
        question("business_type", "What kind of business is it?", required=True, placeholder="e.g. Restaurant, grocery shop, software studio", maps="business.business_type"),
        question("industry", "Which industry does it belong to?", "select", required=True, options=INDUSTRIES, maps="business.industry"),
        question("motivation", "Why are you interested in this business?", "textarea", ("new",)),
        question("years_operating", "How many years has it been operating?", "number", ("existing",)),
        question("category", "More specific category (optional)", placeholder="e.g. Momo restaurant, hardware retail", maps="business.category"),
        question("legal_structure", "Legal structure", "select", options=STRUCTURES, maps="business.legal_structure", help="Choose 'Not decided' if you are unsure."),
    ]),
    ("location", "Location and premises", [
        question("province", "Province", "select", options=PROVINCES, maps="business.province"),
        question("district", "District", required=True, maps="business.district"),
        question("municipality", "Municipality / local level", maps="business.municipality", placeholder="e.g. Lalitpur Metropolitan City"),
        question("premises_type", "Do you rent or own the premises?", "select", required=True, options=["rented", "owned"], maps="business.premises_type"),
        question("monthly_rent", "Expected monthly rent (NPR)", "number", ("new",), show_if={"premises_type": "rented"}, maps="premises.monthly_rent"),
        question("deposit_months", "Security deposit (months of rent)", "number", ("new",), show_if={"premises_type": "rented"}, maps="premises.deposit_months"),
    ]),
    ("market", "Products and customers", [
        question("products", "Which products or services do you offer (or plan to)?", "textarea", required=True),
        question("customers", "Who are your target customers?", "textarea", required=True),
        question("service_mode", "Will customers dine in, take away, or both?", "select", options=["Dine-in", "Takeaway", "Both"], show_if={"industry": "Hospitality"}),
        question("seating", "How many seats or rooms do you plan for, or have now?", "number", show_if={"industry": "Hospitality"}),
        question("suppliers", "Where will your stock or raw materials come from?", "textarea", show_if={"industry": "Trading and retail"}),
        question("capacity", "What can you produce in a month, and with which machines?", "textarea", show_if={"industry": "Manufacturing"}),
        question("season", "Which months are your busy and quiet seasons?", "textarea", show_if={"industry": "Tourism"}),
        question("land_water", "What land, water and storage do you have access to?", "textarea", show_if={"industry": "Agriculture"}),
        question("sales_channels", "How will customers buy from you?", placeholder="Dine-in, delivery, online, wholesale..."),
        question("marketing_current", "What marketing do you do now?", "textarea", ("existing",)),
        question("retention", "How do you keep customers coming back?", "textarea", ("existing",)),
        question("competitors", "Who are your main competitors?", "textarea"),
    ]),
    ("resources", "Money, people and equipment", [
        question("investment_budget", "Total startup budget (NPR)", "number", ("new",), maps="business.investment_budget"),
        question("available_capital", "Capital you currently have (NPR)", "number", maps="business.available_capital"),
        question("equipment", "What equipment and infrastructure will you need?", "textarea", ("new",)),
        question("expected_employees", "How many people will you employ (or employ now)?", "number", required=True, maps="business.expected_employees"),
        question("monthly_revenue", "Monthly revenue (NPR)", "number", required=True, journeys=("existing",), maps="finance.revenue"),
        question("monthly_expenses", "Total monthly expenses (NPR)", "number", required=True, journeys=("existing",), maps="assumption.reported_monthly_expenses"),
        question("rent_reported", "Of which: rent and infrastructure (NPR)", "number", ("existing",)),
        question("marketing_reported", "Of which: marketing (NPR)", "number", ("existing",)),
        question("revenue_expected", "Expected monthly revenue once running (NPR)", "number", ("new",), maps="finance.revenue", help="An assumption, not a promise."),
        question("revenue_low", "Low-case monthly revenue (NPR)", "number", maps="assumption.revenue_low"),
        question("revenue_high", "High-case monthly revenue (NPR)", "number", maps="assumption.revenue_high"),
    ]),
    ("goals", "Concerns and goals", [
        question("concerns", "What concerns you most?", "textarea", ("new",)),
        question("challenges", "What business challenges are you facing?", "textarea", ("existing",), required=True),
        question("operational_problems", "Which day-to-day operations cause problems?", "textarea", ("existing",)),
        question("objectives", "What are your business objectives?", "textarea", required=True, maps="business.objectives"),
        question("growth_plans", "Growth or expansion plans", "textarea", ("existing",)),
        question("funding_needs", "Do you need funding? For what?", "textarea", ("existing",)),
        question("priorities", "What matters most in the next 90 days?", "textarea", ("existing",)),
        question("launch_date", "When do you want to launch?", "date", ("new",)),
    ]),
]


def questions_for(journey):
    return [q for _, _, items in GROUPS for q in items if journey in q["journeys"]]


def is_visible(q, answers):
    return all(str(answers.get(k, "")) == v for k, v in q.get("show_if", {}).items())


def _current_values(business):
    """Answers already known from the business profile, so they are not asked again."""
    finance = m.FinancialPlan.objects.filter(business=business).first()
    premises = m.PremisesPlan.objects.filter(business=business).first()
    sources = {"business": business, "finance": finance, "premises": premises}
    values = {}
    for q in questions_for(business.stage):
        target, _, field = q.get("maps", "").partition(".")
        if target == "assumption":
            value = (finance.assumptions or {}).get(field) if finance else None
        elif sources.get(target) is not None:
            value = getattr(sources[target], field)
        else:
            continue
        if value not in (None, "", 0):
            values[q["key"]] = value if isinstance(value, (str, int)) else str(value)
    return values


def state(business):
    record = m.QuestionnaireResponse.objects.filter(business=business).first()
    answers = {**(record.answers if record else {}), **_current_values(business)}
    visible = [q for q in questions_for(business.stage) if is_visible(q, answers)]
    answered = [q for q in visible if str(answers.get(q["key"], "")).strip()]
    groups = [
        {"key": key, "title": title, "questions": [q for q in items if business.stage in q["journeys"]]}
        for key, title, items in GROUPS
    ]
    return {
        "journey": business.stage,
        "groups": [g for g in groups if g["questions"]],
        "answers": answers,
        "progress": round(100 * len(answered) / len(visible)) if visible else 0,
        "missing_required": [q["key"] for q in visible if q["required"] and q not in answered],
        "completed_at": record.completed_at if record else None,
    }


def _clean(q, value):
    if value is None or str(value).strip() == "":
        return ""
    text = str(value).strip()
    if q["type"] == "number":
        number = to_decimal(text)
        if number is None or number >= 10**12:
            raise ValidationError({q["key"]: "Enter a number of zero or more."})
        if q["key"] in ("expected_employees", "years_operating") and (number != int(number) or number > 100000):
            raise ValidationError({q["key"]: "Enter a realistic whole number."})
        if q["key"] == "deposit_months" and number > 60:
            raise ValidationError({q["key"]: "Deposit cannot exceed 60 months."})
        return str(number)
    if q["type"] == "select" and text not in q["options"]:
        raise ValidationError({q["key"]: "Choose one of the listed options."})
    if q["type"] == "date":
        try:
            timezone.datetime.strptime(text, "%Y-%m-%d")
        except ValueError:
            raise ValidationError({q["key"]: "Use the format YYYY-MM-DD."})
    limit = 2000 if q["type"] == "textarea" else 100
    if len(text) > limit:
        raise ValidationError({q["key"]: f"Keep this under {limit} characters."})
    return text


def _clear(business, cleared):
    """Reset values the owner blanked, so an old figure does not silently come back."""
    finance = m.FinancialPlan.objects.filter(business=business).first()
    premises = m.PremisesPlan.objects.filter(business=business).first()
    records = {"business": business, "finance": finance, "premises": premises}
    for target, field in cleared:
        if target == "assumption":
            if finance:
                finance.assumptions = {k: v for k, v in (finance.assumptions or {}).items() if k != field}
        elif records[target] is not None:
            setattr(records[target], field, records[target]._meta.get_field(field).get_default())
    for record in (finance, premises):
        if record is not None:
            record.save()


@transaction.atomic
def save_answers(business, incoming, complete=False):
    if not isinstance(incoming, dict):
        raise ValidationError({"answers": "Expected an object of answers."})
    known = {q["key"]: q for q in questions_for(business.stage)}
    cleaned = {k: _clean(known[k], v) for k, v in incoming.items() if k in known}

    record, _ = m.QuestionnaireResponse.objects.get_or_create(business=business)
    record.answers = {**record.answers, **cleaned}

    updates = {}
    cleared = []
    for key, value in cleaned.items():
        target, _, field = known[key].get("maps", "").partition(".")
        if not target:
            continue
        if value != "":
            updates.setdefault(target, {})[field] = value
        elif field not in ("name", "premises_type"):  # these always need a value
            cleared.append((target, field))

    _clear(business, cleared)
    for field, value in updates.get("business", {}).items():
        setattr(business, field, int(float(value)) if field == "expected_employees" else value)
    business.save()

    if "premises" in updates:
        m.PremisesPlan.objects.update_or_create(business=business, defaults=updates["premises"])
    if "finance" in updates or "assumption" in updates:
        finance, _ = m.FinancialPlan.objects.get_or_create(business=business)
        for field, value in updates.get("finance", {}).items():
            setattr(finance, field, value)
        finance.assumptions = {**(finance.assumptions or {}), **updates.get("assumption", {})}
        finance.save()

    record.save()
    if complete:
        missing = state(business)["missing_required"]
        if missing:
            labels = [known[key]["label"] for key in missing]
            raise ValidationError({"missing": labels})
        record.completed_at = timezone.now()
        record.save()
    return record
