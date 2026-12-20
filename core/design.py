"""LangGraph for a new draft, independent checks, and at most one revision."""
import re
from math import ceil
from time import monotonic
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from agents import designer
from core.bridge import check_activity, set_count
from core.materials import RESTRICTED, permitted, supports
from core.schemas import DesignRequest, MATERIALS
from core.supply_check import material_issue, sections

# This conservative check supplements the two model reviews and human supervision.
_UNSAFE = re.compile(
    r"(?i)\b(?:flames?|fire|burn(?:ing)?|matches|lighter|ignite|heat(?:ing|ed)?|hot|boil(?:ing)?|"
    r"lasers?|mains|voltage|sockets?|wiring|wires?|batter(?:y|ies)|electricity|outlets?|plug|"
    r"cut(?:ting)?|scissors|needles?|knives|knife|blades?|glass|shatter|pierce|puncture|"
    r"acid|bleach|chemicals?|powder|solvents?|alcohol|toxic|fumes?|smoke|"
    r"inhal\w*|ingest\w*|taste|drink|mouth|skin|swallow\w*|blow\w*|"
    r"pressuri[sz]\w*|sealed|explos\w*|combust\w*|launch\w*|projectiles?|throw\w*|"
    r"stare|sunlight|culture|bacteria|mould|mold|blood|microbes?|dismantle|disassemble)\b"
    r"|https?://|www\.|[<>]|\]\(|\x00"
)
_RULES = {
    "lamps": "Teacher only. Verify a fixed, cool LED lamp is already on. Keep hands clear and look only at the shadow.",
    "water_ml": "Use shallow room-temperature water. Wipe any spill immediately.",
    "magnets": "Use large intact classroom magnets only. Keep away from medical implants and electronic devices.",
    "balloons": "Teacher handles balloons and checks for latex sensitivity. Keep away from faces and remove damaged pieces.",
}


class Flow(TypedDict, total=False):
    req: DesignRequest
    previous: str
    feedback: str
    attempts: int
    trace: list[str]
    stage: str
    draft: designer.Investigation
    validation: dict
    issues: list[str]
    resume_node: str
    delay: int


def stop(s, problem):
    return {"stage": "blocked", "issues": [problem], "trace": s["trace"] + [problem]}


def retry(s, reason, *, internal=""):
    if s["attempts"] >= 2:
        return stop(s, reason)
    return {"stage": "revise", "feedback": internal or reason,
            "trace": s["trace"] + [reason, "Replanning once with the same confirmed inventory."]}


def service_error(s, exc, part):
    code = getattr(exc, "status_code", None)
    if code == 429:
        node = {"safety": "review_safety", "science": "review_science"}.get(s["stage"], "generate")
        delay = getattr(exc, "retry_after", None)
        message = f"{part} paused. Groq reached a usage limit."
        if not delay:
            message += " Groq gave no retry time, so the app will wait one minute before another attempt."
        return {**stop(s, message), "resume_node": node, "delay": delay or 60}
    hint = {401: "Check the server's private Groq key.",
            403: "Check model access on your Groq account.",
            404: "Check the configured Groq model."}.get(code, "Check your connection and model, then retry.")
    return stop(s, f"{part} did not finish. {hint} No sample lesson was substituted.")


def start(s):
    req = s["req"]
    allowed = permitted(req.materials, req.restrictions)
    if not supports(req.topic, allowed):
        return stop(s, "Choose a topic that matches the confirmed supplies and restrictions.")
    count = set_count(req)
    label = "one teacher demonstration" if req.arrangement == "demo" else f"{count} groups of up to five"
    return {"stage": "draft", "trace": [f"Using confirmed supplies for {label}. Topic: {req.topic}."]}


def propose(s):
    attempt = s["attempts"] + 1
    note = ("AI is redesigning the investigation." if s.get("previous") or attempt > 1
            else "AI is drafting a new investigation from the confirmed materials.")
    updated = {**s, "attempts": attempt, "trace": s["trace"] + [note]}
    try:
        output = designer.propose(s["req"], s["previous"], s.get("feedback", ""))
    except Exception as exc:
        if isinstance(exc, ValidationError) or getattr(exc, "invalid_response", False):
            result = retry(updated, "The AI draft was incomplete. Use the requested structure and three question-answer pairs.")
        else:
            result = service_error(updated, exc, "AI design")
        return {**result, "attempts": attempt}
    return {"attempts": attempt, "stage": "check", "draft": output, "trace": updated["trace"]}


def template(req, draft):
    keys = {row.key for row in draft.supplies}
    return dict(id="design_" + uuid4().hex, title=draft.title, topic=req.topic,
                grades=[req.grade], minutes=draft.minutes,
                materials={row.key: row.count for row in draft.supplies},
                tags=[tag for tag, names in RESTRICTED.items() if keys & names],
                objectives=draft.objectives, procedure=draft.procedure, science=draft.science,
                observation=draft.observation, inquiry=draft.inquiry, change=draft.change,
                keep_same=draft.keep_same, observe=draft.observe,
                precautions=list(dict.fromkeys([*_extra_precautions(keys), *draft.precautions])),
                source_name="Original AI draft. Check the science against your course material before class.",
                source_url="")


def _extra_precautions(keys):
    return [text for key, text in _RULES.items() if key in keys]


