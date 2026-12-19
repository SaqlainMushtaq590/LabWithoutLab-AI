import pytest

from backend.schemas import ExperimentRequest

from database.experiment_repository import (
    save_experiment,
    get_all_experiments,
    get_experiment_by_id
)

from database.connection import get_connection

# Is file ke har test ke liye temporary DB (conftest.py ka temp_db fixture)
pytestmark = pytest.mark.usefixtures("temp_db")


def create_test_experiment():
    return ExperimentRequest(
        grade=8,
        subject="Physics",
        topic="Electric Circuits",
        materials=[
            {"name": "Battery", "quantity": 5, "estimated_unit_cost_pkr": 50},
            {"name": "Wires", "quantity": 10, "estimated_unit_cost_pkr": 20}
        ],
        budget=500,
        students=30,
        duration=40,
        preferred_language="English"
    )


def test_save_experiment():
    experiment = create_test_experiment()

    experiment_id = save_experiment(experiment)

    assert experiment_id is not None
    assert experiment_id > 0

    connection = get_connection()

    try:
        saved_data = connection.execute(
            "SELECT * FROM experiments WHERE id = ?",
            (experiment_id,)
        ).fetchone()

        assert saved_data is not None
        assert saved_data["subject"] == "Physics"
        assert saved_data["topic"] == "Electric Circuits"

        saved_materials = connection.execute(
            """
            SELECT name, quantity, unit, estimated_unit_cost_pkr
            FROM experiment_materials
            WHERE experiment_id = ?
            """,
            (experiment_id,)
        ).fetchall()

        assert len(saved_materials) == 2
        assert saved_materials[0]["name"] == "Battery"
        assert saved_materials[0]["quantity"] == 5
        assert saved_materials[0]["estimated_unit_cost_pkr"] == 50
        assert saved_materials[1]["name"] == "Wires"
        assert saved_materials[1]["quantity"] == 10
        assert saved_materials[1]["estimated_unit_cost_pkr"] == 20

    finally:
        connection.close()


def test_get_all_experiments():
    experiment = create_test_experiment()
    experiment_id = save_experiment(experiment)

    experiments = get_all_experiments()

    assert len(experiments) > 0

    saved_experiment = next(
        item for item in experiments
        if item["id"] == experiment_id
    )

    assert saved_experiment["subject"] == "Physics"
    assert len(saved_experiment["materials"]) == 2
    assert saved_experiment["materials"][0]["name"] == "Battery"
    assert saved_experiment["materials"][0]["estimated_unit_cost_pkr"] == 50
    assert saved_experiment["materials"][1]["estimated_unit_cost_pkr"] == 20


def test_get_experiment_by_id():
    experiment = create_test_experiment()
    experiment_id = save_experiment(experiment)

    saved_experiment = get_experiment_by_id(experiment_id)

    assert saved_experiment is not None
    assert saved_experiment["id"] == experiment_id
    assert saved_experiment["subject"] == "Physics"
    assert saved_experiment["topic"] == "Electric Circuits"

    assert len(saved_experiment["materials"]) == 2
    assert saved_experiment["materials"][0]["name"] == "Battery"
    assert saved_experiment["materials"][0]["estimated_unit_cost_pkr"] == 50
    assert saved_experiment["materials"][1]["estimated_unit_cost_pkr"] == 20


def test_get_experiment_by_invalid_id():
    saved_experiment = get_experiment_by_id(-1)

    assert saved_experiment is None