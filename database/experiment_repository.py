import json
from database.db_setup import create_tables
from database.connection import get_connection


def save_experiment(experiment):
    create_tables()
    connection = get_connection()

    try:
        # Save experiment details
        cursor = connection.execute(
            """
            INSERT INTO experiments (
                grade,
                subject,
                topic,
                budget,
                students,
                duration,
                preferred_language, safety_restrictions
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                experiment.grade,
                experiment.subject,
                experiment.topic,
                experiment.budget,
                experiment.students,
                experiment.duration,
                experiment.preferred_language, json.dumps(experiment.safety_restrictions)
            )
        )

        experiment_id = cursor.lastrowid

        # Save all materials linked to this experiment
        for material in experiment.materials:
            connection.execute(
                """
                INSERT INTO experiment_materials (
                    experiment_id,
                    name,
                    quantity,
                    unit,
                    estimated_unit_cost_pkr
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    experiment_id,
                    material.name,
                    material.quantity,
                    material.unit,
                    material.estimated_unit_cost_pkr
                )
            )

        connection.commit()
        return experiment_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

def get_all_experiments():
    """Retrieve all saved experiments with their materials."""
    create_tables()
    connection = get_connection()

    try:
        experiments = connection.execute(
            """
            SELECT *
            FROM experiments
            ORDER BY created_at DESC
            """
        ).fetchall()

        result = []

        for experiment in experiments:
            experiment_data = dict(experiment)
            experiment_data["safety_restrictions"] = json.loads(experiment_data["safety_restrictions"])

            materials = connection.execute(
                """
                SELECT name, quantity, unit, estimated_unit_cost_pkr
                FROM experiment_materials
                WHERE experiment_id = ?
                """,
                (experiment["id"],)
            ).fetchall()

            experiment_data["materials"] = [
                dict(material) for material in materials
            ]

            result.append(experiment_data)

        return result

    finally:
        connection.close()


def get_experiment_by_id(experiment_id):
    """Retrieve one experiment by its ID, including its materials."""
    create_tables()
    connection = get_connection()

    try:
        experiment = connection.execute(
            """
            SELECT *
            FROM experiments
            WHERE id = ?
            """,
            (experiment_id,)
        ).fetchone()

        if experiment is None:
            return None

        experiment_data = dict(experiment)
        experiment_data["safety_restrictions"] = json.loads(experiment_data["safety_restrictions"])

        materials = connection.execute(
            """
            SELECT name, quantity, unit, estimated_unit_cost_pkr
            FROM experiment_materials
            WHERE experiment_id = ?
            """,
            (experiment_id,)
        ).fetchall()

        experiment_data["materials"] = [
            dict(material) for material in materials
        ]

        return experiment_data

    finally:
        connection.close()