
import os
import json
import math

from typing import TypedDict
from dotenv import load_dotenv
from groq import Groq
from langgraph.graph import StateGraph, START, END

load_dotenv(override=True)

client = Groq(
    api_key=os.getenv("GROQ_API_KEY"),
    timeout=30.0,
    max_retries=1
)

MODEL = os.getenv("GROQ_MODEL")


# ==========================================
# 1. SAMPLE EXPERIMENT KNOWLEDGE BASE
# ==========================================

EXPERIMENTS = {
    "bottle_balloon": {
        "title": "Air Pressure Using a Bottle and Balloon",
        "materials_per_group": {
            "plastic_bottles": 1,
            "balloons": 1
        },
        "duration": 30
    },
    "trapped_air": {
        "title": "Trapped Air Using Cups and Water",
        "materials_per_group": {
            "cups": 1,
            "bowls": 1,
            "water_ml": 200
        },
        "duration": 25
    }
}


# ==========================================
# 2. SHARED AGENT STATE
# ==========================================

class AgentState(TypedDict):
    request: dict
    candidate: str
    attempts: int
    issues: list[str]
    feasible: bool


# ==========================================
# 3. RESOURCE AND BUDGET VALIDATOR
# ==========================================

def check_plan(request, candidate):

    if candidate not in EXPERIMENTS:
        return ["No recognized experiment selected."]

    experiment = EXPERIMENTS[candidate]

    groups = math.ceil(request["students"] / 5)

    issues = []

    for material, quantity in (
        experiment["materials_per_group"].items()
    ):
        required = quantity * groups
        available = request["materials"].get(material, 0)

        if available < required:
            issues.append(
                f"Insufficient {material}: "
                f"required {required}, available {available}"
            )

    if experiment["duration"] > request["duration"]:
        issues.append("Insufficient classroom time.")

    # Demo uses existing materials only.
    estimated_cost = 0

    if estimated_cost > request["budget"]:
        issues.append("Budget exceeded.")

    return issues


# ==========================================
# 4. EXPERIMENT PLANNING AND REPLANNING
# ==========================================

def planning_agent(state: AgentState):

    attempt = state["attempts"] + 1

    if attempt == 1 and state["candidate"]:
        print("\n[Planning Agent] Reviewing previous plan.")

        return {"attempts": attempt}

    print(f"\n[Planning Agent] Attempt {attempt}")

    options = EXPERIMENTS

    if attempt > 1:

        print("[Replanning Agent] Finding alternatives...")

        options = {
            key: value
            for key, value in EXPERIMENTS.items()
            if not check_plan(state["request"], key)
        }

    if not options:
        return {
            "candidate": "",
            "attempts": attempt
        }

    prompt = {
        "teacher_request": state["request"],
        "available_experiments": options,
        "validation_issues": state["issues"]
    }

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a science experiment planning agent. "
                    "Select one suitable experiment from the "
                    "provided options. Do not invent experiments. "
                    "Return a JSON object containing only "
                    "the key candidate with an experiment ID. "
                    "If none is feasible, use an empty string."
                )
            },
            {
                "role": "user",
                "content": json.dumps(prompt)
            }
        ],
        response_format={"type": "json_object"},
        max_completion_tokens=1500
    )

    result = json.loads(
        response.choices[0].message.content
    )

    candidate = result.get("candidate", "")

    if not isinstance(candidate, str):
        candidate = ""

    if candidate not in options:
        candidate = ""

    print("Selected experiment:", candidate)

    return {
        "candidate": candidate,
        "attempts": attempt
    }


# ==========================================
# 5. VALIDATION NODE
# ==========================================

def validation_agent(state: AgentState):

    print("\n[Validator] Checking experiment...")

    issues = check_plan(
        state["request"],
        state["candidate"]
    )

    if issues:
        print("Validation failed:")
        for issue in issues:
            print("-", issue)

    else:
        print("Resource and budget checks passed.")

    return {
        "issues": issues,
        "feasible": not issues
    }


# ==========================================
# 6. CONDITIONAL DECISION
# ==========================================

def decide_next(state: AgentState):

    if state["feasible"]:
        return "finish"

    if state["attempts"] >= 2:
        return "finish"

    return "replan"


# ==========================================
# 7. LANGGRAPH WORKFLOW
# ==========================================

workflow = StateGraph(AgentState)

workflow.add_node("planning", planning_agent)
workflow.add_node("validation", validation_agent)

workflow.add_edge(START, "planning")
workflow.add_edge("planning", "validation")

workflow.add_conditional_edges(
    "validation",
    decide_next,
    {
        "replan": "planning",
        "finish": END
    }
)

app = workflow.compile()


# ==========================================
# 8. EXECUTE WORKFLOW
# ==========================================

def run_experiment(request, previous_plan=""):

    result = app.invoke({
        "request": request,
        "candidate": previous_plan,
        "attempts": 0,
        "issues": [],
        "feasible": False
    })

    print("\n================================")
    print("FINAL RESULT")
    print("================================")

    if result["feasible"]:

        experiment = EXPERIMENTS[result["candidate"]]

        print("Experiment:", experiment["title"])
        print("Estimated additional cost: PKR 0")
        print("Status: Feasible; teacher review required.")

    else:
        print("No feasible experiment found.")

    print("Planning attempts:", result["attempts"])

    return result


# ==========================================
# 9. TEST SCENARIOS
# ==========================================

if __name__ == "__main__":

    teacher_request = {
        "grade": 7,
        "topic": "Air pressure and trapped air",
        "students": 30,
        "budget": 200,
        "duration": 40,
        "materials": {
            "plastic_bottles": 6,
            "balloons": 6,
            "cups": 6,
            "bowls": 6,
            "water_ml": 1200
        }
    }

    try:

        print("\nTEST 1: Original experiment planning")

        first_result = run_experiment(teacher_request)

        if first_result["feasible"]:

            updated_request = {
                **teacher_request,
                "materials": {
                    **teacher_request["materials"]
                }
            }

            selected = first_result["candidate"]

            # Simulate a resource becoming unavailable.
            if selected == "bottle_balloon":
                updated_request["materials"]["balloons"] = 0
                print("\nRESOURCE CHANGE: Balloons unavailable.")

            else:
                updated_request["materials"]["cups"] = 0
                print("\nRESOURCE CHANGE: Cups unavailable.")

            print("\nTEST 2: Automatic replanning")

            run_experiment(
                updated_request,
                previous_plan=selected
            )

    except Exception as error:

        print("Execution failed:", type(error).__name__)
        print("Check API limits or request configuration.")
