"""Click the Streamlit app in memory. Network calls are replaced by local fixtures."""
import json
from pathlib import Path
from types import SimpleNamespace
from streamlit.testing.v1 import AppTest

from agents import vision_agent
from database import connection, history
from tests.test_workflow import fake_service


def page():
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_save_and_clear_from_form(tmp_path, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(connection, "DATABASE_PATH", tmp_path / "only-test.db")
    app = page()
    assert not app.exception
    app.checkbox(key="confirmed").check().run()
    click(app, "Generate experiment")
    app.checkbox(key="teacher_reviewed").check().run()
    next(box for box in app.checkbox if box.label.startswith("Save a copy")).check().run()
    click(app, "Save summary")
    sid = app.session_state["history_id"]
    assert len(history.recent(sid)) == 1
    click(app, "Clear history")
    assert not history.recent(sid)


def test_switch_live_and_remove_stale_export(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-placeholder")
    calls = fake_service(monkeypatch)
    app = page()
    app.toggle(key="live").set_value(True).run()
    app.checkbox(key="confirmed").check().run()
    click(app, "Generate experiment")
    assert calls == ["Choice", "SafetyValidationResult", "ScientificValidationResult", "Worksheet"]
    assert app.session_state["result"]["mode"] == "AI + catalog"
    assert len(app.get("download_button")) == 2
    app.multiselect[0].set_value(["latex"]).run()
    assert not app.get("download_button")


def test_vision_default_without_network(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY","unit-test-placeholder")
    monkeypatch.delenv("GROQ_VISION_MODEL", raising=False)
    def create(**params):
        assert params["model"] == "qwen/qwen3.8-27b"
        data = json.dumps({"materials":[{"name":"balloon","quantity":6}]})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=data))])
    def offline(**kwargs):
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(vision_agent, "Groq", offline)
    sample = Path(__file__).resolve().parents[1] / "sample_materials.jpg"
    result = vision_agent.detect_materials_from_image(str(sample))
    assert result.materials[0].quantity == "6"
