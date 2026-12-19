
import io
from backend.pdf_generator import generate_experiment_pdf
def make_plan(**overrides):
    plan = {
        "title": "Vinegar and Baking Soda Reaction",
        "learning_objectives": ["Observe a chemical reaction"],
        "required_materials": ["6 clear plastic bottles", "1 packet baking soda"],
        "alternative_materials": ["Glass jars instead of bottles"],
        "classroom_grouping_and_timing": "Groups of 5, 40 minutes.",
        "procedure_steps": ["Add baking soda.", "Pour vinegar slowly."],
        "scientific_explanation": "Acid and base react to release CO2 gas.",
        "expected_observations": ["Fizzing", "Balloon inflates"],
        "safety_precautions": ["Wear eye protection."],
    }
    plan.update(overrides)  # jis key ko badalna ho, badal do
    return plan


def make_assessment():
    return {
        "worksheet_title": "Reaction Worksheet",
               "student_instructions": "Work in your group.",
        "observation_table_prompts": ["What did you see?"],
        "short_answer_questions": ["Why did bubbles form?"],
        "quiz": [
            {
                "question": "Which gas is produced?",
                "options": ["CO2", "O2", "N2"],
                "correct_answer": "CO2",
                "explanation": "Acid-base reactions release CO2.",
            }
        ],
    }


def make_budget():
    return {
        "items": [
            {"name": "baking soda", "quantity": 6, "unit": "tbsp",
             "unit_cost": 5.0, "line_total": 30.0}
        ],
        "total_cost": 30.0,
        "budget": 100.0,
        "remaining_budget": 70.0,
        "exceeded_by": 0.0,
        "is_within_budget": True,
        "materials_without_cost": [],
    }


def make_resources():
    return {
        "items": [
            {"name": "baking soda", "unit": "tbsp", "required": 6,
             "available": 10, "shortage": 0, "status": "sufficient"}
        ],
        "is_feasible": True,
        "shortages": [],
        "unit_mismatches": [],
    }


def build_bytes(plan, **kwargs):
    """PDF ko BytesIO mein banao aur raw bytes wapas do."""
    buffer = io.BytesIO()
    generate_experiment_pdf(plan, buffer, **kwargs)
    return buffer.getvalue()


def assert_valid_pdf(data):
    assert data.startswith(b"%PDF")      # sahi PDF header
    assert b"%%EOF" in data[-1024:]      # file aakhir tak likhi gayi
    assert len(data) > 1000              # khali / chhoti file nahi


# ---------- Tests ----------
def test_plan_only_builds_valid_pdf():
    assert_valid_pdf(build_bytes(make_plan()))


def test_writes_to_file_path(tmp_path):
    # tmp_path pytest ka temporary folder hai, test ke baad khud saaf ho jata hai
    out_file = tmp_path / "plan.pdf"
    generate_experiment_pdf(make_plan(), str(out_file))
    assert out_file.exists()
    assert_valid_pdf(out_file.read_bytes())


def test_returns_the_output_argument(tmp_path):
    buffer = io.BytesIO()
    assert generate_experiment_pdf(make_plan(), buffer) is buffer

    path = str(tmp_path / "plan.pdf")
    assert generate_experiment_pdf(make_plan(), path) == path


def test_all_optional_parts_together():
    data = build_bytes(
        make_plan(),
        assessment=make_assessment(),
        budget=make_budget(),
        resources=make_resources(),
        request={"grade": 7, "topic": "Chemical reactions"},
        reviewed=True,
    )
    assert_valid_pdf(data)


def test_special_characters_do_not_crash():
    # "&", "<", ">" aur adhoora tag ReportLab ke paragraph ko tor sakte hain.
    # Escape sahi ho to yeh crash nahi karna chahiye.
    plan = make_plan(
        title="Acid & Base <test> experiment",
        procedure_steps=["Mix A & B", "Check if x < 5 and y > 2", "<b>unclosed bold"],
        scientific_explanation="CO2 < air & water > oil",
    )
    assert_valid_pdf(build_bytes(plan, assessment=make_assessment()))


def test_draft_and_reviewed_both_build():
    for reviewed in (False, True):
        data = build_bytes(make_plan(), reviewed=reviewed)
        assert_valid_pdf(data)


def test_dict_form_required_materials():
    plan = make_plan(
        required_materials=[
            {"name": "baking soda", "quantity": 6, "unit": "tbsp"},
            "2 balloons",  # string aur dict dono mix
        ]
    )
    assert_valid_pdf(build_bytes(plan))


def test_empty_lists_are_skipped():
    plan = make_plan(
        learning_objectives=[],
        alternative_materials=[],
        expected_observations=[],
        safety_precautions=[],
    )
    assert_valid_pdf(build_bytes(plan))


def test_missing_title_uses_default():
    plan = make_plan()
    del plan["title"]  # title hata do
    assert_valid_pdf(build_bytes(plan))