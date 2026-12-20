# tests/test_request_adapter.py
import pytest
from pydantic import ValidationError

from backend.request_adapter import (
    convert_teacher_request,
    parse_grade,
    parse_quantity,
)


def make_teacher_request(**overrides):
    data = {
        "grade_level": "Grade 7",
        "subject": "Science",
        "topic": "Chemical reactions",
        "available_materials": [
            {"name": "baking soda", "quantity": "10", "estimated_unit_cost_pkr": 5},
            {"name": "vinegar", "quantity": "2 cups", "estimated_unit_cost_pkr": 20},
        ],
        "max_budget_pkr": 500,
        "num_students": 30,
        "duration_minutes": 40,
        "safety_restrictions": ["No open flame"],
        "preferred_language": "English",
    }
    data.update(overrides)
    return data


def test_parse_grade_variants():
    assert parse_grade("Grade 7") == 7
    assert parse_grade("7th grade") == 7
    assert parse_grade(9) == 9
    with pytest.raises(ValueError):
        parse_grade("Seventh")


def test_parse_quantity_variants():
    assert parse_quantity("10") == (10.0, "pieces")
    assert parse_quantity("2 cups") == (2.0, "cups")
    assert parse_quantity("1.5 l") == (1.5, "l")
    assert parse_quantity(4) == (4.0, "pieces")


def test_parse_quantity_unparseable():
    for bad in ["some", "10 bottles", "0", "-3", "", None, "2-3"]:
        assert parse_quantity(bad) is None


def test_full_conversion_field_mapping():
    result = convert_teacher_request(make_teacher_request())
    exp = result["experiment"]
    assert exp.grade == 7
    assert exp.subject == "Science"
    assert exp.topic == "Chemical reactions"
    assert exp.budget == 500
    assert exp.students == 30
    assert exp.duration == 40
    assert exp.safety_restrictions == ["No open flame"]
    assert exp.preferred_language == "English"
    assert result["unparsed_materials"] == []


def test_material_quantity_unit_and_cost():
    exp = convert_teacher_request(make_teacher_request())["experiment"]
    soda, vinegar = exp.materials
    assert (soda.name, soda.quantity, soda.unit) == ("baking soda", 10.0, "pieces")
    assert soda.estimated_unit_cost_pkr == 5
    assert (vinegar.quantity, vinegar.unit) == (2.0, "cups")


def test_missing_cost_becomes_zero():
    data = make_teacher_request(
        available_materials=[{"name": "baking soda", "quantity": "10"}]
    )
    soda = convert_teacher_request(data)["experiment"].materials[0]
    assert soda.estimated_unit_cost_pkr == 0.0


def test_unparseable_quantity_is_reported_not_hidden():
    data = make_teacher_request(
        available_materials=[
            {"name": "baking soda", "quantity": "10"},
            {"name": "salt", "quantity": "some"},
        ]
    )
    result = convert_teacher_request(data)
    assert [m.name for m in result["experiment"].materials] == ["baking soda"]
    assert result["unparsed_materials"] == ["salt"]


def test_all_materials_unparseable_raises():
    data = make_teacher_request(
        available_materials=[{"name": "salt", "quantity": "some"}]
    )
    with pytest.raises(ValidationError):
        convert_teacher_request(data)


def test_grade_out_of_range_raises():
    with pytest.raises(ValidationError):
        convert_teacher_request(make_teacher_request(grade_level="Grade 11"))


def test_negative_budget_raises():
    with pytest.raises(ValidationError):
        convert_teacher_request(make_teacher_request(max_budget_pkr=-1))