
from backend.pipeline import run_checks

def make_request(**overrides):
    data = {
        "grade_level": "Grade 7",
        "subject": "Science",
        "topic": "Chemical reactions",
        "available_materials": [
            {"name": "baking soda", "quantity": "10", "estimated_unit_cost_pkr": 5},
        ],
        "max_budget_pkr": 500,
        "num_students": 30,
        "duration_minutes": 40,
        "safety_restrictions": [],
        "preferred_language": "English",
    }
    data.update(overrides)
    return data


def make_plan(materials):
    return {"required_materials": materials}


def test_everything_ok():
    result = run_checks(make_request(), make_plan(["6 baking soda"]))
    assert result["is_ok"] is True
    assert result["resources"]["is_feasible"] is True
    assert result["budget"]["total_cost"] == 0.0
    assert result["feedback_for_replan"] == ""


def test_shortage_without_purchase_permission_blocks():
    result = run_checks(make_request(purchase_prices=[]), make_plan(["20 baking soda"]))
    assert result["is_ok"] is False
    assert result["resources"]["shortages"] == ["baking soda"]
    assert "baking soda" in result["feedback_for_replan"]


def test_missing_material_is_flagged_without_cost():
    result = run_checks(make_request(), make_plan(["6 baking soda", "2 balloons"]))
    assert result["is_ok"] is False
    assert "balloons" in result["resources"]["shortages"]
    assert "balloons" in result["budget"]["materials_without_cost"]


def test_over_budget():
    result = run_checks(make_request(max_budget_pkr=20), make_plan(["16 baking soda"]))
    assert result["is_ok"] is False
    assert result["budget"]["is_within_budget"] is False
    assert result["budget"]["exceeded_by"] == 10.0
    assert "over the budget" in result["feedback_for_replan"]


def test_stock_does_not_count_as_a_purchase():
    request = make_request(available_materials=[
        {"name": "baking soda", "quantity": "10", "estimated_unit_cost_pkr": 5},
        {"name": "microscope", "quantity": "1", "estimated_unit_cost_pkr": 1000},
    ])
    result = run_checks(request, make_plan(["6 baking soda"]))
    assert result["budget"]["total_cost"] == 0.0  # microscope shamil nahi
    assert result["is_ok"] is True


def test_unit_mismatch():
    request = make_request(available_materials=[
        {"name": "vinegar", "quantity": "2 cups", "estimated_unit_cost_pkr": 20},
    ])
    result = run_checks(request, make_plan(["500 ml vinegar"]))
    assert result["resources"]["unit_mismatches"] == ["vinegar"]
    assert result["is_ok"] is False


def test_unparsed_plan_material_blocks():
    result = run_checks(make_request(), make_plan(["6 baking soda", "a pinch of salt"]))
    assert result["unparsed_required"] == ["a pinch of salt"]
    assert result["is_ok"] is False
    assert "pinch of salt" in result["feedback_for_replan"]


def test_unparsed_teacher_material_is_reported_not_blocking():
    request = make_request(available_materials=[
        {"name": "baking soda", "quantity": "10", "estimated_unit_cost_pkr": 5},
        {"name": "salt", "quantity": "some"},
    ])
    result = run_checks(request, make_plan(["6 baking soda"]))
    assert result["unparsed_materials"] == ["salt"]
    assert result["is_ok"] is True


def test_dict_form_required_materials():
    plan = make_plan([{"name": "baking soda", "quantity": 6, "unit": "pieces"}])
    result = run_checks(make_request(), plan)
    assert result["is_ok"] is True


def test_plan_with_no_materials_is_not_ok():
    result = run_checks(make_request(), make_plan([]))
    assert result["is_ok"] is False
    assert "no required materials" in result["feedback_for_replan"]