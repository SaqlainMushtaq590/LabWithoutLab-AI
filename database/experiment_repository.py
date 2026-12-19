
from database.connection import get_connection


def save_experiment(experiment):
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
                preferred_language
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                experiment.grade,
                experiment.subject,
                experiment.topic,
                experiment.budget,
                experiment.students,
                experiment.duration,
                experiment.preferred_language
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
                    unit
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    experiment_id,
                    material.name,
                    material.quantity,
                    material.unit
                )
            )

        connection.commit()
        return experiment_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
