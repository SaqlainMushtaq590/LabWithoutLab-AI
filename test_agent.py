from agents import (
    AgentState,
    TeacherRequest,
    resource_agent_node,
    experiment_planning_node,
    safety_agent_node,
)
from agents.schemas import MaterialItem

if __name__ == "__main__":
    req = TeacherRequest(
        grade_level="Grade 6",
        subject="Physics",
        topic="Density of liquids (floating and sinking)",
        available_materials=[
            MaterialItem(name="Clear plastic bottle", quantity="6"),
            MaterialItem(name="Water", quantity="2 liters"),
            MaterialItem(name="Cooking oil", quantity="200 ml"),
        ],
        max_budget_pkr=300,
        num_students=30,
        duration_minutes=40,
        safety_restrictions=["No glass"],
        preferred_language="English",
    )

    state = AgentState(request=req)
    state = state.model_copy(update=resource_agent_node(state))
    state = state.model_copy(update=experiment_planning_node(state))
    state = state.model_copy(update=safety_agent_node(state))

    print("TITLE:", state.experiment_plan.title)
    print("SAFETY STATUS:", state.safety_validation.status)
    print("GROUPING:", state.experiment_plan.classroom_grouping_and_timing)
