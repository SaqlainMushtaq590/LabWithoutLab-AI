from backend.schemas import ExperimentRequest
from database.experiment_repository import save_experiment
from database.connection import get_connection


def test_save_experiment():
    experiment = ExperimentRequest(
        grade=8,
        subject="Physics",
        topic="Electric Circuits",
        materials=[
            {"name": "Battery", "quantity": 5},
            {"name": "Wires", "quantity": 10}
        ],
        budget=200,
        students=30,
        duration=40,
        preferred_language="English"
    )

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
            SELECT name, quantity, unit
            FROM experiment_materials
            WHERE experiment_id = ?
            """,
            (experiment_id,)
        ).fetchall()

        assert len(saved_materials) == 2
        assert saved_materials[0]["name"] == "Battery"
        assert saved_materials[0]["quantity"] == 5
        assert saved_materials[1]["name"] == "Wires"
        assert saved_materials[1]["quantity"] == 10
    finally:
        connection.close()
               