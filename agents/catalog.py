"""Catalog-only selection and assessment. The model cannot write activity steps."""
import json
from pydantic import BaseModel, ConfigDict, Field

from agents import llm, nodes
from agents.schemas import AgentState, BudgetAnalysis
from core.bridge import agent_request, catalog_plan
from core.catalog import CATALOG
from core.schemas import Worksheet


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate: str = Field(min_length=1, max_length=80)


def select(req, choices, *, excluded):
    options = [{"id": k, "objectives": CATALOG[k]["objectives"],
                "minutes": CATALOG[k]["minutes"], "extra_pkr": cost} for k, cost in choices.items()]
    prompt = ("Choose one listed science lesson for this class. Return its exact id as candidate. "
              "Use only the supplied options. Prefer a strong match to the topic and grade. "
              "Never invent steps, equipment or an id.")
    if excluded:
        prompt += " Replan using a different listed activity. Do not select an excluded id."
    data = {"class": agent_request(req).model_dump(), "eligible": options, "excluded": excluded}
    choice = llm.call_structured_llm(prompt, json.dumps(data), Choice, temperature=0.1)
    if choice.candidate not in choices:
        raise ValueError("Selection outside eligible catalog.")
    return choice.candidate


def review(req, item, check):
    """Run the team's review agents only on the actual instructions being shown."""
    cost = check["cost"]
    state = AgentState(
        request=agent_request(req), experiment_plan=catalog_plan(req, item),
        knowledge_base_context=json.dumps({k: item[k] for k in ("science", "observation", "source_name", "source_url")}),
        constraints_passed=check["feasible"],
        budget_analysis=BudgetAnalysis(estimated_total_pkr=cost, within_budget=cost <= req.budget,
                                       cost_breakdown=[], cheaper_alternatives=[]),
    )
    state = state.model_copy(update=nodes.safety_agent_node(state))
    safety = state.safety_validation
    if safety.status == "REJECT":
        return "REJECTED", "Safety review rejected this activity."
    if safety.status != "PASS":
        return "PENDING", "Safety review requested a different activity."
    state = state.model_copy(update=nodes.scientific_validation_node(state))
    decision = nodes.master_router_node(state)
    return decision["final_status"], decision["feedback_for_replan"]


def worksheet(req, item):
    lesson = {"grade": req.grade, "topic": req.topic, "science": item["science"],
              "objectives": item["objectives"], "observation": item["observation"]}
    draft = llm.call_structured_llm(
        "Write three short English concept questions and concise answers for this grade. "
        "Use only the supplied lesson. Do not give procedures, links or practical instructions.",
        json.dumps(lesson), Worksheet, temperature=0.3)
    return draft.model_dump()["questions"]
