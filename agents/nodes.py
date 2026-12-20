from .llm import FAST_MODEL, PRIMARY_MODEL, call_structured_llm
from .prompts import (
    ASSESSMENT_AGENT_PROMPT,
    BUDGET_AGENT_PROMPT,
    EXPERIMENT_PLANNING_PROMPT,
    REPLANNING_PROMPT,
    RESOURCE_AGENT_PROMPT,
    SAFETY_AGENT_PROMPT,
    SCIENTIFIC_VALIDATION_PROMPT,
)
from .schemas import (
    AgentState,
    AssessmentPack,
    BudgetAnalysis,
    ExperimentPlan,
    ResourceAnalysis,
    SafetyValidationResult,
    ScientificValidationResult,
)


def master_router_node(state: AgentState) -> dict:
    """
    Lightweight Python router (saves API rate limits).
    Decides whether to finish, replan, or reject.
    """
    safety = state.safety_validation
    budget = state.budget_analysis
    science = state.scientific_validation

    if safety and safety.status == "REJECT":
        return {"final_status": "REJECTED", "feedback_for_replan": "Safety review rejected this plan."}

    issues = []
    if not state.experiment_plan or not state.constraints_passed:
        issues.append("A verified plan with current classroom checks is required.")
    if not safety or safety.status != "PASS":
        issues.append("Safety approval is missing or needs revision.")
    if not budget or not budget.within_budget or budget.estimated_total_pkr > state.request.max_budget_pkr:
        issues.append("The budget check is missing or failed.")
    if not science or not science.is_scientifically_valid or science.issues_found:
        issues.append("Scientific review is incomplete or found issues.")
    if state.resource_analysis and state.resource_analysis.missing_critical_items:
        issues.append("Critical resources are missing.")

    if not issues:
        return {"final_status": "APPROVED_FOR_TEACHER", "feedback_for_replan": ""}
    return {"final_status": "REJECTED" if state.revision_count >= state.max_revisions else "PENDING",
            "feedback_for_replan": " ".join(issues)}


def resource_agent_node(state: AgentState) -> dict:
    user_prompt = f"Teacher Request:\n{state.request.model_dump_json(indent=2)}"
    result = call_structured_llm(
        RESOURCE_AGENT_PROMPT,
        user_prompt,
        ResourceAnalysis,
        model=FAST_MODEL,
        temperature=0.2,
    )
    return {"resource_analysis": result}


def experiment_planning_node(state: AgentState) -> dict:
    user_prompt = (
        f"Teacher Request:\n{state.request.model_dump_json(indent=2)}\n\n"
        f"Resource Analysis:\n{state.resource_analysis.model_dump_json(indent=2) if state.resource_analysis else 'None'}"
    )
    result = call_structured_llm(
        EXPERIMENT_PLANNING_PROMPT,
        user_prompt,
        ExperimentPlan,
        model=PRIMARY_MODEL,
        temperature=0.5,
    )
    return {"experiment_plan": result, "constraints_passed": False, "final_status": "PENDING",
            "safety_validation": None, "scientific_validation": None, "budget_analysis": None}


def budget_agent_node(state: AgentState) -> dict:
    user_prompt = (
        f"Max Budget PKR: {state.request.max_budget_pkr}\n"
        f"Number of Students: {state.request.num_students}\n"
        f"Available Materials: {[m.model_dump() for m in state.request.available_materials]}\n\n"
        f"Proposed Experiment:\n{state.experiment_plan.model_dump_json(indent=2) if state.experiment_plan else 'None'}"
    )
    result = call_structured_llm(
        BUDGET_AGENT_PROMPT,
        user_prompt,
        BudgetAnalysis,
        model=FAST_MODEL,
        temperature=0.2,
    )
    return {"budget_analysis": result}


def scientific_validation_node(state: AgentState) -> dict:
    user_prompt = (
        f"Curated Knowledge Base Reference:\n{state.knowledge_base_context or 'None provided'}\n\n"
        f"Proposed Experiment:\n{state.experiment_plan.model_dump_json(indent=2) if state.experiment_plan else 'None'}"
    )
    result = call_structured_llm(
        SCIENTIFIC_VALIDATION_PROMPT,
        user_prompt,
        ScientificValidationResult,
        model=PRIMARY_MODEL,
        temperature=0.1,
    )
    return {"scientific_validation": result}


def safety_agent_node(state: AgentState) -> dict:
  user_prompt = (
      f"Grade Level: {state.request.grade_level}\n"
      f"Requested Topic: {state.request.topic}\n"
      f"Requested Materials: {[m.name for m in state.request.available_materials]}\n"
      f"Teacher Safety Restrictions: {state.request.safety_restrictions}\n\n"
      f"Proposed Experiment:\n{state.experiment_plan.model_dump_json(indent=2) if state.experiment_plan else 'None'}"
  )
  result = call_structured_llm(
      SAFETY_AGENT_PROMPT,
      user_prompt,
      SafetyValidationResult,
      model=PRIMARY_MODEL,
      temperature=0.1,
  )
  return {"safety_validation": result}


def replanning_node(state: AgentState) -> dict:
    user_prompt = (
        f"Teacher Request:\n{state.request.model_dump_json(indent=2)}\n\n"
        f"Previous Experiment Plan:\n{state.experiment_plan.model_dump_json(indent=2) if state.experiment_plan else 'None'}\n\n"
        f"Issues to Fix:\n{state.feedback_for_replan}"
    )
    result = call_structured_llm(
        REPLANNING_PROMPT,
        user_prompt,
        ExperimentPlan,
        model=PRIMARY_MODEL,
        temperature=0.4,
    )
    return {
        "constraints_passed": False, "safety_validation": None, "scientific_validation": None,
        "budget_analysis": None, "final_status": "PENDING",
        "experiment_plan": result,
        "revision_count": state.revision_count + 1,
    }


def assessment_agent_node(state: AgentState) -> dict:
    user_prompt = (
        f"Grade Level: {state.request.grade_level}\n"
        f"Language: {state.request.preferred_language}\n\n"
        f"Final Experiment Plan:\n{state.experiment_plan.model_dump_json(indent=2) if state.experiment_plan else 'None'}"
    )
    result = call_structured_llm(
        ASSESSMENT_AGENT_PROMPT,
        user_prompt,
        AssessmentPack,
        model=PRIMARY_MODEL,
        temperature=0.5,
    )
    return {"assessment_pack": result}