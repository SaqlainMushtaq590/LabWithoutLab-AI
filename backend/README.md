# Backend (Member 3): kaise use karein

Yeh modules plain Python dicts lete hain. `src.agents` import NAHI karte (kyunke `src/agents/llm.py` import par Groq key mangta hai). Caller ko bas `model_dump()` dena hai.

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

## Faislay aur hadood (zaroor padho)

- **Budget** sirf plan ke required materials par nikalta hai (quantity plan se, unit cost teacher ki list se). Cost na mile to 0 aur `materials_without_cost` mein warning.
- **`required_materials` abhi free-text strings hain** (jaise `"6 clear plastic bottles"`). Adapter `"<number> [unit] <name>"` format parse karta hai. Jo parse na ho (`"a pinch of salt"`, `"2-3 balloons"`) woh `unparsed_required` mein aata hai aur PDF mein "Not Checked" section mein dikhta hai. `is_ok` us par False hota hai.
- Request quantity **puri class ka total** maani jati hai (per-group nahi).
- Naam/unit match: lowercase aur spaces saaf, **plural ya spelling fuzzy match nahi** ("bottle" aur "bottles" alag hain).
- **PDF abhi sirf English** (Helvetica). Urdu plan ka PDF baad ka kaam hai.
- `create_teacher_pdf` `APPROVED_FOR_TEACHER` ke ilawa par `ValueError` deta hai aur kuch nahi likhta.
- Galat request (grade 5-10 se bahar, negative budget, saare materials ki quantity na samajh aana) par `pydantic.ValidationError` aata hai. Grade mein number na ho to `ValueError`. Caller ko pakadna chahiye.
- Team se maangi gayi madad: agar `ExperimentPlan.required_materials` structured (`name`, `quantity` total, `unit`) ho jaye to parsing ki zaroorat nahi, adapter dicts ko seedha use karta hai.

## Tests chalana

```powershell
python -m pytest -q
```

Koi API key ya asli database nahi chahiye (repository tests temporary DB par chalte hain).