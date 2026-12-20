"""Application integration tests. No network calls or real API key."""
import json
from types import SimpleNamespace

import pytest

from agents import llm, nodes
from agents.schemas import AgentState, BudgetAnalysis
from agents.vision_agent import DetectedMaterials
from backend.pipeline import run_checks
from core.bridge import agent_request, catalog_plan, check_activity
from core.catalog import CATALOG, load_catalog
from core.schemas import TeacherRequest
from core.workflow import run_workflow
from database import connection, history, experiment_repository
from ui.inventory import match_detections
from ui.planner import plan_class
from ui.printout import make_pdf


def form(**overrides):
    fields = dict(grade=7, topic="Air pressure", students=30, budget=200, duration=40,
                  materials=dict(plastic_bottles=6, balloons=6, cups=6, bowls=6,
                                 water_ml=3000, paper_towels=6))
    return TeacherRequest(**{**fields, **overrides})


def test_whole_demo_and_no_live_calls(monkeypatch):
    monkeypatch.setattr(llm, "_client", lambda: pytest.fail("No network in practice mode"))
    req = form()
    first = plan_class(req)
    assert first["candidate"] == "bottle_balloon"
    assert first["validation"]["groups"] == 6 and first["validation"]["cost"] == 0
    assert make_pdf(first).startswith(b"%PDF")
    req.materials["balloons"] = 0
    second = plan_class(req, first["candidate"])
    assert second["candidate"] == "trapped_air" and second["attempts"] == 2
    assert make_pdf(second, True).startswith(b"%PDF")
    req.materials["cups"] = 0
    third = plan_class(req, second["candidate"])
    assert not third["validation"]["feasible"] and not third["candidate"]
    with pytest.raises(ValueError):
        make_pdf(third)


@pytest.mark.parametrize("stock,budget,price,expected,cost", [
    (4, 20, 10, True, 20), (4, 19, 10, False, 20), (6, 0, 10, True, 0),
    (0, 0, 0, True, 0), (0, 100, None, False, 0),
])
def test_inventory_and_price_contract(stock, budget, price, expected, cost):
    req = form(materials={"balloons":stock, "plastic_bottles":6}, budget=budget,
               prices={} if price is None else {"balloons":price})
    template = CATALOG["bottle_balloon"]
    front = check_activity(req, template)
    back = run_checks(agent_request(req).model_dump(), catalog_plan(req, template).model_dump())
    assert front["feasible"] == back["is_ok"] == expected
    assert front["cost"] == back["budget"]["total_cost"] == cost


def test_offers_use_cheapest_when_available():
    req = form(prices={"balloons":10})
    req.materials["balloons"] = 0
    assert plan_class(req)["candidate"] == "trapped_air"


def test_sum_before_check_and_price():
    request = agent_request(form(prices={"balloons":10})).model_dump()
    check = run_checks(request, {"required_materials":["4 pcs balloons", "4 pieces Balloons"]})
    assert check["resources"]["items"][0]["shortage"] == 2
    assert check["budget"]["total_cost"] == 20


def test_cups_and_volume():
    req = agent_request(form()).model_dump()
    req["available_materials"] = [dict(name="cups", quantity="6 pieces"), dict(name="water", quantity="3 L")]
    assert run_checks(req, {"required_materials":["6 cups", "3000 ml water"]})["is_ok"]


def test_form_bridge():
    req = agent_request(form(restrictions=["latex"]))
    assert (req.grade_level, req.num_students, req.max_budget_pkr, req.duration_minutes) == ("Grade 7",30,200,40)
    assert req.safety_restrictions == ["latex"]
    assert req.subject == "General Science"
    assert run_workflow(form(restrictions=["latex"]))["candidate"] == "trapped_air"


def test_no_stock_or_no_time():
    for req in [form(materials={}), form(duration=24), form(restrictions=["water","latex"])]:
        result = run_workflow(req)
        assert result["status"] == "BLOCKED" and not result["candidate"]


def test_only_clear_counts_enter_table():
    items = DetectedMaterials.model_validate(dict(materials=[
        {"name":"pencils", "quantity":4}, {"name":"plastic bottle", "quantity":"2 bottles"},
        {"name":"small clear cups", "quantity":"3"}, {"name":"balloon", "quantity":"3-4"},
        {"name":"water", "quantity":"500 ml"}]))
    counts, other = match_detections(items.materials)
    assert counts == {"pencils":4, "cups":3, "plastic_bottles":2} and len(other)==2


def test_incomplete_review_cannot_approve():
    state = AgentState(request=agent_request(form()))
    assert nodes.master_router_node(state)["final_status"] != "APPROVED_FOR_TEACHER"


