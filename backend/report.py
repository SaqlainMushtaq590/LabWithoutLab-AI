
from backend.pdf_generator import generate_experiment_pdf
from backend.pipeline import run_checks

APPROVED = "APPROVED_FOR_TEACHER"


def create_teacher_pdf(request, plan, output, final_status, assessment=None, reviewed=False):
    """
    request     : TeacherRequest ka dict (request.model_dump())
    plan        : ExperimentPlan ka dict
    output      : file path (str) ya file-like (io.BytesIO)
    final_status: AgentState.final_status. Sirf "APPROVED_FOR_TEACHER" par PDF banta hai.
    assessment  : AssessmentPack ka dict (optional)
    reviewed    : teacher ne review confirm kiya? (header ka text badalta hai)

    Wapas: {"output": output, "checks": run_checks() ka result}
    Rejected/pending plan par ValueError aata hai (kuch likha nahi jata).
    """
    # Sabse pehle status check: rejected plan ka PDF kabhi nahi banna chahiye
    if final_status != APPROVED:
        raise ValueError(
            f"PDF sirf {APPROVED} plan ka ban sakta hai, final_status mila: {final_status!r}"
        )

    checks = run_checks(request, plan)
    if not checks["is_ok"]:
        raise ValueError(checks["feedback_for_replan"])
    experiment = checks["experiment"]

    generate_experiment_pdf(
        plan,
        output,
        assessment=assessment,
        budget=checks["budget"],
        resources=checks["resources"],
        request={"grade": experiment.grade, "topic": experiment.topic},
        reviewed=reviewed,
        unchecked_materials=checks["unparsed_required"],
    )

    return {"output": output, "checks": checks}