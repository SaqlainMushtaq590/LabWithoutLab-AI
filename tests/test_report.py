# tests/test_report.py
# Koi database ya API key nahi chahiye. PDF memory (BytesIO) mein banta hai.
import io

import pytest
from pydantic import ValidationError

from backend.report import create_teacher_pdf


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


def make_plan(materials=None):
    return {
        "title": "Vinegar and Baking Soda",
        "required_materials": materials if materials is not None else ["6 baking soda"],
        "procedure_steps": ["Mix and observe."],
    }


def make_assessment():
    return {
        "worksheet_title": "Reaction Worksheet",
        "student_instructions": "Work in your group.",
        "observation_table_prompts": ["What did you see?"],
        "short_answer_questions": ["Why did bubbles form?"],
        "quiz": [{
            "question": "Which gas is produced?",
            "options": ["CO2", "O2"],
            "correct_answer": "CO2",
            "explanation": "Acid-base reaction.",
        }],
    }


def test_approved_plan_builds_valid_pdf():
    buffer = io.BytesIO()
    result = create_teacher_pdf(make_request(), make_plan(), buffer, "APPROVED_FOR_TEACHER")
    data = buffer.getvalue()
    assert data.startswith(b"%PDF")
    assert b"%%EOF" in data[-1024:]
    assert result["checks"]["is_ok"] is True


def test_returns_output_argument():
    buffer = io.BytesIO()
    result = create_teacher_pdf(make_request(), make_plan(), buffer, "APPROVED_FOR_TEACHER")
    assert result["output"] is buffer


def test_with_assessment_and_reviewed():
    buffer = io.BytesIO()
    create_teacher_pdf(
        make_request(), make_plan(), buffer, "APPROVED_FOR_TEACHER",
        assessment=make_assessment(), reviewed=True,
    )
    assert buffer.getvalue().startswith(b"%PDF")


def test_rejected_plan_raises_and_writes_nothing():
    buffer = io.BytesIO()
    with pytest.raises(ValueError):
        create_teacher_pdf(make_request(), make_plan(), buffer, "REJECTED")
    assert buffer.getvalue() == b""


def test_pending_plan_raises():
    with pytest.raises(ValueError):
        create_teacher_pdf(make_request(), make_plan(), io.BytesIO(), "PENDING")


def test_shortage_still_builds_pdf_but_reports_not_ok():
    buffer = io.BytesIO()
    result = create_teacher_pdf(
        make_request(), make_plan(["20 baking soda"]), buffer, "APPROVED_FOR_TEACHER"
    )
    assert buffer.getvalue().startswith(b"%PDF")
    assert result["checks"]["is_ok"] is False
    assert result["checks"]["resources"]["shortages"] == ["baking soda"]


def test_unparsed_required_is_available_to_caller():
    result = create_teacher_pdf(
        make_request(), make_plan(["6 baking soda", "a pinch of salt"]),
        io.BytesIO(), "APPROVED_FOR_TEACHER",
    )
    assert result["checks"]["unparsed_required"] == ["a pinch of salt"]


def test_invalid_request_raises_validation_error():
    with pytest.raises(ValidationError):
        create_teacher_pdf(
            make_request(grade_level="Grade 11"), make_plan(),
            io.BytesIO(), "APPROVED_FOR_TEACHER",
        )
        