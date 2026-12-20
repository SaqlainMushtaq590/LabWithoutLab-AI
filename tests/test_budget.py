from backend.schemas import ExperimentRequest
from backend.budget import calculate_budget


def make_request(materials, budget):
    """Test ke liye ek ExperimentRequest banata hai."""
    return ExperimentRequest(
        grade=8,
        subject="Physics",
        topic="Electric Circuits",
        materials=materials,
        budget=budget,
        students=30,
        duration=40,
    )


BATTERY_AND_WIRES = [
    {"name": "Battery", "quantity": 5, "estimated_unit_cost_pkr": 50},
    {"name": "Wires", "quantity": 10, "estimated_unit_cost_pkr": 20},
]


def test_within_budget():
    result = calculate_budget(make_request(BATTERY_AND_WIRES, 500))

    assert result["total_cost"] == 450
    assert result["remaining_budget"] == 50
    assert result["exceeded_by"] == 0
    assert result["is_within_budget"] is True


def test_over_budget():
    result = calculate_budget(make_request(BATTERY_AND_WIRES, 400))

    assert result["total_cost"] == 450
    assert result["remaining_budget"] == 0
    assert result["exceeded_by"] == 50
    assert result["is_within_budget"] is False


def test_exactly_equal_budget_is_within_budget():
    result = calculate_budget(make_request(BATTERY_AND_WIRES, 450))

    assert result["remaining_budget"] == 0
    assert result["exceeded_by"] == 0
    assert result["is_within_budget"] is True


def test_line_totals():
    result = calculate_budget(make_request(BATTERY_AND_WIRES, 500))

    assert result["items"][0]["name"] == "Battery"
    assert result["items"][0]["line_total"] == 250
    assert result["items"][1]["name"] == "Wires"
    assert result["items"][1]["line_total"] == 200


def test_material_without_cost_is_reported():
    materials = BATTERY_AND_WIRES + [{"name": "Water", "quantity": 2}]

    result = calculate_budget(make_request(materials, 500))

    assert result["materials_without_cost"] == ["Water"]
    assert result["total_cost"] == 450


def test_decimal_rounding():
    materials = [
        {"name": "Paper", "quantity": 3, "estimated_unit_cost_pkr": 0.1}
    ]

    result = calculate_budget(make_request(materials, 10))

    assert result["total_cost"] == 0.3
    