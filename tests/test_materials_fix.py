"""Match the Grade 7 photo case and test explicit local examples. No network calls."""
import json

import pytest

from core import friction_example
from core.design import design_experiment
from core.schemas import MATERIALS
from core.supply_check import material_issue, _ITEMS
from tests.test_design import install_service, request, PHOTO_BYTES
from ui.printout import make_pdf


def classroom(**changes):
    options = dict(topic="Friction and motion", budget=200,
                   materials=dict(pencils=8, envelopes=2, notebooks=1, lamps=1, clocks=1, watches=1, calculators=1))
    return request(**{**options, **changes})


def new_draft():
    return friction_example.activity().model_dump()


def bad_draft():
    draft = new_draft()
    draft["procedure"][1] = "Use a ruler on the envelope."
    draft["questions"][0]["answer"] = "Write an answer in the notebook."
    return draft


def test_field_location_and_scoped_retry(monkeypatch):
    calls = install_service(monkeypatch, drafts=[bad_draft(), new_draft()])
    plan = design_experiment(classroom())
    assert plan["status"] == "READY_FOR_REVIEW" and plan["mode"] == "AI design"
    assert plan["attempts"] == 2 and plan["validation"]["cost"] == 0
    assert [x for x, _ in calls] == ["Investigation", "Investigation", "SafetyDecision", "ScienceDecision"]
    for _, raw in calls[:2]:
        assert set(json.loads(raw)["stock_for_entire_class"]) == {"pencils", "envelopes"}
    feedback = json.loads(calls[1][1])["issues_to_resolve"]
    assert 'Step 2 mentions "ruler"' in feedback and "outside the confirmed supplies" in feedback
    assert 'Worksheet answer 1 mentions "notebook"' in feedback and "in the inventory" in feedback
    assert "Use direct observations" in feedback
    assert "Write an answer in" not in feedback
    assert set(plan["experiment"]["materials"]) == {"pencils", "envelopes"}


def test_repeat_failure_shows_reason_without_exporting(monkeypatch):
    calls = install_service(monkeypatch, drafts=[bad_draft(), bad_draft()])
    result = design_experiment(classroom())
    assert result["status"] == "BLOCKED" and not result.get("experiment")
    assert "ruler" in result["validation"]["issues"][0]
    assert len(calls) == 2
    with pytest.raises(ValueError):
        make_pdf(result, True)


@pytest.mark.parametrize(("phrase", "term"), [
    ("Use a camera to track movement.", "camera"),
    ("Measure using a stopwatch.", "stopwatch"),
    ("Add a paper clip.", "paper clip"),
    ("Move a foam ball.", "ball"),
    ("Write on a sheet of paper.", "sheet of paper"),
    ("Compare with a wristwatch.", "wristwatch"),
    ("Try a clear plastic cup.", "plastic cup"),
])
def test_extra_terms(phrase, term):
    draft = friction_example.activity()
    draft.questions[0].question = phrase
    issue = material_issue(draft, {"pencils", "envelopes"}, {"pencils", "envelopes"})
    assert 'Worksheet question 1 mentions "' + term + '"' in issue


def test_compounds_and_verbs():
    assert _ITEMS.keys() == MATERIALS.keys()
    draft = friction_example.activity()
    draft.procedure.append("Watch the pencil as it moves on the paper envelope.")
    draft.procedure.append("Check the paper towel and paper cups.")
    draft.procedure.append("Compare the paper clip and paper straw.")
    keys = {"pencils", "envelopes", "paper_towels", "paper_cups", "paper_clips", "straws"}
    assert not material_issue(draft, keys, keys)


def test_optional_local_activity_and_export(monkeypatch):
    events = install_service(monkeypatch)
    local = friction_example.build(classroom())
    assert not events
    assert local["mode"] == "Local example" and local["validation"]["groups"] == 1
    assert local["validation"]["cost"] == 0 and local["experiment"]["minutes"] == 12
    assert local["experiment"]["materials"] == {"pencils":1, "envelopes":1}
    with pytest.raises(ValueError):
        make_pdf(local, False)
    assert make_pdf(local, True).startswith(b"%PDF")


@pytest.mark.parametrize("kw", [dict(duration=10), dict(materials={"pencils":1}),
                                dict(topic="Measuring time"), dict(arrangement="groups")])
def test_unavailable_local(kw):
    with pytest.raises(ValueError):
        friction_example.build(classroom(**kw))


def test_local_example_is_explicit_and_independent(monkeypatch):
    from tests.test_app_flow import page, click
    data = dict(materials=[dict(name="envelope",quantity="2"),dict(name="pencil",quantity="8"),
                           dict(name="notebook",quantity="1")],
                suggested_topics=["Friction and motion"])
    calls = install_service(monkeypatch, drafts=[bad_draft(),bad_draft()], photo=data)
    app = page()
    app.toggle(key="live").set_value(True).run()
    app.file_uploader[0].set_value(("materials.jpg",PHOTO_BYTES.read_bytes(),"image/jpeg")).run()
    click(app, "Identify materials")
    assert app.selectbox(key="design_topic").value == "Friction and motion"
    app.checkbox(key="confirmed").check().run()
    click(app, "Generate experiment")
    assert app.session_state["result"]["status"] == "BLOCKED"
    assert not app.get("download_button")
    assert any("ruler" in t.value for t in app.text)
    before = list(calls)
    click(app, "Open local example")
    assert not app.exception and calls == before
    assert app.session_state["result"]["mode"] == "Local example"
    assert not app.get("download_button")
    app.checkbox(key="teacher_reviewed").check().run()
    assert len(app.get("download_button")) == 2
    app.file_uploader[0].set_value(None).run()
    assert not app.exception and not app.get("download_button")


@pytest.mark.parametrize("description", [
    "The class watches the pencil.",
    "The pencil touches the paper surface of the envelope.",
    "The envelope is made of paper.",
    "Use the envelope as a marker for the start.",
    "Use the pencil as a starting marker.",
])
def test_existing_object_is_not_an_extra_item(description):
    draft = friction_example.activity()
    draft.observe = description
    keys = {"envelopes", "pencils"}
    assert not material_issue(draft, keys, keys)
    draft.observe = description + " Now use a marker and a watch."
    error = material_issue(draft, keys, keys)
    assert '"marker"' in error and '"watch"' in error
