"""One bounded LangGraph workflow for the app, command-line demo and tests."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agents import catalog
from core.bridge import check_activity
from core.catalog import CATALOG
from core.schemas import TeacherRequest


class State(TypedDict, total=False):
    request: dict
    live: bool
    mode: str
    previous: str
    excluded: list[str]
    candidate: str
    attempts: int
    offers: dict[str, float]
    validation: dict
    trace: list[str]
    questions: list[dict]
    assessment_source: str
    warning: str
    status: str


def _blocked(state, issues):
    return {"candidate": "", "status": "BLOCKED", "validation": {"feasible": False, "issues": issues},
            "trace": state["trace"] + issues, "questions": []}


def _resources(state):
    req = TeacherRequest.model_validate(state["request"])
    options, problems = {}, []
    for key, item in CATALOG.items():
        if item["topic"] != req.topic or key in state["excluded"]:
            continue
        check = check_activity(req, item)
        if check["feasible"]:
            options[key] = check["cost"]
        else:
            problems.append(item["title"] + " — " + " ".join(check["issues"]))
    previous = state["previous"]
    if not options and not previous:
        return _blocked(state, state["validation"].get("issues", []) + problems or ["No further suitable activity is available."])
    trace = list(state["trace"])
    trace.append(f"Python checked inventory, prices, grade, restrictions and time. Eligible activities: {len(options)}.")
    if options:
        minimum = min(options.values())
        options = {k: v for k, v in options.items() if v == minimum}
        trace.append(f"Lowest additional cost: PKR {minimum:,.2f}.")
    return {"offers": options, "trace": trace, "status": "READY"}


def _choose(state):
    req = TeacherRequest.model_validate(state["request"])
    choices = state["offers"]
    last = state["previous"]
    if last:
        key = last
        message = "Rechecking previous activity"
    elif state["live"]:
        try:
            key = catalog.select(req, choices, excluded=state["excluded"])
        except Exception:
            return _blocked(state, ["AI could not select a valid catalog activity. Retry or turn off AI for a local plan."])
        message = "AI replanned" if state["excluded"] else "AI selected"
    else:
        key = next(iter(choices))
        message = "Local alternative" if state["excluded"] else "Local selection"
    return {"candidate": key, "attempts": state["attempts"] + 1, "previous": "",
            "trace": state["trace"] + [f"{message}: {CATALOG[key]['title']}."], "status": "CHECK"}


def _validate(state):
    req = TeacherRequest.model_validate(state["request"])
    key = state["candidate"]
    item = CATALOG[key]
    checked = check_activity(req, item)
    trace = list(state["trace"])
    issues = list(checked["issues"])
    if not issues and key not in state["offers"] and state["offers"]:
        issues.append("A lower-cost alternative is available with the new inventory.")
    if not issues and state["live"]:
        try:
            verdict, reason = catalog.review(req, item, checked)
        except Exception:
            return _blocked(state, ["AI review did not finish. Check your connection, model and quota, then retry."])
        if verdict == "REJECTED":
            return _blocked(state, [reason or "The activity failed review."])
        if verdict != "APPROVED_FOR_TEACHER":
            issues.append(reason or "The activity needs another review.")
        else:
            trace.append("AI safety and science reviews passed. Teacher review is still required.")
    if issues:
        if state["attempts"] >= 2:
            return _blocked(state, issues)
        remaining = [k for k in CATALOG if CATALOG[k]["topic"] == req.topic and
                     k not in state["excluded"] and k != key]
        if not remaining:
            return _blocked(state, issues)
        return {"status": "REPLAN", "excluded": state["excluded"] + [key], "candidate": "",
                "trace": trace + issues + ["Looking for another activity."],
                "validation": {"feasible": False, "issues": issues}}
    trace.append("Classroom checks passed. Verify equipment and supervise the activity.")
    return {"status": "READY_FOR_REVIEW", "validation": checked, "trace": trace}


def _assessment(state):
    req = TeacherRequest.model_validate(state["request"])
    item = CATALOG[state["candidate"]]
    questions = item["questions"]
    warning = ""
    source = "Questions from the local science catalog."
    if state["live"]:
        try:
            questions = catalog.worksheet(req, item)
            source = "AI-generated questions. Check every answer before class."
        except Exception:
            warning = "AI worksheet unavailable. Catalog questions are shown."
    return {"questions": questions, "assessment_source": source, "warning": warning,
            "trace": state["trace"] + [warning or source]}


def _build():
    graph = StateGraph(State)
    for name, func in [("resources", _resources), ("choose", _choose),
                       ("check", _validate), ("worksheet", _assessment)]:
        graph.add_node(name, func)
    graph.add_edge(START, "resources")
    graph.add_conditional_edges("resources", lambda s: s["status"], {"READY": "choose", "BLOCKED": END})
    graph.add_conditional_edges("choose", lambda s: s["status"], {"CHECK": "check", "BLOCKED": END})
    graph.add_conditional_edges("check", lambda s: s["status"],
                                {"READY_FOR_REVIEW": "worksheet", "REPLAN": "resources", "BLOCKED": END})
    graph.add_edge("worksheet", END)
    return graph.compile()


_GRAPH = _build()


def run_workflow(request: TeacherRequest, previous_plan="", *, live=False):
    req = TeacherRequest.model_validate(request.model_dump())
    if CATALOG.get(previous_plan, {}).get("topic") != req.topic:
        previous_plan = ""
    state = _GRAPH.invoke({
        "request": req.model_dump(mode="json"), "live": live, "previous": previous_plan,
        "mode": "AI + catalog" if live else "Local catalog", "attempts": 0, "candidate": "",
        "trace": [], "questions": [], "assessment_source": "", "warning": "", "excluded": [],
        "validation": {"feasible": False, "issues": []},
    })
    return {k: v for k, v in state.items() if k not in {"previous", "offers", "excluded", "live"}}
