
from backend.budget import calculate_budget
from backend.material_adapter import normalize_required_materials
from backend.request_adapter import convert_teacher_request
from backend.resources import calculate_resources, normalize_text
from backend.schemas import MaterialInput


def _plan_scoped_experiment(experiment, required_materials):
    """
    Budget sirf plan ke required materials par nikalne ke liye ek copy banata hai.
    Quantity plan se aati hai, unit cost teacher ki list se (naam + unit match).
    Match na mile to cost 0 (budget.py ise materials_without_cost mein dalta hai).
    """
    cost_by_key = {}
    for material in experiment.materials:
        key = (normalize_text(material.name), normalize_text(material.unit))
        # Agar same material 2 baar ho aur pehle ka cost 0 ho, to nonzero cost le lo
        if cost_by_key.get(key, 0.0) == 0.0:
            cost_by_key[key] = material.estimated_unit_cost_pkr

    scoped = []
    for required in required_materials:
        key = (normalize_text(required["name"]), normalize_text(required["unit"]))
        scoped.append(MaterialInput(
            name=required["name"],
            quantity=required["quantity"],
            unit=required["unit"],
            estimated_unit_cost_pkr=cost_by_key.get(key, 0.0),
        ))

    # model_copy validate nahi karta, isliye khali list bhi chal jati hai
    return experiment.model_copy(update={"materials": scoped})


_FORMAT_HINT = 'Write each material as "<number> <unit> <name>", for example "6 pieces plastic bottles".'


def build_replan_feedback(resources, budget, unparsed_required, no_materials):
    """Replanning agent ke liye saaf text. Sab theek ho to khali string."""
    issues = []

    if no_materials:
        issues.append("The plan lists no required materials. " + _FORMAT_HINT)

    if resources["shortages"]:
        issues.append(
            "Not available in enough quantity in the classroom: "
            + ", ".join(resources["shortages"])
            + ". Use only the teacher's available materials."
        )

    if resources["unit_mismatches"]:
        issues.append(
            "Unit does not match the teacher's list for: "
            + ", ".join(resources["unit_mismatches"])
            + ". Use the same unit as the teacher's list."
        )

    if not budget["is_within_budget"]:
        issues.append(
            f"The plan costs PKR {budget['total_cost']:.2f}, which is over the budget "
            f"by PKR {budget['exceeded_by']:.2f}. Use cheaper or fewer materials."
        )

    if unparsed_required:
        issues.append(
            "These required materials could not be read: "
            + ", ".join(unparsed_required) + ". " + _FORMAT_HINT
        )

    return " | ".join(issues)


def run_checks(request, plan):
    """
    request: TeacherRequest ka dict (request.model_dump())
    plan   : ExperimentPlan ka dict (experiment_plan.model_dump())

    Wapas deta hai dict:
        experiment          : ExperimentRequest
        resources           : calculate_resources() ka result
        budget              : calculate_budget() ka result (sirf plan ke materials par)
        unparsed_materials  : teacher ke materials jinki quantity samajh nahi aayi
        unparsed_required   : plan ke materials jo parse nahi hue
        is_ok               : sab theek hai (resources, budget, aur sab materials parse hue)
        feedback_for_replan : masle ho to replanning text, warna ""

    Galat request par ValidationError aata hai (jaan boojh kar, adapter se).
    """
    converted = convert_teacher_request(request)
    experiment = converted["experiment"]

    normalized = normalize_required_materials(plan.get("required_materials"))
    required = normalized["materials"]
    unparsed_required = normalized["unparsed"]

    # Pehle resources: yeh required materials ki validation bhi karta hai
    resources = calculate_resources(experiment, required)
    budget = calculate_budget(_plan_scoped_experiment(experiment, required))

    no_materials = not required and not unparsed_required

    is_ok = (
        resources["is_feasible"]
        and budget["is_within_budget"]
        and not unparsed_required
        and not no_materials
    )

    return {
        "experiment": experiment,
        "resources": resources,
        "budget": budget,
        "unparsed_materials": converted["unparsed_materials"],
        "unparsed_required": unparsed_required,
        "is_ok": is_ok,
        "feedback_for_replan": build_replan_feedback(
            resources, budget, unparsed_required, no_materials
        ),
    }