
from database.connection import get_connection


def create_tables():
    connection = get_connection()

    try:
        # Main experiments table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                grade INTEGER NOT NULL,
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                budget REAL NOT NULL,
                students INTEGER NOT NULL,
                duration INTEGER NOT NULL,
                preferred_language TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Materials linked with each experiment
        connection.execute("""
            CREATE TABLE IF NOT EXISTS experiment_materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit TEXT NOT NULL DEFAULT 'pieces',
                estimated_unit_cost_pkr REAL NOT NULL DEFAULT 0.0,

                FOREIGN KEY (experiment_id)
                REFERENCES experiments(id)
                ON DELETE CASCADE
            )
        """)

        # Safely add the cost column to an existing database
        columns = connection.execute(
            "PRAGMA table_info(experiment_materials)"
        ).fetchall()

        column_names = [column["name"] for column in columns]

        if "estimated_unit_cost_pkr" not in column_names:
            connection.execute("""
                ALTER TABLE experiment_materials
                ADD COLUMN estimated_unit_cost_pkr REAL NOT NULL DEFAULT 0.0
            """)

        connection.commit()
        print("Database tables created/updated successfully!")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    create_tables()
