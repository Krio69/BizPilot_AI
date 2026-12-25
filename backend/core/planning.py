"""Rule-based roadmap, observations and next actions. No invented figures."""
from . import models as m
from .finance import calculate
from .questionnaire import state as questionnaire_state
from .references import applicable, summarise


def answers_for(business):
    record = m.QuestionnaireResponse.objects.filter(business=business).first()
    return (record.answers if record else {}), record


def _step(key, title, done, page, detail):
    return {"key": key, "title": title, "done": bool(done), "page": page, "detail": detail}


def roadmap(business, numbers, record):
    onboarding = _step("onboarding", "Complete guided questions", record and record.completed_at, "onboarding", "Your answers drive every recommendation.")
    costs = _step("costs", "Itemise startup and monthly costs", business.expenses.exists(), "costs", "Add equipment, fit-out, utilities and services with your own quotes.")
    finance = _step("finance", "Set revenue assumptions", numbers["revenue"], "finance", "Enter low, expected and high revenue to compare scenarios.")
    report = _step("report", "Generate your report", business.reports.exists(), "reports", "Review, edit and download the PDF.")
    staff = _step("staff", "Plan staff and salaries", not business.expected_employees or business.staff.exists(), "staff", "Check approved employment rules before hiring.")
    if business.stage == "new":
        return [
            onboarding,
            _step("structure", "Decide the legal structure", business.legal_structure not in ("", "Not decided"), "onboarding", "This determines where and how you register."),
            _step("compliance", "Build a registration checklist", business.tasks.exists(), "compliance", "Confirm each requirement with the relevant authority."),
            _step("premises", "Plan premises", business.premises_type == "owned" or hasattr(business, "premises"), "premises", "Record rent, deposit, utilities and maintenance."),
            costs, staff, finance, report,
        ]
    return [onboarding, finance, costs, staff,
            _step("advisor", "Discuss priorities with the AI Advisor", business.conversations.exists(), "advisor", "Ask about your biggest challenge first."),
            report]


def observations(business, numbers, answers):
    """Statements derived only from the owner's own figures."""
    notes = []
    revenue, cost, profit = numbers["revenue"], numbers["monthly_max"], numbers["profit"]
    if revenue and cost:
        if profit < 0:
            notes.append(("risk", f"Monthly costs exceed revenue by NPR {-profit:,.0f}. Review the largest cost lines and pricing first."))
        else:
            notes.append(("info", f"On your figures, the estimated margin is {numbers['profit_margin_percent']}% of revenue."))
        if numbers["breakdown"] and numbers["expense_basis"] == "itemised":
            name, value = max(numbers["breakdown"].items(), key=lambda item: item[1])
            notes.append(("info", f"Largest monthly cost: {name} (NPR {value:,.0f}, {value * 100 / cost:.0f}% of costs)."))
    budget, capital = business.investment_budget, business.available_capital
    if business.stage == "new" and budget and capital and budget > capital:
        notes.append(("risk", f"Your stated budget of NPR {budget:,.0f} is NPR {budget - capital:,.0f} more than the capital you reported (NPR {capital:,.0f})."))
    if numbers["funding_gap"]:
        notes.append(("risk", f"Funding gap of NPR {numbers['funding_gap']:,.0f} against the capital you reported."))
    if business.investment_budget and numbers["startup_with_contingency"] > business.investment_budget:
        notes.append(("risk", "Estimated startup cost is above your stated budget."))
    if numbers["break_even_revenue"] and revenue and revenue < numbers["break_even_revenue"]:
        notes.append(("risk", f"Revenue is below the break-even level of NPR {numbers['break_even_revenue']:,.0f} a month."))
    return [{"level": level, "text": text} for level, text in notes]


def recommendations(business, answers):
    """General good practice, labelled as suggestions rather than findings."""
    if business.stage == "new":
        items = [
            "Talk to at least 15 potential customers before committing to a lease or equipment.",
            "Collect three supplier quotes for each major startup item and record them as cost items.",
            "Keep a contingency and several months of operating cash in reserve.",
            "Run a small trial (pop-up, pre-orders or pilot clients) to test price and demand.",
        ]
        if answers.get("competitors"):
            items.append("Write down how your offer differs from the competitors you named, in one sentence.")
    else:
        items = [
            "Record sales and expenses weekly so decisions rest on actual figures.",
            "Rank costs by size and renegotiate or re-tender the top three.",
            "Find which products or services earn the most margin and promote those first.",
            "Collect customer contacts with consent and follow up on repeat purchases.",
        ]
        if answers.get("challenges"):
            items.append("Turn your main challenge into one measurable 30-day target with an owner.")
    return items


def activity(business, limit=6):
    """The owner's latest changes to this business."""
    items = [(x.updated_at, f"Cost item: {x.name}") for x in business.expenses.order_by("-updated_at")[:limit]]
    items += [(x.updated_at, f"Staff plan: {x.position}") for x in business.staff.order_by("-updated_at")[:limit]]
    items += [(x.updated_at, f"{'Completed' if x.complete else 'Task'}: {x.title}") for x in business.tasks.order_by("-updated_at")[:limit]]
    items += [(x.created_at, f"Report version {x.version} generated") for x in business.reports.order_by("-created_at")[:limit]]
    items.append((business.created_at, "Business profile created"))
    items.sort(key=lambda item: item[0], reverse=True)
    return [{"at": at, "text": text} for at, text in items[:limit]]


def dashboard(business):
    numbers = calculate(business)
    answers, record = answers_for(business)
    steps = roadmap(business, numbers, record)
    fees = [summarise(r) for r in applicable(business, "Registration_fees")]
    warnings = list(numbers["warnings"])
    if not fees:
        warnings.append("No approved registration references apply yet. Requirements need verification with the relevant authority.")
    tasks = list(business.tasks.values_list("complete", flat=True))
    return {
        "setup": {"completed": bool(record and record.completed_at),
                  "progress": questionnaire_state(business)["progress"]},
        "compliance": {"total": len(tasks), "done": sum(tasks)},
        "activity": activity(business),
        "summary": numbers,
        "progress": round(100 * sum(s["done"] for s in steps) / len(steps)),
        "roadmap": steps,
        "next_actions": [s for s in steps if not s["done"]][:3],
        "observations": observations(business, numbers, answers),
        "recommendations": recommendations(business, answers),
        "warnings": warnings,
        "approved_registration_count": len(fees),
    }
