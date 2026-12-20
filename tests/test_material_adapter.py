# tests/test_material_adapter.py
from backend.material_adapter import normalize_required_materials
from backend.resources import calculate_resources
from backend.schemas import ExperimentRequest


def test_number_and_name_defaults_to_pieces():
    result = normalize_required_materials(["6 clear plastic bottles"])
    assert result["materials"] == [
        {"name": "clear plastic bottles", "quantity": 6.0, "unit": "pieces"}
    ]
    assert result["unparsed"] == []


def test_known_unit_is_detected():
    result = normalize_required_materials(["2 cups water"])
    assert result["materials"] == [{"name": "water", "quantity": 2.0, "unit": "cups"}]


def test_of_word_is_removed():
    result = normalize_required_materials(["3 tbsp of baking soda"])
    assert result["materials"] == [{"name": "baking soda", "quantity": 3.0, "unit": "tbsp"}]


def test_decimal_quantity():
    result = normalize_required_materials(["1.5 l vinegar"])
    assert result["materials"] == [{"name": "vinegar", "quantity": 1.5, "unit": "l"}]


def test_dict_is_used_as_is():
    result = normalize_required_materials(
        [{"name": "baking soda", "quantity": 6, "unit": "tbsp"}]
    )
    assert result["materials"] == [{"name": "baking soda", "quantity": 6, "unit": "tbsp"}]


def test_dict_without_unit_gets_pieces():
    result = normalize_required_materials([{"name": "balloons", "quantity": 4}])
    assert result["materials"][0]["unit"] == "pieces"


def test_unparseable_strings_go_to_unparsed():
    items = ["a pinch of salt", "2-3 balloons", "1/2 cup sugar", "0 spoons", "4"]
    result = normalize_required_materials(items)
    assert result["materials"] == []
    assert result["unparsed"] == items


def test_bad_dict_and_other_types_go_to_unparsed():
    result = normalize_required_materials([{"quantity": 3}, 42])
    assert result["materials"] == []
    assert len(result["unparsed"]) == 2


def test_none_and_empty_input():
    assert normalize_required_materials(None) == {"materials": [], "unparsed": []}
    assert normalize_required_materials([]) == {"materials": [], "unparsed": []}


def test_output_works_with_calculate_resources():
    # Adapter ka output seedha resources.py mein chalna chahiye
    experiment = ExperimentRequest(
        grade=7, subject="Science", topic="Reactions",
        materials=[{"name": "clear plastic bottles", "quantity": 8}],
        budget=100, students=30, duration=40,
    )
    result = normalize_required_materials(["6 clear plastic bottles"])
    report = calculate_resources(experiment, result["materials"])
    assert report["is_feasible"] is True