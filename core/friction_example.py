"""An explicitly selected local reference separate from every AI-generated result."""
from agents.designer import Investigation
from core.design import template, validate
from core.schemas import DesignRequest

MODE = "Local example"
_READY = "READY_FOR_REVIEW"


def available(req):
    return (isinstance(req, DesignRequest) and req.topic == "Friction and motion"
            and req.arrangement == "demo" and req.duration >= 12
            and req.materials.get("envelopes", 0) >= 1 and req.materials.get("pencils", 0) >= 1)


def activity():
    return Investigation(
        title="Will the pencil roll or slide?",
        inquiry="How does the direction of a gentle push affect the motion of a round pencil?",
        change="Push across the pencil's length, then along its length.",
        keep_same="Use the same pencil, starting position, flat envelope and a similar gentle push.",
        observe="Look for the side of the pencil turning as it moves. Report what actually happens.",
        minutes=12,
        supplies=[{"key": "envelopes", "count": 1}, {"key": "pencils", "count": 1}],
        objectives=["Distinguish rolling from sliding by observing rotation."],
        procedure=[
            "The teacher checks for a short, blunt, round pencil with a visible side design and an empty envelope large enough for both trials. Skip the activity if either is unsuitable.",
            "Lay the envelope flat in the middle of the desk. Hold its corner still. Rest the pencil near its centre. Ask the class to predict what will happen.",
            "Gently nudge the middle of the pencil sideways. Stop it on the envelope. Ask whether the side design turned.",
            "Return it to the same position. Gently nudge its flat end along its length. Stop it on the envelope. Ask the same question.",
            "Repeat each trial twice, alternating the order. Compare observations aloud, including any mixed motion."
        ],
        science="A sideways push can make the pencil move and turn. Friction at the surface can provide the turning effect needed for rolling. A lengthwise push tends to make it slide without turning around its long axis. Sliding friction opposes the relative motion of the two surfaces. These observations alone do not measure friction.",
        observation="The side design may turn during the sideways trial and stay facing the same way in the lengthwise trial. Shape and how the push is applied can affect the result.",
        precautions=["Only the teacher moves the pencil. Keep the motion short, slow and away from faces and desk edges."],
        questions=[
            dict(question="Which variable changed?", answer="The direction of the push relative to the length of the pencil."),
            dict(question="What suggests rolling?", answer="The pencil turns around its long axis as it travels. It may also slip."),
            dict(question="Why use the same envelope for both trials?", answer="To keep the contact surface as similar as possible while changing the direction of the push.")
        ])


def build(req):
    if not available(req):
        raise ValueError("Check the class format, available time and materials.")
    draft = activity()
    check = validate(dict(req=req, draft=draft, previous="", trace=[], attempts=1))
    if not check.get("validation", {}).get("feasible"):
        raise ValueError("The local example does not fit these settings.")
    item = template(req, draft)
    item.update(id="local_pencil_envelope", source_name="Local classroom example. Verify suitability and science before use.")
    return dict(mode=MODE, status=_READY, request=req.model_dump(mode="json"),
                candidate=item["id"], experiment=item, validation=check["validation"],
                questions=[q.model_dump() for q in draft.questions], attempts=1,
                assessment_source="Questions supplied with the local example. Teacher review required.",
                trace=["You selected a separate local example. No AI review was performed on this example.",
                       *check["trace"], "Check the actual pencil shape, size and condition before teaching."])