def validate(s):
    req, draft = s["req"], s["draft"]
    prose = " ".join(line for _, line in sections(draft))
    if _UNSAFE.search(prose):
        return stop(s, "The draft did not pass the classroom risk screen. Try a different topic or materials.")
    keys = {m.key for m in draft.supplies}
    if len(keys) != len(draft.supplies):
        return retry(s, "Combine duplicate materials into a single quantity for each item.")
    available = permitted(req.materials, req.restrictions)
    if keys - available:
        missing = ", ".join(MATERIALS.get(k, "unknown item") for k in sorted(keys - available))
        return retry(s, f"The draft lists unconfirmed or restricted supplies ({missing}). Use only the confirmed items.")
    if "water_ml" in keys and keys & {"lamps","calculators","clocks","watches","timers"}:
        return stop(s, "Water and electrical items cannot be combined in this activity.")
    if req.arrangement == "groups" and keys & {"lamps", "balloons"}:
        return retry(s, "Lamp and balloon activities require the teacher demonstration setting.")
    issue = material_issue(draft, keys, available)
    if issue:
        return retry(s, issue, internal=issue + " Rewrite the affected fields using only declared items. "
                     "Remove extra measuring and recording tools. Use direct observations and spoken answers.")
    if not supports(req.topic, keys):
        names = " and ".join(MATERIALS[k] for k in supports(req.topic, available))
        return retry(s, f"The draft supplies do not fit this topic. Try {names}.")
    focus = designer.focus_pair(req)
    if focus and (set(focus) != keys or any(m.count != 1 for m in draft.supplies)):
        return retry(s, "For this demonstration, use one envelope and one pencil only.")
    if s["previous"] and draft.title.casefold() == s["previous"].casefold():
        return retry(s, "Create a different investigation for the current inventory.")
    item = template(req, draft)
    check = check_activity(req, item)
    if not check["feasible"]:
        return retry(s, " ".join(check["issues"]))
    names = ", ".join(f"{m['Material']} ({m['Required']})" for m in check["materials"])
    return {"stage": "safety", "validation": check, "trace": s["trace"] + [
        "Required for the class: " + names + ".",
        f"Python verified the materials, duration, restrictions and extra cost of PKR {check['cost']:,.2f}."]}


def review(s, *, science):
    role = "Science and worksheet review" if science else "Safety and inventory review"
    try:
        check = designer.review(s["req"], s["draft"], science=science)
    except Exception as exc:
        return service_error(s, exc, role)
    flags = [value for key, value in check.model_dump().items() if key not in {"status","feedback"}]
    if check.status == "REJECT":
        return stop(s, f"{role} rejected the draft. Try different materials or a different topic.")
    if check.status != "PASS" or not all(flags):
        return retry(s, f"{role} requested changes.", internal=role + " requested revision. " + check.feedback)
    return {"stage": "done" if science else "science", "trace": s["trace"] + [role+" passed."]}


def _build():
    graph = StateGraph(Flow)
    graph.add_node("inventory", start)
    graph.add_node("generate", propose)
    graph.add_node("verify", validate)
    graph.add_node("review_safety", lambda s: review(s, science=False))
    graph.add_node("review_science", lambda s: review(s, science=True))
    graph.add_conditional_edges(START, lambda s: s.get("resume_node", "inventory"),
                                {k: k for k in ("inventory", "generate", "review_safety", "review_science")})
    for node, next_states in [
        ("inventory", {"draft":"generate"}),
        ("generate", {"check":"verify", "revise":"generate"}),
        ("verify", {"revise":"generate","safety":"review_safety"}),
        ("review_safety", {"revise":"generate","science":"review_science"}),
        ("review_science", {"revise":"generate","done":END}),
    ]:
        graph.add_conditional_edges(node, lambda s: s["stage"], {**next_states, "blocked":END})
    return graph.compile()


_GRAPH = _build()


class DesignSession:
    """One private, in-memory pause per teacher session. Never put it in exports."""

    def __init__(self):
        self._held = None
        self._ready_at = 0.0

    def matches(self, request):
        return self._held is not None and self._held["req"] == request

    def remaining(self):
        return max(0, ceil(self._ready_at - monotonic()))

    def run(self, request: DesignRequest, previous=""):
        req = DesignRequest.model_validate(request.model_dump())
        seed = dict(req=req, previous=previous[:95], trace=[], attempts=0)
        if self.matches(req):
            if self.remaining():
                return _result(self._held)
            held = self._held
            node = held["resume_node"]
            seed = {k: held[k] for k in ("previous", "feedback", "attempts", "draft", "validation") if k in held}
            seed.update(req=req, resume_node=node,
                        stage={"generate": "draft", "review_safety": "safety", "review_science": "science"}[node],
                        trace=held["trace"][-35:] + ["Resuming at the interrupted step."])
            if node == "generate":
                # A rate-limited request did not produce a design or use a revision.
                seed["attempts"] -= 1
        self._held = None
        self._ready_at = 0.0
        s = _GRAPH.invoke(seed)
        if s.get("delay") and s["stage"] == "blocked":
            self._held = s
            self._ready_at = monotonic() + s["delay"]
        return _result(s)


def design_experiment(request: DesignRequest, previous=""):
    return DesignSession().run(request, previous)


def _result(s):
    req = s["req"]
    res = dict(mode="AI design", request=req.model_dump(mode="json"),
               attempts=s["attempts"], trace=list(s["trace"]), candidate="", questions=[],
               validation={"feasible":False,"issues":s.get("issues", [])}, status="BLOCKED")
    if s["stage"] != "done":
        return res
    draft = s["draft"]
    item = template(req, draft)
    res.update(candidate=item["id"], experiment=item, validation=s["validation"], status="READY_FOR_REVIEW",
               questions=[q.model_dump() for q in draft.questions],
               assessment_source="AI-drafted questions and answers. Check each answer before class.")
    res["trace"].append("Teacher review and active supervision are required.")
    return res
