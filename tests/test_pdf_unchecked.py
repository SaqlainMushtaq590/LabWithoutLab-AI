# tests/test_pdf_unchecked.py
import io
import pytest

from backend.pdf_generator import generate_experiment_pdf
from backend.report import create_teacher_pdf


def build(**kwargs):
    buffer = io.BytesIO()
    generate_experiment_pdf({"title": "Test Plan"}, buffer, **kwargs)
    return buffer.getvalue()


def test_unchecked_materials_build_valid_pdf():
    data = build(unchecked_materials=["a pinch of salt"])
    assert data.startswith(b"%PDF")
    assert b"%%EOF" in data[-1024:]


def test_unchecked_section_adds_content():
    # PDF compressed hota hai, isliye text dhoondne ki jagah size compare karte hain
    assert len(build(unchecked_materials=["a pinch of salt", "2-3 balloons"])) > len(build())


def test_empty_unchecked_list_is_skipped():
    assert build(unchecked_materials=[]).startswith(b"%PDF")


def test_report_stops_before_writing_unparsed_materials():
    request = {
        "grade_level": "Grade 7", "subject": "Science", "topic": "Reactions",
        "available_materials": [{"name": "baking soda", "quantity": "10",
                                 "estimated_unit_cost_pkr": 5}],
        "max_budget_pkr": 500, "num_students": 30, "duration_minutes": 40,
    }
    base = {"title": "Plan", "required_materials": ["6 baking soda"]}
    flagged = {"title": "Plan", "required_materials": ["6 baking soda", "a pinch of salt"]}

    plain, with_flag = io.BytesIO(), io.BytesIO()
    create_teacher_pdf(request, base, plain, "APPROVED_FOR_TEACHER")
    assert plain.getvalue().startswith(b"%PDF")
    with pytest.raises(ValueError, match="a pinch of salt"):
        create_teacher_pdf(request, flagged, with_flag, "APPROVED_FOR_TEACHER")
    assert not with_flag.getvalue()
