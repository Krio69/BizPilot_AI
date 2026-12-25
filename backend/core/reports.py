"""Report assembly. Every section records where its content came from."""
from django.db import transaction
from django.db.models import Max

from . import models as m
from .ai import advisor
from .ai.provider import AIError
from .planning import answers_for, dashboard
from .references import applicable, summarise

MISSING = "Data unavailable. Add this information and regenerate the report."
SOURCES = {
    "user": "User-entered information",
    "calculated": "Calculated from user inputs",
    "verified": "Approved reference records",
    "ai": "AI-generated suggestion (not verified)",
    "suggestion": "Rule-based suggestion (not verified)",
    "edited": "Edited by the user",
}
TITLES = {"new": "Business Startup and Feasibility Report", "existing": "Business Performance and Growth Report"}


def npr(value):
    return "Unavailable" if value is None else f"NPR {value:,.0f}"


def entered(value):
    """An amount the owner supplies; zero means it was never filled in."""
    return npr(value) if value else "Not entered"


def section(key, title, body, source, table=None):
    data = {"id": key, "title": title, "body": (body or "").strip() or MISSING, "source": source}
    if table and table["rows"]:
        data["table"] = table
    return data


def table(columns, rows):
    return {"columns": columns, "rows": [[str(c) for c in row] for row in rows]}


def lines(*pairs):
    return "\n".join(f"{label}: {value}" for label, value in pairs if value not in (None, "", 0))


def bullets(items):
    return "\n".join(f"- {item}" for item in items)


def reference_section(business, key, title, kind, fallback):
    records = [summarise(r) for r in applicable(business, kind)]
    if not records:
        return section(key, title, fallback, "verified")
    rows = []
    for r in records[:30]:
        amount = "-"
        if r["minimum"] is not None:
            amount = f"{r['minimum']:,.2f}".rstrip("0").rstrip(".")
            if r["maximum"] not in (None, r["minimum"]):
                amount += " - " + f"{r['maximum']:,.2f}".rstrip("0").rstrip(".")
        confidence = "Official" if r["official"] else f"{r['confidence']} (confirm)"
        rows.append([r["name"], amount, r["unit"] or "-", confidence, r["source_url"] or r["source"] or "-"])
    note = "Approved by a BizPilot reviewer. Confirm current requirements with the relevant authority."
    if len(records) > 30:
        note += f" Showing 30 of {len(records)} applicable records."
    return section(key, title, note, "verified", table(["Requirement", "Amount", "Unit", "Confidence", "Source"], rows))


