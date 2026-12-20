import pytest
from pydantic import ValidationError

from backend.schemas import ExperimentRequest
from backend.resources import calculate_resources


def make_request(materials):
    """Test ke liye ek ExperimentRequest banata hai (database use nahi hota)."""
    return ExperimentRequest(
        grade=8,
        subject="Physics",
        topic="Electric Circuits",
        materials=materials,
        budget=500,
        students=30,
        duration=40,
    )


# Teacher ke paas ye materials hain.
TEACHER_MATERIALS = [
    {"name": "Battery", "quantity": 5},
    {"name": "Wire", "quantity": 10},
    {"name": "Water", "quantity": 1, "unit": "liters"},
]


def first_item(result):
    """Result ka pehla item (chhote tests ke liye)."""
    return result["items"][0]


def test_sufficient():
    required = [{"name": "Battery", "quantity": 3, "unit": "pieces"}]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    assert first_item(result)["status"] == "sufficient"
    assert first_item(result)["required"] == 3
    assert first_item(result)["available"] == 5
    assert first_item(result)["shortage"] == 0
    assert result["is_feasible"] is True
    assert result["shortages"] == []


def test_exactly_equal_quantity_is_sufficient():
    required = [{"name": "Battery", "quantity": 5, "unit": "pieces"}]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    assert first_item(result)["status"] == "sufficient"
    assert result["is_feasible"] is True


def test_shortage():
    required = [{"name": "Battery", "quantity": 8, "unit": "pieces"}]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    assert first_item(result)["status"] == "shortage"
    assert first_item(result)["available"] == 5
    assert first_item(result)["shortage"] == 3
    assert result["is_feasible"] is False
    assert result["shortages"] == ["Battery"]


def test_missing_material():
    required = [{"name": "Bulb", "quantity": 2, "unit": "pieces"}]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    assert first_item(result)["status"] == "missing"
    assert first_item(result)["available"] == 0
    assert first_item(result)["shortage"] == 2
    assert result["is_feasible"] is False
    assert result["shortages"] == ["Bulb"]


def test_incompatible_units_are_not_compared():
    # Teacher ke paas 1 liter hai, experiment ko 500 g chahiye.
    required = [{"name": "Water", "quantity": 500, "unit": "g"}]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    assert first_item(result)["status"] == "unit_mismatch"
    assert first_item(result)["available"] is None
    assert first_item(result)["shortage"] is None
    assert result["unit_mismatches"] == ["Water"]
    # Unit mismatch "shortage" nahi hai, alag list me aata hai.
    assert result["shortages"] == []
    # Lekin chupke se feasible bhi nahi maana jata.
    assert result["is_feasible"] is False


def test_name_matching_ignores_case_and_extra_spaces():
    materials = [{"name": "Clear Bottle", "quantity": 4}]
    required = [{"name": "  clear   BOTTLE ", "quantity": 4, "unit": "PIECES"}]

    result = calculate_resources(make_request(materials), required)

    assert first_item(result)["status"] == "sufficient"


def test_plural_names_are_not_matched_yet():
    # Jaan boojh kar limitation: plural handling abhi nahi hai.
    materials = [{"name": "Battery", "quantity": 5}]
    required = [{"name": "Batteries", "quantity": 2, "unit": "pieces"}]

    result = calculate_resources(make_request(materials), required)

    assert first_item(result)["status"] == "missing"


def test_duplicate_teacher_materials_are_added_together():
    materials = [
        {"name": "Battery", "quantity": 3},
        {"name": "battery", "quantity": 4},
    ]
    required = [{"name": "Battery", "quantity": 7, "unit": "pieces"}]

    result = calculate_resources(make_request(materials), required)

    assert first_item(result)["available"] == 7
    assert first_item(result)["status"] == "sufficient"


def test_compatible_units_are_added_in_milliliters():
    materials = [
        {"name": "Water", "quantity": 1, "unit": "liters"},
        {"name": "Water", "quantity": 300, "unit": "ml"},
    ]
    required = [{"name": "Water", "quantity": 200, "unit": "ml"}]

    result = calculate_resources(make_request(materials), required)

    assert first_item(result)["status"] == "sufficient"
    assert first_item(result)["available"] == 1300


def test_mixed_result_is_not_feasible():
    required = [
        {"name": "Battery", "quantity": 8, "unit": "pieces"},
        {"name": "Wire", "quantity": 10, "unit": "pieces"},
        {"name": "Bulb", "quantity": 2, "unit": "pieces"},
        {"name": "Water", "quantity": 500, "unit": "g"},
    ]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    statuses = [item["status"] for item in result["items"]]

    assert statuses == ["shortage", "sufficient", "missing", "unit_mismatch"]
    assert result["shortages"] == ["Battery", "Bulb"]
    assert result["unit_mismatches"] == ["Water"]
    assert result["is_feasible"] is False


def test_all_sufficient_is_feasible():
    required = [
        {"name": "Battery", "quantity": 5, "unit": "pieces"},
        {"name": "Wire", "quantity": 10, "unit": "pieces"},
    ]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    assert result["is_feasible"] is True
    assert result["shortages"] == []
    assert result["unit_mismatches"] == []


def test_no_required_materials_is_feasible():
    result = calculate_resources(make_request(TEACHER_MATERIALS), [])

    assert result["items"] == []
    assert result["is_feasible"] is True


def test_unit_defaults_to_pieces():
    required = [{"name": "Battery", "quantity": 2}]

    result = calculate_resources(make_request(TEACHER_MATERIALS), required)

    assert first_item(result)["unit"] == "pieces"
    assert first_item(result)["status"] == "sufficient"


def test_decimal_quantities_are_rounded_safely():
    # 0.1 + 0.2 floating point me 0.30000000000000004 ban jata hai.
    materials = [
        {"name": "Salt", "quantity": 0.1, "unit": "kg"},
        {"name": "Salt", "quantity": 0.2, "unit": "kg"},
    ]
    required = [{"name": "Salt", "quantity": 0.3, "unit": "kg"}]

    result = calculate_resources(make_request(materials), required)

    assert first_item(result)["status"] == "sufficient"


def test_invalid_required_quantity_raises_error():
    required = [{"name": "Battery", "quantity": 0, "unit": "pieces"}]

    with pytest.raises(ValidationError):
        calculate_resources(make_request(TEACHER_MATERIALS), required)


def test_extra_field_in_required_material_raises_error():
    required = [{"name": "Battery", "quantity": 2, "color": "red"}]

    with pytest.raises(ValidationError):
        calculate_resources(make_request(TEACHER_MATERIALS), required)