# Backend (Member 3): kaise use karein

Use core.bridge.agent_request(form) and core.bridge.catalog_plan(form, item) for catalog activities.

## Do functions jo team ko chahiye

| Function | Kab | Input | Output |
|---|---|---|---|
| `backend.pipeline.run_checks(request, plan)` | Planning ke baad (replanning loop mein) | `request`: `state.request.model_dump()`, `plan`: `state.experiment_plan.model_dump()` | dict: `is_ok`, `resources`, `budget`, `unparsed_required`, `unparsed_materials`, `feedback_for_replan`, `experiment` |
| `backend.report.create_teacher_pdf(request, plan, output, final_status, assessment=None, reviewed=False)` | Sirf approve hone ke baad | upar jaisa, `output` = file path ya `io.BytesIO`, `final_status` = `state.final_status` | `{"output": output, "checks": run_checks(...)}` |

## Example

```python
import io
from backend.pipeline import run_checks
from backend.report import create_teacher_pdf

request = state.request.model_dump()
plan = state.experiment_plan.model_dump()

# 1) Replanning ke liye: plain Python checks (LLM nahi)
checks = run_checks(request, plan)
if not checks["is_ok"]:
    feedback = checks["feedback_for_replan"]   # replanning agent ko do

# 2) PDF: sirf jab final_status == "APPROVED_FOR_TEACHER"
buffer = io.BytesIO()
create_teacher_pdf(
    request, plan, buffer, state.final_status,
    assessment=state.assessment_pack.model_dump() if state.assessment_pack else None,
    reviewed=False,   # True sirf jab teacher ne khud review confirm kiya
)
pdf_bytes = buffer.getvalue()   # Streamlit st.download_button ke liye
```

## Naam ka farq (adapter ye khud sambhalta hai)

| Member 4 (`TeacherRequest`) | Backend (`ExperimentRequest`) |
|---|---|
| `grade_level: "Grade 7"` | `grade: 7` |
| `available_materials` (`quantity` string, unit nahi) | `materials` (`quantity` float + `unit`) |
| `max_budget_pkr`, `num_students`, `duration_minutes` | `budget`, `students`, `duration` |

## Resource and budget checks

Quantities cover the entire class. Combine repeated items and convert compatible units before comparing.
Only missing amounts with a confirmed quote enter the bill. An empty purchase_prices list forbids purchases.
For older agent requests without purchase_prices, a positive estimated unit cost acts as a quote.
A blank price never implies a free item. The app counts water in mL and does not buy water.

An unparsed requirement, an incompatible unit, an unpurchasable shortage or an excessive bill blocks the
backend report even when a caller claims approval. Apply the complete workflow for grade, duration,
restrictions, safety and science review. The Streamlit user interface uses ui/printout.py.

Run python -m pytest -q from the project root after installing requirements-dev.txt.
