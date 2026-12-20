"""Rate limits with simulated Groq responses. No credentials or network."""
from types import SimpleNamespace

import pytest

from agents import llm
from core import design
from tests.test_design import PHOTO_BYTES, install_service, request
from ui.printout import make_pdf


class Limited(Exception):
    status_code = 429

    def __init__(self, delay="12.1"):
        super().__init__("private response content")
        self.response = SimpleNamespace(headers={"retry-after": delay})


def throttled(monkeypatch, step, times=1, **options):
    install_service(monkeypatch, **options)
    now = [100.0]
    monkeypatch.setattr(design, "monotonic", lambda: now[0])
    history = []
    complete = llm._client().chat.completions

    original = complete.create

    def call(**kwargs):
        name = kwargs["response_format"].get("json_schema", {}).get("name", "Photo")
        history.append(name)
        if name == step and history.count(step) <= times:
            raise Limited()
        return original(**kwargs)

    monkeypatch.setattr(complete, "create", call)
    return history, now


@pytest.mark.parametrize("step", ["Investigation", "SafetyDecision", "ScienceDecision"])
def test_only_resume_failed_request(monkeypatch, step):
    history, now = throttled(monkeypatch, step)
    session = design.DesignSession()
    paused = session.run(request())
    assert paused["status"] == "BLOCKED" and not paused.get("experiment")
    assert not paused["questions"] and not paused["candidate"]
    assert "private response" not in str(paused)
    with pytest.raises(ValueError):
        make_pdf(paused, True)
    assert session.remaining() == 13
    now[0] += 12.9
    count = len(history)
    assert session.run(request())["status"] == "BLOCKED"
    assert len(history) == count and session.remaining() == 1
    now[0] += 0.1
    result = session.run(request())
    expected = ["Investigation", "SafetyDecision", "ScienceDecision"]
    expected.insert(expected.index(step), step)
    assert history == expected
    assert not session.matches(request())
    assert result["status"] == "READY_FOR_REVIEW" and result["attempts"] == 1


@pytest.mark.parametrize(("value", "seconds"), [("2.3", 3), (None, None), ("not numeric", None), ("inf", None)])
def test_parse_delay(value, seconds):
    exc = llm.ModelFailure(Limited(value))
    assert exc.retry_after == seconds and "private response" not in str(exc)


def test_rejection_after_resuming(monkeypatch):
    calls, now = throttled(monkeypatch, "SafetyDecision", safety=[dict(status="REJECT")])
    session = design.DesignSession()
    session.run(request())
    now[0] += 14
    assert session.run(request())["status"] == "BLOCKED"
    assert not session.matches(request()) and "ScienceDecision" not in calls


def test_changed_input_never_reuses_draft(monkeypatch):
    calls, now = throttled(monkeypatch, "ScienceDecision")
    session = design.DesignSession()
    session.run(request())
    now[0] += 15
    assert not session.matches(request(grade=6))
    result = session.run(request(grade=6))
    assert result["status"] == "READY_FOR_REVIEW"
    assert calls.count("Investigation") == 2 and calls.count("SafetyDecision") == 2


def test_repeated_limit_and_revision(monkeypatch):
    calls, now = throttled(monkeypatch, "ScienceDecision", times=2,
                           science=[dict(status="REVISE", correct_answers=False)])
    session = design.DesignSession()
    session.run(request())
    now[0] += 14
    assert session.run(request())["status"] == "BLOCKED"
    now[0] += 14
    result = session.run(request())
    assert result["attempts"] == 2 and result["status"] == "READY_FOR_REVIEW"
    assert calls.count("Investigation") == 2 and calls.count("SafetyDecision") == 2


def test_live_form_resume(monkeypatch):
    from tests.test_app_flow import page, click

    calls, now = throttled(monkeypatch, "ScienceDecision")
    app = page()
    app.toggle(key="live").set_value(True).run()
    app.file_uploader[0].set_value(("sample.jpg", PHOTO_BYTES.read_bytes(), "image/jpeg")).run()
    click(app, "Identify materials")
    app.checkbox(key="confirmed").check().run()
    click(app, "Generate experiment")
    assert not app.exception and not app.get("download_button")
    assert any("Groq reached" in w.value for w in app.warning)
    click(app, "Resume plan")
    assert calls == ["Photo", "Investigation", "SafetyDecision", "ScienceDecision"]
    now[0] += 14
    click(app, "Resume plan")
    assert calls == ["Photo", "Investigation", "SafetyDecision", "ScienceDecision", "ScienceDecision"]
    assert not app.get("download_button")
    app.checkbox(key="teacher_reviewed").check().run()
    assert len(app.get("download_button")) == 2
