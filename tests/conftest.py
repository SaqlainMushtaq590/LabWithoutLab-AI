# tests/conftest.py
# Repository tests ke liye temporary database. Asli labwithoutlab.db ko haath nahi lagta.
import pytest

from database import connection, db_setup


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    # get_connection() har baar DATABASE_PATH padhta hai, isliye yeh badlav kaam karta hai.
    # monkeypatch test ke baad khud purana path wapas laga deta hai.
    monkeypatch.setattr(connection, "DATABASE_PATH", tmp_path / "test.db")
    db_setup.create_tables()
    yield