from core.schemas import TeacherRequest
from core.llm import AIService
from core.workflow import run_workflow

if __name__ == "__main__":
    inputs = TeacherRequest(
        grade=7, topic="Air pressure", students=30, duration=40, budget=200,
        materials={"plastic_bottles":6,"balloons":6,"cups":6,"bowls":6,
                   "paper_towels":6,"water_ml":3000})
    ai = AIService()
    first=run_workflow(ai,inputs)
    for line in first["trace"]:
        print(line)
    if first["validation"]["feasible"]:
        selected=first["candidate"]
        missing="balloons" if selected=="bottle_balloon" else "cups"
        inputs.materials[missing]=0
        print("\nRemoved:",missing)
        second=run_workflow(ai,inputs,selected)
        for line in second["trace"]:
            print(line)
        print("\nFeasible:",second["validation"]["feasible"], "| Candidate:",second["candidate"])
