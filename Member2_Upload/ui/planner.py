"""Translate the shared classroom request into the repository's backend checks."""
import json
import os
from dataclasses import dataclass

from backend.budget import calculate_budget
from backend.resources import calculate_resources
from backend.schemas import MaterialInput
from core.catalog import CATALOG
from core.schemas import MATERIALS, TeacherRequest, Worksheet


@dataclass
class Supplies:
    """The two fields used by Member 3. An empty stock or purchase list is valid."""
    materials: list[MaterialInput]
    budget: int


def _material(key, quantity, price=0):
    return MaterialInput(name=MATERIALS[key], quantity=quantity,
                         unit="ml" if key == "water_ml" else "pieces",
                         estimated_unit_cost_pkr=price)


def check_activity(request: TeacherRequest, item: dict):
    groups = (request.students + 4) // 5
    issues = []
    if request.grade not in item["grades"] or request.topic != item["topic"]:
        issues.append("The grade or topic does not match.")
    if request.duration < item["minutes"]:
        issues.append(f"Allow at least {item['minutes']} minutes.")
    for tag in sorted(set(item["tags"]).intersection(request.restrictions)):
        issues.append(f"This activity uses {tag}, which you chose to avoid.")

    stock = [_material(key, n) for key, n in request.materials.items() if n]
    needed = [{"name": MATERIALS[key], "quantity": count * groups,
               "unit": "ml" if key == "water_ml" else "pieces"}
              for key, count in item["materials"].items()]
    check = calculate_resources(Supplies(stock, request.budget), needed)
    purchases, rows = [], []
    for key, row in zip(item["materials"], check["items"], strict=True):
        if row["status"] == "unit_mismatch":
            issues.append(f"Check the unit for {row['name']}.")
            continue
        missing = int(row["shortage"])
        price = request.prices.get(key)
        if missing and price is None:
            advice = ("Enter the actual water volume in mL." if key == "water_ml" else
                      "Check the count or enter a unit price if you can buy more.")
            issues.append(f"{row['name']} — short by {missing}. {advice}")
        elif missing:
            purchases.append(_material(key, missing, price))
        rows.append({"Material": row["name"], "Required": int(row["required"]),
                     "Available": int(row["available"]), "To acquire": missing})
    # Only price the missing units. A blank price means unavailable. Zero means free.
    bill = calculate_budget(Supplies(purchases, request.budget))
    costs = {line["name"]: line["line_total"] for line in bill["items"]}
    for row in rows:
        row["Cost (PKR)"] = costs.get(row["Material"], None if row["To acquire"] else 0.0)
    if not bill["is_within_budget"]:
        issues.append(f"Extra supplies exceed your budget by PKR {bill['exceeded_by']:,.2f}.")
    return {"feasible": not issues, "issues": issues, "groups": groups,
            "materials": rows, "cost": bill["total_cost"]}


def _worksheet(request, item):
    """Limit generated content to assessment. Procedures always come from the catalog."""
    from src.agents.llm import call_structured_llm
    prompt = ("Create three short English concept questions with concise answers for the given "
              "grade. Use only the supplied observations and explanation. Do not suggest "
              "procedures, new materials, experiments, links or practical instructions.")
    lesson = {"grade": request.grade, "topic": item["topic"], "science": item["science"],
              "objectives": item["objectives"], "observation": item["observation"]}
    model = os.getenv("GROQ_MODEL_PRIMARY") or os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
    response = call_structured_llm(prompt, json.dumps(lesson), Worksheet, model=model, max_retries=0)
    return response.model_dump()["questions"]


def plan_class(request: TeacherRequest, previous="", live=False):
    """Check the last choice first, then try alternatives for the same topic."""
    candidates = [key for key, item in CATALOG.items() if item["topic"] == request.topic]
    if previous in candidates:
        candidates.remove(previous)
        candidates.insert(0, previous)
    trace, failures = [], []
    result = {"request": request.model_dump(mode="json"), "candidate": "", "attempts": 0,
              "questions": [], "trace": trace, "mode": "Local catalog", "assessment_source": "",
              "validation": {"feasible": False, "issues": failures}}
    for key in candidates:
        item = CATALOG[key]
        result["attempts"] += 1
        valid = check_activity(request, item)
        if not valid["feasible"]:
            message = item["title"] + " — " + " ".join(valid["issues"])
            trace.append(message)
            failures.append(message)
            continue
        trace.append(f"{item['title']} fits the class time, restrictions and budget.")
        result.update(candidate=key, validation=valid, questions=item["questions"],
                      assessment_source="Questions from the local science catalog.")
        if live:
            try:
                questions = _worksheet(request, item)
            except Exception:
                # Do not leak client exceptions, credentials or response bodies to the page.
                result["warning"] = "Groq did not return a worksheet. The catalog questions are shown."
                trace.append(result["warning"])
            else:
                result.update(questions=questions, mode="Catalog + AI worksheet",
                              assessment_source="AI-generated questions. Check each answer before class.")
        trace.append(result["assessment_source"])
        return result
    if not failures:
        failures.append("No activity is available for this topic in the local catalog.")
    return result
