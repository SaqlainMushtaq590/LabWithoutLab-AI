# backend/request_adapter.py
# Member 4 ke TeacherRequest (dict) ko hamare ExperimentRequest mein badalta hai.
# Caller passes request.model_dump(). Empty stock differs from unparseable quantities.

import re
from pydantic import ValidationError

from backend.material_adapter import KNOWN_UNITS
from backend.schemas import ExperimentRequest

# "Grade 7" ya "7th grade" -> pehla number
_FIRST_NUMBER = re.compile(r"\d+")

# "10" ya "2.5 cups" -> number, phir optional unit
_QUANTITY = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([A-Za-z]+)?\s*$")


def parse_grade(value):
    """'Grade 7' -> 7. Int ho to waisa hi. Number na mile to ValueError."""
    if isinstance(value, int):
        return value
    match = _FIRST_NUMBER.search(str(value))
    if not match:
        raise ValueError(f"grade_level se number nahi nikla: {value!r}")
    return int(match.group())


def parse_quantity(value):
    """
    '10' -> (10.0, 'pieces'); '2 cups' -> (2.0, 'cups').
    Parse na ho (ya <= 0) to None.
    """
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (float(value), "pieces") if value > 0 else None

    match = _QUANTITY.match(str(value))
    if not match:
        return None

    quantity = float(match.group(1))
    if quantity <= 0:
        return None

    word = match.group(2)
    if word is None:
        return quantity, "pieces"
    if word.lower() in KNOWN_UNITS:
        return quantity, word.lower()
    return None  # unknown word (jaise "10 bottles"): andaza nahi lagate


def convert_teacher_request(data):
    """
    data: TeacherRequest ka dict.
    Wapas: {"experiment": ExperimentRequest, "unparsed_materials": [names]}
    Galat values par ExperimentRequest ka ValidationError aayega (jaan boojh kar).
    """
    materials = []
    unparsed = []

    for item in data.get("available_materials") or []:
        parsed = parse_quantity(item.get("quantity"))
        if parsed is None:
            unparsed.append(str(item.get("name")))  # disclose karo, chhupao mat
            continue
        quantity, unit = parsed
        materials.append({
            "name": item.get("name"),
            "quantity": quantity,
            "unit": unit,
            "estimated_unit_cost_pkr": item.get("estimated_unit_cost_pkr") or 0.0,
        })

    if unparsed and not materials:
        raise ValidationError.from_exception_data("ExperimentRequest", [{
            "type": "value_error", "loc": ("available_materials",),
            "input": data.get("available_materials"),
            "ctx": {"error": ValueError("No provided quantity could be read.")},
        }])
    experiment = ExperimentRequest(
        grade=parse_grade(data.get("grade_level")),
        subject=data.get("subject"),
        topic=data.get("topic"),
        materials=materials,
        budget=data.get("max_budget_pkr"),
        students=data.get("num_students"),
        duration=data.get("duration_minutes"),
        safety_restrictions=data.get("safety_restrictions") or [],
        preferred_language=data.get("preferred_language") or "English",
    )

    return {"experiment": experiment, "unparsed_materials": unparsed}