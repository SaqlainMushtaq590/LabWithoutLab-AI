"""Server copies are opt-in, session-scoped and capped at five per session."""
import json
from contextlib import closing
from database.connection import get_connection
from database.db_setup import create_tables


def save_plan(session_id, summary, result, item, *, reviewed=False):
    if not session_id or not reviewed or result["status"] != "READY_FOR_REVIEW" or not result["validation"]["feasible"]:
        raise ValueError("Review a valid plan before saving it.")
    if item["id"] != result["candidate"]:
        raise ValueError("Activity changed.")
    content = {**result, "teacher_self_review": True,
               "experiment": {k: v for k, v in item.items() if k != "questions"}}
    create_tables()
    with closing(get_connection()) as db, db:
        db.execute("INSERT INTO reviewed_plans(session_id,summary,payload) VALUES (?,?,?)",
                   (session_id, summary, json.dumps(content, ensure_ascii=False, indent=2)))
        db.execute("""DELETE FROM reviewed_plans WHERE session_id=? AND id NOT IN
                      (SELECT id FROM reviewed_plans WHERE session_id=? ORDER BY id DESC LIMIT 5)""",
                   (session_id, session_id))


def recent(session_id):
    if not session_id:
        return []
    create_tables()
    with closing(get_connection()) as db:
        return [dict(row) for row in db.execute(
            "SELECT id,summary,payload FROM reviewed_plans WHERE session_id=? ORDER BY id DESC LIMIT 5", (session_id,))]


def clear(session_id):
    if not session_id:
        return
    create_tables()
    with closing(get_connection()) as db, db:
        db.execute("DELETE FROM reviewed_plans WHERE session_id=?", (session_id,))
