# LabWithoutLab AI | Agentic Six
Plan a teacher-supervised science activity around confirmed resources. Educational prototype. Verify content and safety with a qualified teacher.

## Windows / Python 3.12
Run in the repository root. Only create the environment once.
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "from core.schemas import TOPICS; print(TOPICS)"
```

## Six owners
1. Saqlain starts the shared schemas, loader and project structure. Last, connect LangGraph, demo and integration tests.
2. Frontend implements app.py and ui/.
3. Backend implements tools/, database/ and backend tests.
4. AI implements core/llm.py, agents/ and AI tests.
5. Design supplies assets/lwl/ and .streamlit/config.toml.
6. Research supplies data/experiments.json and docs/.

## Agreed interface
- core.schemas.TeacherRequest(grade, topic, students, duration, budget, materials, prices, restrictions). Inventory is for the whole class. Catalog amounts are per group. Water is in mL.
- core.catalog.CATALOG maps an ID to one record. A missing data file yields an empty mapping until the research PR lands. A malformed data file raises an error.
- tools.validation.validate_plan(request, candidate) returns feasible, groups, materials, cost, issues.
- agents.vision_agent.recognize_materials(ai, data) returns (inventory, notes).
- agents.planning_agent.select_experiment(ai, request, issues, replan=False) returns a known ID or an empty string.
- agents.assessment_agent.create_worksheet(ai, template, grade) returns question/answer pairs.
- core.workflow.run_workflow(ai, request, previous_plan="") returns candidate, request, validation, attempts, questions, assessment_source, trace and mode. None as ai means explicit non-AI practice mode.
- tools.pdf_export.make_pdf(result, reviewed=False) returns bytes. database.history.save_plan and recent use a per-session ID.

## After integration
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe demo_engine.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```
Practice mode uses catalog ordering, fixed questions and no external AI. For live mode, copy .env.example to a private .env once, add your own Groq key and check model availability. Turn off Practice in the sidebar or run demo_engine.py --live. Photo processing sends the photo to Groq. Do not upload private images. Never commit API keys. No keys are needed to test locally. SQLite history is opt-in, session scoped and saved locally. Data on a hosted instance can disappear or persist on disk. Avoid storing personal data.

## Scope
Four example activities and three topics in the reference version. One retry after a failed constraint check. Prices are teacher inputs, not live market prices. No water purchases. Review is self-reported, not certification. Verify sources before classroom use.