def fake_service(monkeypatch, *, safety="PASS", science=True, choose="bottle_balloon", fail=""):
    calls = []
    def respond(**kwargs):
        schema = kwargs["response_format"]["json_schema"]["name"]
        calls.append(schema)
        if schema == fail:
            raise TimeoutError("Do not show private response details")
        payload = dict(
            Choice=dict(candidate=choose),
            SafetyValidationResult=dict(status=safety, hazards_identified=[],
                                        rejection_or_revision_reason="", required_precautions=[]),
            ScientificValidationResult=dict(is_scientifically_valid=science, verified_concepts=["air"],
                                            issues_found=[], references_used=[]),
            Worksheet=dict(questions=CATALOG["bottle_balloon"]["questions"]),
        )[schema]
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])
    monkeypatch.setattr(llm, "_client", lambda: SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=respond))))
    return calls


def test_mocked_live_path(monkeypatch):
    events = fake_service(monkeypatch)
    result = plan_class(form(), live=True)
    assert result["validation"]["feasible"] and result["candidate"] == "bottle_balloon"
    assert events == ["Choice","SafetyValidationResult","ScientificValidationResult","Worksheet"]
    assert "AI-generated" in result["assessment_source"]


@pytest.mark.parametrize("case", [dict(safety="REJECT"), dict(science=False), dict(choose="unlisted"),
                                  dict(fail="SafetyValidationResult"), dict(fail="ScientificValidationResult")])
def test_failed_checks_stop_export(monkeypatch, case):
    events = fake_service(monkeypatch, **case)
    result = plan_class(form(), live=True)
    assert not result["validation"]["feasible"] and not result["questions"] and not result["candidate"]
    assert "Worksheet" not in events
    assert "private response" not in json.dumps(result)
    with pytest.raises(ValueError):
        make_pdf(result, True)


def test_agent_replan(monkeypatch):
    events = fake_service(monkeypatch, choose="trapped_air")
    result = plan_class(form(restrictions=["latex"]), previous="bottle_balloon", live=True)
    assert result["attempts"] == 2 and result["candidate"] == "trapped_air"
    assert events[0] == "Choice"


def test_valid_plan_survives_worksheet_failure(monkeypatch):
    fake_service(monkeypatch, fail="Worksheet")
    result = plan_class(form(), live=True)
    assert result["validation"]["feasible"] and result["warning"]
    assert result["questions"] == CATALOG["bottle_balloon"]["questions"]


def test_budget_router_does_not_trust_flag():
    from agents.schemas import SafetyValidationResult, ScientificValidationResult
    state = AgentState(request=agent_request(form()), experiment_plan=catalog_plan(form(), CATALOG["bottle_balloon"]),
                       constraints_passed=True, budget_analysis=BudgetAnalysis(estimated_total_pkr=500,within_budget=True,
                                                                               cost_breakdown=[],cheaper_alternatives=[]),
                       safety_validation=SafetyValidationResult(status="PASS",hazards_identified=[],
                                            rejection_or_revision_reason="",required_precautions=[]),
                       scientific_validation=ScientificValidationResult(is_scientifically_valid=True, verified_concepts=[],
                                                                         issues_found=[],references_used=[]))
    assert nodes.master_router_node(state)["final_status"] != "APPROVED_FOR_TEACHER"


def test_catalog_rejects_missing_latex_tag(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps([{**CATALOG["bottle_balloon"], "tags":[]}]))
    with pytest.raises(ValueError, match="latex"):
        load_catalog(path)


def test_session_isolation(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DATABASE_PATH", tmp_path/"new.db")
    result = plan_class(form(restrictions=["latex"]))
    item = CATALOG[result["candidate"]]
    with pytest.raises(ValueError):
        history.save_plan("one","test",result,item)
    history.save_plan("one","test",result,item,reviewed=True)
    assert not history.recent("two")
    saved = json.loads(history.recent("one")[0]["payload"])
    assert saved["request"]["restrictions"] == ["latex"] and saved["experiment"]["id"] == "trapped_air"
    history.clear("one")
    assert not history.recent("one")


def test_db_init_and_restrictions(tmp_path, monkeypatch):
    monkeypatch.setattr(connection,"DATABASE_PATH",tmp_path/"new.db")
    request = form(restrictions=["latex"])
    exp = run_checks(agent_request(request).model_dump(), catalog_plan(request,CATALOG["trapped_air"]).model_dump())["experiment"]
    saved = experiment_repository.save_experiment(exp)
    assert experiment_repository.get_experiment_by_id(saved)["safety_restrictions"] == ["latex"]
