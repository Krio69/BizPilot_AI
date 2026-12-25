"""Deterministic financial engine. All money arithmetic uses Decimal."""
from decimal import ROUND_HALF_UP, Decimal

from .models import Expense, FinancialPlan, PremisesPlan, StaffPlan

ZERO = Decimal("0")
CENT = Decimal("0.01")


def q(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def to_decimal(value):
    try:
        number = Decimal(str(value))
    except ArithmeticError:
        return None
    return number if number.is_finite() and number >= 0 else None


def expected_cost(expense):
    if expense.typical is not None:
        return expense.typical
    return (expense.minimum + expense.maximum) / 2


def calculate(business):
    expenses = list(Expense.objects.filter(business=business))
    staff = list(StaffPlan.objects.filter(business=business))
    premises = PremisesPlan.objects.filter(business=business).first()
    finance = FinancialPlan.objects.filter(business=business).first()
    warnings = []

    def total(kind, pick):
        return sum((pick(x) * x.quantity for x in expenses if x.type == kind), ZERO)

    levels = {"min": lambda x: x.minimum, "expected": expected_cost, "max": lambda x: x.maximum}
    startup = {level: total("startup", pick) for level, pick in levels.items()}
    operating = {level: total("monthly", pick) for level, pick in levels.items()}

    salary = sum(((s.monthly_salary + s.benefits + s.overtime) * s.count for s in staff), ZERO)

    rent = deposit = ZERO
    if premises:
        monthly_rent = premises.monthly_rent + premises.rental_tax
        if business.premises_type == "owned":
            if monthly_rent:
                warnings.append("Premises are marked as owned, so rent, rental tax and deposit are excluded.")
            rent = premises.utilities + premises.maintenance
        else:
            rent = monthly_rent + premises.utilities + premises.maintenance
            deposit = premises.monthly_rent * premises.deposit_months

    revenue = finance.revenue if finance else ZERO
    variable = finance.variable_cost if finance else ZERO
    contingency = finance.contingency_percent if finance else ZERO
    opening = finance.opening_cash if finance else ZERO
    assumptions = (finance.assumptions if finance else None) or {}

    # An existing owner may give one monthly total instead of itemised costs.
    # It is used only when nothing is itemised, so costs are never counted twice.
    itemised = bool(operating["max"] or salary or rent or variable)
    reported = to_decimal(assumptions.get("reported_monthly_expenses"))
    expense_basis = "itemised"
    unitemised = {level: ZERO for level in levels}
    if reported and not itemised:
        operating = dict.fromkeys(levels, reported)
        expense_basis = "reported_total"
        warnings.append("Monthly costs use your single reported total. Itemise costs for a detailed breakdown.")
    elif reported:
        # Itemising may be only partly done. The part of the reported total not yet itemised is kept,
        # so adding one item can never make costs look smaller (or profit larger) than reported.
        unitemised = {level: max(ZERO, reported - (operating[level] + salary + rent + variable)) for level in levels}
        if unitemised["max"]:
            expense_basis = "reported_with_items"
            warnings.append("Itemised monthly costs are below your reported total, so the difference is still counted.")
        elif operating["max"] + salary + rent + variable - reported > reported / 10:
            warnings.append("Your itemised monthly costs exceed your reported total by more than 10%.")

    names = " ".join(f"{x.name} {x.category}".lower() for x in expenses if x.type == "monthly")
    if salary and ("salary" in names or "salaries" in names or "payroll" in names):
        warnings.append("Possible double count: salary appears in both cost items and the staff plan.")
    if rent and any(word in names.split() for word in ("rent", "rental")):
        warnings.append("Possible double count: rent appears in both cost items and the premises plan.")

    reserve = {level: startup_value + deposit for level, startup_value in startup.items()}
    monthly = {level: operating[level] + salary + rent + variable + unitemised[level] for level in levels}
    startup_contingency = reserve["max"] * contingency / 100
    required = reserve["max"] + startup_contingency
    profit = revenue - monthly["max"]
    fixed = monthly["max"] - variable
    contribution = revenue - variable
    break_even = fixed * revenue / contribution if revenue > 0 and contribution > 0 else None

    missing = []
    if not expenses and expense_basis == "itemised" and not reported:
        missing.append("cost items")
    if not revenue:
        missing.append("monthly revenue assumption")
    if business.expected_employees and not staff:
        missing.append("staff salary plan")
    if business.premises_type == "rented" and not premises and expense_basis == "itemised":
        missing.append("premises costs")
    if missing:
        warnings.append("Totals are incomplete. Missing: " + ", ".join(missing) + ".")

    scenario_revenue = {
        "conservative": to_decimal(assumptions.get("revenue_low")) or revenue,
        "expected": revenue,
        "optimistic": to_decimal(assumptions.get("revenue_high")) or revenue,
    }
    cost_level = {"conservative": "max", "expected": "expected", "optimistic": "min"}
    scenarios = {
        name: {
            "startup": q(reserve[level] * (1 + contingency / 100)),
            "monthly_cost": q(monthly[level]),
            "revenue": q(scenario_revenue[name]),
            "profit": q(scenario_revenue[name] - monthly[level]),
        }
        for name, level in cost_level.items()
    }

    monthly_items = {}
    for x in expenses:
        if x.type == "monthly":
            monthly_items[x.category] = monthly_items.get(x.category, ZERO) + x.maximum * x.quantity
    breakdown = dict(monthly_items)
    if expense_basis == "reported_total":
        breakdown = {"Reported total": operating["max"]}
    for label, value in (("Salaries and benefits", salary), ("Premises and utilities", rent), ("Variable costs", variable),
                         ("Not yet itemised", unitemised["max"])):
        if value:
            breakdown[label] = breakdown.get(label, ZERO) + value

    return {
        "currency": "NPR",
        "origin": "Deterministic calculation from user-entered values; no official cost guarantee",
        "startup_min": q(reserve["min"]),
        "startup_expected": q(reserve["expected"]),
        "startup_max": q(reserve["max"]),
        "startup_with_contingency": q(required),
        "monthly_min": q(monthly["min"]),
        "monthly_expected": q(monthly["expected"]),
        "monthly_max": q(monthly["max"]),
        "salary": q(salary),
        "rent_and_utilities": q(rent),
        "deposit": q(deposit),
        "revenue": q(revenue),
        "profit": q(profit),
        "profit_margin_percent": q(profit * 100 / revenue) if revenue else None,
        "annual_profit_estimate": q(profit * 12),
        "net_monthly_cashflow": q(profit),
        "available_capital": q(Decimal(business.available_capital)),
        "first_month_closing_cash": q(opening - required + profit),
        "funding_gap": q(max(ZERO, required - Decimal(business.available_capital))),
        "break_even_revenue": q(break_even) if break_even is not None else None,
        "payback_months": q(required / profit) if profit > 0 and required else None,
        "expense_basis": expense_basis,
        "breakdown": {k: q(v) for k, v in breakdown.items()},
        "scenarios": scenarios,
        "warnings": warnings,
        "missing": missing,
        "formulae": {
            "startup": "sum(startup quantity x unit cost) + rent x deposit months",
            "contingency": "startup x (1 + contingency %)",
            "monthly": "operating expenses + salary and benefits + premises + variable costs",
            "profit": "revenue - monthly maximum",
            "break_even": "fixed monthly costs / (1 - variable costs / revenue), if contribution is positive",
            "funding_gap": "startup with contingency - available capital (never below zero)",
            "cash": "opening cash - startup with contingency + monthly profit",
        },
    }
