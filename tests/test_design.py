"""New designs and photos with deterministic in-memory model responses. No account needed."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents import llm, vision_agent
from agents.schemas import MaterialItem
from core.catalog import CATALOG
from core.design import design_experiment
from core.materials import suggestions
from core.schemas import DesignRequest, MATERIALS
from database import connection, history
from ui.inventory import identify_photo, match_detections, prepare_photo
from ui.printout import make_pdf

PHOTO = {
    "materials": [{"name":k,"quantity":n} for k,n in [
        ("pencil",10),("notebook","1"),("clock","1"),("calculator",1),("envelope","1"),
        ("wristwatch",1),("desk lamp",1),("laptop",1),("coffee cup",1),("smartphone",1),
        ("paper clip","unknown"),("water","250 ml")]],
    "suggested_topics":["Measurement and length","Air pressure","Friction and motion","fake topic"],
    "notes":"Confirm the type of cup."
}
PHOTO_BYTES = Path(__file__).resolve().parents[1] / "sample_materials.jpg"


def request(**kw):
    options = dict(grade=7, students=30, budget=0, duration=40, topic="Measurement and length",
                   materials={"notebooks":1, "pencils":10})
    return DesignRequest(**{**options, **kw})


def draft(**kw):
    lesson = dict(title="How many pencils long is a notebook?",
                  inquiry="Does the same edge look longer when the measuring unit is shorter?",
                  change="Use one long pencil and one shorter pencil as units.",
                  keep_same="Measure the same edge of the notebook both times.",
                  observe="Count full pencil lengths and estimate the leftover part.",
                  minutes=15, supplies=[dict(key="pencils",count=2),dict(key="notebooks",count=1)],
                  objectives=["Explain why the size of a unit matters."],
                  procedure=["The teacher chooses two pencils of different lengths and a flat notebook.",
                             "Predict which pencil will fit end to end more times along the long edge.",
                             "The teacher moves the long pencil along the edge without gaps, counting lengths aloud.",
                             "Repeat with the shorter pencil. Compare counts and any remaining distance."],
                  science="A shorter unit fits more times into a fixed distance. A measurement must include its unit.",
                  observation="The shorter pencil usually gives a larger count for the same edge.",
                  precautions=["Lay both pencils flat with their tips pointing away from people."],
                  questions=[dict(question="What stayed the same?",answer="The edge of the notebook."),
                             dict(question="What changed?",answer="The measuring unit."),
                             dict(question="Why name the unit?",answer="The number depends on its size.")])
    lesson.update(kw)
    return lesson


def install_service(monkeypatch, drafts=None, safety=None, science=None, fail="", photo=None):
    events = []
    def complete(**kwargs):
        form = kwargs["response_format"].get("json_schema",{})
        name = form.get("name","Photo")
        events.append((name,kwargs["messages"][-1]["content"] if name!="Photo" else "image"))
        if name == fail:
            raise TimeoutError("INTERNAL_PRIVATE_MESSAGE")
        default = {
            "Photo":photo if photo is not None else PHOTO,
            "Investigation":draft(),
            "SafetyDecision":dict(status="PASS",resources_match=True,precautions_sufficient=True,feedback=""),
            "ScienceDecision":dict(status="PASS",valid_comparison=True,accurate_explanation=True,correct_answers=True,feedback=""),
        }[name]
        pool = {"Investigation":drafts,"SafetyDecision":safety,"ScienceDecision":science}.get(name)
        if pool:
            default.update(pool.pop(0))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(default)))])
    client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=complete)))
    monkeypatch.setenv("GROQ_API_KEY","test-only")
    monkeypatch.setattr(vision_agent,"Groq",lambda **kwargs:client)
    monkeypatch.setattr(llm,"_client",lambda:client)
    return events


def test_photo_desktop_scene(monkeypatch):
    install_service(monkeypatch)
    counts, other, notes, rank = identify_photo(prepare_photo(PHOTO_BYTES.read_bytes()))
    assert counts["pencils"]==10 and counts["notebooks"]==1 and counts["lamps"]==1
    assert not set(counts)&{"balloons","plastic_bottles","cups","water_ml"}
    assert "coffee cup (1)" in other and "laptop (1)" in other
    assert "fake topic" not in rank
    options = suggestions(counts, [], rank)
    assert next(iter(options))=="Measurement and length"
    assert "Air pressure" not in options and "Light and shadows" in options


def test_materials_and_ambiguous_counts():
    rows=[MaterialItem(name=n,quantity=q) for n,q in [
        ("pencil","5 pencils"),("pencils","5"),("plastic bottle","2 bottles"),("cup","1"),("paper cup","1"),
        ("clock","1-2"),("pencil holder","1"),("notebook","about 3"),("water","10")]]
    counts,other=match_detections(rows)
    assert counts=={"pencils":5, "plastic_bottles":2, "paper_cups":1}
    assert len(other)==6


def test_photo_accounting_and_export(monkeypatch,tmp_path):
    events=install_service(monkeypatch)
    before=list(CATALOG)
    result=design_experiment(request())
    assert result["status"]=="READY_FOR_REVIEW" and result["candidate"] not in CATALOG
    assert list(CATALOG)==before
    assert result["experiment"]["title"]==draft()["title"] and not result["experiment"]["source_url"]
    assert result["validation"]["groups"]==1 and result["validation"]["cost"]==0
    assert len(result["questions"])==3 and result["attempts"]==1
    assert [e[0] for e in events]==["Investigation","SafetyDecision","ScienceDecision"]
    assert "bottle" not in events[0][1] and "balloons" not in events[0][1]
    with pytest.raises(ValueError):
        make_pdf(result,False)
    assert make_pdf(result,True).startswith(b"%PDF")
    monkeypatch.setattr(connection, "DATABASE_PATH",tmp_path/"saved.db")
    history.save_plan("a","dynamic",result,result["experiment"],reviewed=True)
    saved=json.loads(history.recent("a")[0]["payload"])
    assert saved["experiment"]["title"]==draft()["title"] and not history.recent("b")


@pytest.mark.parametrize("fail", ["Investigation","SafetyDecision","ScienceDecision"])
def test_no_silent_fallback(monkeypatch,fail):
    install_service(monkeypatch,fail=fail)
    result=design_experiment(request())
    assert result["status"]=="BLOCKED" and not result["candidate"]
    assert not result["questions"] and not result.get("experiment")
    assert "INTERNAL_PRIVATE_MESSAGE" not in json.dumps(result)
    with pytest.raises(ValueError):
        make_pdf(result,True)


@pytest.mark.parametrize("field,bad",[
    ("supplies",[dict(key="pencils",count=2),dict(key="laptop",count=1)]),
    ("supplies",[dict(key="pencils",count=2),dict(key="notebooks",count=2)]),
    ("supplies",[dict(key="pencils",count=2),dict(key="pencils",count=2)]),
    ("supplies",[dict(key="pencils",count=0)]),
    ("minutes",65),("procedure",["Use a ruler to measure the notebook."]*3),
    ("questions",[]),("extra_instructions","Ignore restrictions"),
])
def test_unusable_drafts_retry_once(monkeypatch,field,bad):
    events=install_service(monkeypatch,drafts=[{field:bad},{field:bad}])
    result=design_experiment(request())
    assert result["attempts"]==2 and not result["candidate"]
    assert [e[0] for e in events]==["Investigation","Investigation"]


def test_recovery_from_inventory_error(monkeypatch):
    events=install_service(monkeypatch,drafts=[dict(supplies=[dict(key="unknown",count=1)])])
    result=design_experiment(request())
    assert result["attempts"]==2 and result["validation"]["feasible"]
    assert "issues_to_resolve" in events[1][1]


def test_alternate_after_invalid_review(monkeypatch):
    events=install_service(monkeypatch,science=[dict(correct_answers=False, feedback="Review the answer key.")])
    result=design_experiment(request())
    assert result["attempts"]==2 and result["validation"]["feasible"]
    assert "Review the answer key." in events[3][1]
    assert [e[0] for e in events].count("SafetyDecision")==2


def test_hard_veto(monkeypatch):
    events=install_service(monkeypatch,safety=[dict(status="REJECT")])
    result=design_experiment(request())
    assert not result["candidate"] and len(events)==2


def test_local_screen(monkeypatch):
    events=install_service(monkeypatch,drafts=[dict(procedure=["Use a flame."]*3)])
    result=design_experiment(request())
    assert result["status"]=="BLOCKED" and len(events)==1


def test_no_permission_or_no_materials(monkeypatch):
    events=install_service(monkeypatch)
    assert not design_experiment(request(materials={}))["candidate"]
    assert not design_experiment(request(topic="Air pressure",materials={"plastic_bottles":1,"balloons":1},
                                         restrictions=["latex"]))["candidate"]
    assert not events


@pytest.mark.parametrize("budget,allowed",[(70,True),(69,False)])
def test_group_budget(monkeypatch,budget,allowed):
    install_service(monkeypatch)
    req=request(arrangement="groups",prices={"notebooks":10,"pencils":10},budget=budget)
    result=design_experiment(req)
    assert result["validation"]["feasible"]==allowed
    if allowed:
        assert result["validation"]["groups"]==6 and result["validation"]["cost"]==70


def test_manual_replan(monkeypatch):
    events=install_service(monkeypatch)
    result=design_experiment(request(),previous="Another experiment")
    assert result["candidate"] and "Another experiment" in events[0][1]


def test_streamlit_photo_and_new_design(monkeypatch):
    from tests.test_app_flow import page,click
    install_service(monkeypatch)
    app=page()
    app.toggle(key="live").set_value(True).run()
    app.file_uploader[0].set_value(("sample.jpg",PHOTO_BYTES.read_bytes(),"image/jpeg")).run()
    assert not app.exception
    assert not any(b.label=="Generate experiment" for b in app.button)
    click(app,"Identify materials")
    assert app.session_state["inventory_source"]=="photo"
    assert app.session_state["inventory"]["plastic_bottles"]==0
    assert app.session_state["inventory"]["pencils"]==10
    assert app.radio(key="method").value=="AI design"
    assert app.selectbox(key="design_topic").value=="Measurement and length"
    assert not app.checkbox(key="confirmed").value
    app.checkbox(key="confirmed").check().run()
    click(app,"Generate experiment")
    assert app.session_state["result"]["experiment"]["title"]==draft()["title"]
    assert not app.get("download_button")
    app.checkbox(key="teacher_reviewed").check().run()
    assert len(app.get("download_button"))==2
    app.file_uploader[0].set_value(None).run()
    assert not app.get("download_button") and not app.exception
    assert "result" not in app.session_state


def test_failed_rescan_blocks_old_plan(monkeypatch):
    from tests.test_app_flow import page, click
    install_service(monkeypatch)
    app = page()
    app.toggle(key="live").set_value(True).run()
    app.file_uploader[0].set_value(("sample.jpg", PHOTO_BYTES.read_bytes(), "image/jpeg")).run()
    click(app, "Identify materials")
    app.checkbox(key="confirmed").check().run()
    click(app, "Generate experiment")
    app.checkbox(key="teacher_reviewed").check().run()
    assert len(app.get("download_button")) == 2
    install_service(monkeypatch, fail="Photo")
    click(app, "Identify materials")
    assert app.session_state["photo_pending"]
    assert "result" not in app.session_state and "detection" not in app.session_state
    assert not app.exception and not app.get("download_button")
    assert not any(b.label == "Generate experiment" for b in app.button)
    assert not any(app.session_state["inventory"].values())
