from database.connection import get_connection


def create_tables():
    connection = get_connection()

    try:
        connection.execute("""
           CREATE TABLE IF NOT EXISTS experiment_materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit TEXT NOT NULL DEFAULT 'pieces',

                FOREIGN KEY (experiment_id)
                REFERENCES experiments(id)
                ON DELETE CASCADE
  )
        """)

        connection.commit()
        print("Database and experiments table created successfully!")

    finally:
        connection.close()


if __name__ == "__main__":
    create_tables()