def build_sections(business):
    board = dashboard(business)
    numbers = board["summary"]
    answers, _ = answers_for(business)
    get = lambda key: answers.get(key, "")  # noqa: E731
    place = ", ".join(x for x in (business.municipality, business.district, business.province) if x) or "location not set"

    expense_rows = [[e.name, e.category, e.quantity, npr(e.minimum * e.quantity), npr(e.maximum * e.quantity), e.source]
                    for e in business.expenses.filter(type="startup").order_by("category", "id")]
    staff_rows = [[s.position, s.count, npr(s.monthly_salary), npr((s.monthly_salary + s.benefits + s.overtime) * s.count)]
                  for s in business.staff.order_by("id")]
    cost_table = table(["Monthly cost", "Amount"], [[k, npr(v)] for k, v in numbers["breakdown"].items()])
    scenario_table = table(
        ["Scenario", "Startup", "Monthly cost", "Monthly revenue", "Monthly profit"],
        [[name.title(), npr(s["startup"]) if s["startup"] else "None entered", npr(s["monthly_cost"]), npr(s["revenue"]), npr(s["profit"])]
         for name, s in numbers["scenarios"].items()],
    )
    observations = bullets(o["text"] for o in board["observations"])
    warnings = bullets(board["warnings"])
    risks = bullets(o["text"] for o in board["observations"] if o["level"] == "risk")
    actions = bullets(f"{s['title']}: {s['detail']}" for s in board["next_actions"])

    if business.stage == "new":
        breakeven = (f"Break-even revenue: {npr(numbers['break_even_revenue'])} per month.\n{numbers['formulae']['break_even']}"
                     if numbers["break_even_revenue"] is not None else
                     "Break-even needs a revenue assumption higher than variable costs.")
        return [
            section("summary", "Executive summary",
                    f"{business.name} is a proposed {business.business_type or 'business'} in {place}.\n"
                    + lines(("Estimated startup need including contingency", npr(numbers["startup_with_contingency"]) if numbers["startup_with_contingency"] else ""),
                            ("Expected monthly profit on your assumptions", npr(numbers["profit"]) if numbers["revenue"] else ""))
                    + ("\n" + observations if observations else ""), "calculated"),
            section("concept", "Business concept", lines(("Industry", business.industry), ("Motivation", get("motivation")), ("Objectives", business.objectives), ("Target launch", get("launch_date"))), "user"),
            section("products", "Products and services", "\n".join(x for x in (get("products"), lines(("Service style", get("service_mode")), ("Capacity", get("seating") or get("capacity")), ("Supply", get("suppliers") or get("land_water")), ("Seasons", get("season")))) if x), "user"),
            section("customers", "Target customers", lines(("Customers", get("customers")), ("Sales channels", get("sales_channels"))), "user"),
            section("market", "Market considerations", lines(("Competitors named", get("competitors")), ("Concerns", get("concerns")))
                    + "\nNo independent market research is included. Verify demand before investing.", "user"),
            reference_section(business, "registration", "Business registration", "Registration_fees",
                              "No approved registration reference applies. Requires verification with the relevant authority."),
            section("checklist", "Startup checklist", bullets(f"[{'x' if s['done'] else ' '}] {s['title']}" for s in board["roadmap"])
                    + ("\n" + bullets(f"[{'x' if t.complete else ' '}] {t.title}" for t in business.tasks.all()) if business.tasks.exists() else ""), "calculated"),
            section("equipment", "Equipment requirements", get("equipment") or ("See the itemised table." if expense_rows else ""), "user",
                    table(["Item", "Category", "Qty", "Low", "High", "Source"], expense_rows)),
            section("premises", "Premises planning", lines(("Arrangement", business.premises_type.title()), ("Monthly premises cost", npr(numbers["rent_and_utilities"]) if numbers["rent_and_utilities"] else ""), ("Security deposit", npr(numbers["deposit"]) if numbers["deposit"] else "")), "calculated"),
            reference_section(business, "employment", "Employment requirements", "Employment_rules",
                              "No approved employment reference. Requires verification with the relevant authority."),
            section("staff", "Staffing plan", f"Planned employees: {business.expected_employees}", "user",
                    table(["Position", "Count", "Salary each", "Monthly total"], staff_rows)),
            section("investment", "Startup investment", lines(("Low estimate", npr(numbers["startup_min"])), ("High estimate", npr(numbers["startup_max"])), ("With contingency", npr(numbers["startup_with_contingency"])), ("Available capital", entered(business.available_capital)), ("Funding gap", npr(numbers["funding_gap"]))) if numbers["startup_max"] else "", "calculated"),
            section("monthly", "Monthly expenses", f"Total (high): {npr(numbers['monthly_max'])}" if numbers["monthly_max"] else "", "calculated", cost_table),
            section("revenue", "Revenue scenarios", "Scenarios use your own revenue assumptions; they are not forecasts or guarantees." if numbers["revenue"] else "", "calculated", scenario_table if numbers["revenue"] else None),
            section("profit", "Profitability analysis", lines(("Monthly profit (conservative costs)", npr(numbers["profit"])), ("Margin", f"{numbers['profit_margin_percent']}%"), ("Months to recover startup cost", numbers["payback_months"])) if numbers["revenue"] else "", "calculated"),
            section("breakeven", "Break-even assessment", breakeven, "calculated"),
            section("marketing", "Marketing strategy", bullets([
                "State who the customer is and why they would choose you.",
                "Set up a map listing and one social channel your customers already use.",
                "Plan a launch offer with a fixed budget and measure enquiries and repeat purchases.",
            ]), "suggestion"),
            section("risk", "Risk assessment", "\n".join(x for x in (risks, warnings, lines(("Your concern", get("concerns")))) if x), "calculated"),
            section("recommendations", "Recommendations", bullets(board["recommendations"]), "suggestion"),
            section("actions", "Prioritized action plan", actions or "Core planning steps are complete. Review assumptions monthly.", "suggestion"),
        ]

    return [
        section("summary", "Executive summary", f"{business.name} is an operating {business.business_type or 'business'} in {place}.\n"
                + (observations or "Add revenue and expenses to assess performance."), "calculated"),
        section("profile", "Current business profile", lines(("Industry", business.industry), ("Years operating", get("years_operating")), ("Legal structure", business.legal_structure), ("Employees", business.expected_employees), ("Products and services", get("products")), ("Customers", get("customers"))), "user"),
        section("performance", "Business performance", lines(("Monthly revenue", npr(numbers["revenue"])), ("Monthly expenses", npr(numbers["monthly_max"])), ("Monthly profit", npr(numbers["profit"])), ("Margin", f"{numbers['profit_margin_percent']}%")) + "\nUnaudited figures based only on what you entered." if numbers["revenue"] else "", "calculated"),
        section("financial", "Financial assessment", lines(("Annualised profit at current rate", npr(numbers["annual_profit_estimate"])), ("Break-even revenue", npr(numbers["break_even_revenue"])), ("Available capital", entered(business.available_capital))) if numbers["revenue"] else "", "calculated", scenario_table if numbers["revenue"] else None),
        section("expenses", "Expense analysis", lines(("Rent and infrastructure (reported)", get("rent_reported")), ("Marketing (reported)", get("marketing_reported"))) or ("See the breakdown table." if numbers["breakdown"] else ""), "calculated", cost_table),
        section("operations", "Operational challenges", lines(("Challenges", get("challenges")), ("Operational problems", get("operational_problems"))), "user"),
        section("marketing", "Marketing performance", lines(("Current marketing", get("marketing_current")), ("Monthly marketing spend (NPR)", get("marketing_reported"))) + "\nTrack enquiries and sales per channel to measure performance; no campaign data is stored.", "user"),
        section("retention", "Customer retention", get("retention"), "user"),
        section("staff", "Employee management", f"Employees: {business.expected_employees}. Keep written contracts, attendance and payroll records.", "user",
                table(["Position", "Count", "Salary each", "Monthly total"], staff_rows)),
        section("optimization", "Cost optimization", bullets([
            "Review the largest cost lines first and request competing quotes.",
            "Separate fixed from variable costs and check each monthly.",
            "Measure waste, returns and idle time before cutting quality or staff.",
        ]), "suggestion"),
        section("growth", "Growth opportunities", lines(("Your growth plans", get("growth_plans")), ("Funding needs", get("funding_needs"))), "user"),
        section("expansion", "Expansion options", "Before expanding, confirm the current operation is consistently profitable, "
                "cost the new branch or product separately as startup items, and check permits for it.", "suggestion"),
        section("risk", "Business risks", "\n".join(x for x in (risks, warnings) if x), "calculated"),
        section("recommendations", "Recommendations", bullets(board["recommendations"]), "suggestion"),
        section("roadmap", "30/60/90-day improvement roadmap",
                "First 30 days:\n" + bullets([f"Start weekly sales and expense records.", f"Priority: {get('priorities') or 'choose one measurable improvement target.'}"])
                + "\nDays 31-60:\n" + bullets(["Act on the two largest cost or sales problems.", "Test one customer retention idea."])
                + "\nDays 61-90:\n" + bullets(["Compare results with the first month.", "Decide whether the numbers support your growth plans."]), "suggestion"),
    ]


