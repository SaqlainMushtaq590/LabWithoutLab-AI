"""Translate the teacher form once. Never take inventory or prices from a model."""
from agents.schemas import TeacherRequest as AgentRequest, ExperimentPlan
from core.schemas import MATERIALS, TeacherRequest
from backend.pipeline import run_checks


def set_count(req):
    return 1 if getattr(req, "arrangement", "") == "demo" else (req.students + 4) // 5


def _unit(key):
    return "ml" if key == "water_ml" else "pieces"


def agent_request(req: TeacherRequest) -> AgentRequest:
    return AgentRequest(
        grade_level=f"Grade {req.grade}", subject="General Science", topic=req.topic,
        num_students=req.students, duration_minutes=req.duration, max_budget_pkr=req.budget,
        safety_restrictions=req.restrictions,
        available_materials=[
            {"name": MATERIALS[k], "quantity": f"{q} {_unit(k)}",
             "estimated_unit_cost_pkr": req.prices.get(k, 0)}
            for k, q in req.materials.items() if q
        ],
        purchase_prices=[dict(name=MATERIALS[k], unit=_unit(k), price=v) for k, v in req.prices.items()],
    )


def catalog_plan(req: TeacherRequest, item: dict) -> ExperimentPlan:
    groups = set_count(req)
    return ExperimentPlan(
        title=item["title"], learning_objectives=item["objectives"],
        required_materials=[f"{q * groups} {_unit(k)} {MATERIALS[k]}" for k, q in item["materials"].items()],
        procedure_steps=item["procedure"], scientific_explanation=item["science"],
        expected_observations=[item["observation"]], safety_precautions=item["precautions"],
        alternative_materials=[], classroom_grouping_and_timing=f"{groups} sets, {item['minutes']} minutes",
        teacher_approval_note="Teacher review and supervision required.",
    )


def check_activity(req: TeacherRequest, item: dict):
    issues = []
    if req.grade not in item["grades"] or req.topic != item["topic"]:
        issues.append("This activity does not match the grade or topic.")
    if req.duration < item["minutes"]:
        issues.append(f"Allow at least {item['minutes']} minutes.")
    for tag in sorted(set(item["tags"]).intersection(req.restrictions)):
        issues.append(f"This activity uses {tag}, which you chose to avoid.")
    checks = run_checks(agent_request(req).model_dump(), catalog_plan(req, item).model_dump())
    if not checks["is_ok"]:
        issues.append(checks["feedback_for_replan"])
    rows = [{"Material": x["name"], "Required": int(x["required"]), "Available": int(x["available"]) if x["available"] is not None else None,
             "To acquire": int(x["shortage"]) if x["shortage"] is not None else None, "Cost (PKR)": x["additional_cost"]}
            for x in checks["resources"]["items"]]
    return dict(feasible=not issues, issues=issues, groups=set_count(req), materials=rows,
                cost=checks["budget"]["total_cost"])
