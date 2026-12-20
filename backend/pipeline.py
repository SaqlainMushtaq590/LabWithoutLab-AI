"""Single additional-cost rule for both structured catalog plans and agent plans."""
from decimal import Decimal
from backend.budget import calculate_budget
from backend.material_adapter import normalize_required_materials
from backend.request_adapter import convert_teacher_request
from backend.resources import calculate_resources, normalize_text, unit_scale
from backend.schemas import MaterialInput


def check_supplies(experiment, required, prices=None):
    """Inventory is for the class. A missing quote differs from a confirmed free item."""
    resources = calculate_resources(experiment, required)
    quotes = {}
    if prices is None:
        for material in experiment.materials:
            unit, factor = unit_scale(material.unit)
            if material.estimated_unit_cost_pkr > 0:
                quotes[normalize_text(material.name), unit] = material.estimated_unit_cost_pkr / factor
    else:
        for (name, unit), price in prices.items():
            base, factor = unit_scale(unit)
            quotes[normalize_text(name), base] = Decimal(str(price)) / factor

    purchases, issues, unpriced = [], [], []
    for row in resources["items"]:
        name, unit = row["name"], row["unit"]
        due = row["shortage"]
        row["additional_cost"] = 0.0
        if due is None:
            issues.append(f"Unit mismatch for {name}. Check the quantity and unit.")
            row["additional_cost"] = None
        elif due:
            rate = quotes.get((normalize_text(name), unit))
            if rate is None or normalize_text(name) in {"water", "clean water (ml)", "water_ml"}:
                row["additional_cost"] = None
                unpriced.append(name)
                hint = "Enter the actual water volume in mL." if unit == "ml" else "Check the stock or confirm a unit price."
                issues.append(f"{name} — short by {due:g} {unit}. {hint}")
            else:
                purchases.append(MaterialInput(name=name, quantity=due, unit=unit,
                                                estimated_unit_cost_pkr=rate))
    bill = calculate_budget(experiment.model_copy(update={"materials": purchases}))
    bill["materials_without_cost"] = unpriced
    by_key = {(x["name"], x["unit"]): x["line_total"] for x in bill["items"]}
    for row in resources["items"]:
        row["additional_cost"] = by_key.get((row["name"], row["unit"]), row["additional_cost"])
    if not bill["is_within_budget"]:
        issues.append(f"Purchases are over the budget by PKR {bill['exceeded_by']:,.2f}.")
    if not resources["items"]:
        issues.append("The plan lists no required materials.")
    return resources, bill, issues


def run_checks(request, plan):
    converted = convert_teacher_request(request)
    exp = converted["experiment"]
    required = normalize_required_materials(plan.get("required_materials"))
    prices = None
    if request.get("purchase_prices") is not None:
        prices = {(line["name"], line["unit"]): line["price"] for line in request["purchase_prices"]}
    resources, budget, issues = check_supplies(exp, required["materials"], prices)
    if required["unparsed"]:
        issues.append("Unrecognized quantities: " + ", ".join(required["unparsed"]))
    return dict(experiment=exp, resources=resources, budget=budget,
                unparsed_required=required["unparsed"], unparsed_materials=converted["unparsed_materials"],
                is_ok=not issues, feedback_for_replan=" | ".join(issues))
