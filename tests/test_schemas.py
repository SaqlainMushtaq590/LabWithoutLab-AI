import pytest
from pydantic import ValidationError

from backend.schemas import ExperimentRequest


def valid_teacher_data():
    return {
        "grade": 8,
        "subject": "Physics",
        "topic": "Electric Circuits",
        "materials": [
            {
                "name": "Battery",
                "quantity": 5,
                "unit": "pieces"
            },
            {
                "name": "Wires",
                "quantity": 10,
                "unit": "pieces"
            },
            {
                "name": "Small Bulb",
                "quantity": 3,
                "unit": "pieces"
            }
        ],
        "budget": 200,
        "students": 30,
        "duration": 40,
        "safety_restrictions": [],
        "preferred_language": "English"
    }


def test_valid_teacher_input():
    data = ExperimentRequest(**valid_teacher_data())

    assert data.grade == 8
    assert data.budget == 200
    assert data.students == 30


def test_invalid_grade():
    data = valid_teacher_data()
    data["grade"] = 15

    with pytest.raises(ValidationError):
        ExperimentRequest(**data)


def test_negative_budget():
    data = valid_teacher_data()
    data["budget"] = -200

    with pytest.raises(ValidationError):
        ExperimentRequest(**data)


def test_zero_students():
    data = valid_teacher_data()
    data["students"] = 0

    with pytest.raises(ValidationError):
        ExperimentRequest(**data)


def test_empty_topic():
    data = valid_teacher_data()
    data["topic"] = ""

    with pytest.raises(ValidationError):
        ExperimentRequest(**data)


def test_negative_material_cost():
    data = valid_teacher_data()
    data["materials"][0]["estimated_unit_cost_pkr"] = -50

    with pytest.raises(ValidationError):
        ExperimentRequest(**data)


def test_material_cost_defaults_to_zero():
    data = ExperimentRequest(**valid_teacher_data())

    # valid_teacher_data() me kisi material ki cost nahi di gayi
    assert data.materials[0].estimated_unit_cost_pkr == 0.0


def test_material_cost_is_stored():
    data = valid_teacher_data()
    data["materials"][0]["estimated_unit_cost_pkr"] = 50

    request = ExperimentRequest(**data)

    assert request.materials[0].estimated_unit_cost_pkr == 50