def assumptions_section(business, numbers):
    finance = m.FinancialPlan.objects.filter(business=business).first()
    value = lambda name: getattr(finance, name) if finance else 0  # noqa: E731
    basis = {"itemised": "Itemised costs entered by the owner",
             "reported_total": "A single monthly total reported by the owner",
             "reported_with_items": "Itemised costs, topped up to the owner's reported monthly total"}
    body = "\n".join([
        f"Monthly revenue assumption: {npr(value('revenue')) if value('revenue') else 'not entered'}",
        f"Monthly variable costs: {npr(value('variable_cost')) if value('variable_cost') else 'not entered'}",
        f"Contingency: {value('contingency_percent'):g}% of startup cost",
        f"Opening cash: {npr(value('opening_cash')) if value('opening_cash') else 'not entered'}",
        f"Monthly cost basis: {basis[numbers['expense_basis']]}",
        "Missing information: " + (", ".join(numbers["missing"]) or "none detected"),
    ])
    formulae = table(["Figure", "How it is calculated"],
                     [[name.replace("_", " ").title(), rule] for name, rule in numbers["formulae"].items()])
    return section("assumptions", "Assumptions and data sources", body, "calculated", formulae)


def ai_section(business, user):
    provider = advisor.get_provider()
    if not provider.is_configured():
        return None, "AI recommendations were skipped: Gemini is not configured."
    references = advisor.references_for(business)
    request = ("Write the recommendations section of my business report: at most 6 prioritized, specific actions "
               "based on my profile and calculated figures. Plain text with '- ' bullets, no headings, no questions.")
    try:
        result = advisor.generate(provider, user, advisor.system_prompt(business, references),
                                  [{"role": "user", "content": request}])
    except AIError as exc:
        return None, f"AI recommendations were skipped: {exc.message}"
    body = result.text.replace("**", "")
    if advisor.FIGURE.search(body) and not any(r["kind"] != "Items" for r in references):
        body += "\n\nNote: figures above that are not from your own inputs are unverified."
    return section("ai", "AI recommendations", body, "ai"), None


def create_report(business, user, include_ai=False):
    sections = build_sections(business)
    sections.append(assumptions_section(business, dashboard(business)["summary"]))
    notice = None
    if include_ai:
        extra, notice = ai_section(business, user)
        if extra:
            sections.insert(-2, extra)
    with transaction.atomic():
        m.Business.objects.select_for_update().get(pk=business.pk)
        latest = business.reports.aggregate(value=Max("version"))["value"] or 0
        report = business.reports.create(version=latest + 1, kind=business.stage,
                                         title=TITLES[business.stage], sections=sections)
    return report, notice


def apply_edits(report, edits):
    """Only section text is editable; tables stay as generated."""
    by_id = {e["id"]: e.get("body") for e in edits if isinstance(e, dict) and isinstance(e.get("id"), str)}
    sections = []
    for item in report.sections:
        body = by_id.get(item["id"])
        if isinstance(body, str) and body != item["body"]:
            item = {**item, "body": body[:10000], "source": "edited",
                    "original_source": item.get("original_source", item["source"])}
        sections.append(item)
    report.sections = sections
    report.save()
    return report
