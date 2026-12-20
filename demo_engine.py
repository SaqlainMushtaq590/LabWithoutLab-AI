"""Grade 7 rehearsal. Only --live sends a request to Groq."""
import argparse
from core.schemas import TeacherRequest
from core.workflow import run_workflow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Use your configured Groq key")
    args = parser.parse_args()
    req = TeacherRequest(grade=7, topic="Air pressure", students=30, duration=40, budget=200,
                         materials=dict(plastic_bottles=6, balloons=6, cups=6, bowls=6,
                                        paper_towels=6, water_ml=3000))
    previous = ""
    for index in range(3):
        result = run_workflow(req, previous, live=args.live)
        print(f"\n{index + 1}. {result['mode']} | {result['candidate'] or 'BLOCKED'}")
        for event in result["trace"]:
            print(event.replace("—", "-").encode("ascii", "replace").decode())
        if index == 2:
            if result["validation"]["feasible"]:
                raise SystemExit("Expected a blocked plan.")
            print("Demo passed.")
            return
        if not result["validation"]["feasible"]:
            raise SystemExit("No valid plan returned.")
        previous = result["candidate"]
        removed = "balloons" if previous == "bottle_balloon" else "cups"
        req.materials[removed] = 0
        print("Removed", removed)


if __name__ == "__main__":
    main()
