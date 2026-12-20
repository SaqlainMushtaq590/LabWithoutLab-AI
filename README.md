# LabWithoutLab AI | Agentic Six
Plan a teacher-supervised science activity around confirmed resources. Educational prototype. Verify content and safety with a qualified teacher.

## Run on Windows with Python 3.12

Run these in the repository root. Skip the first line if .venv already exists.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe demo_engine.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Rehearse without an API key

Start with Grade 7, Air pressure, 30 students, 40 minutes and PKR 200. Leave prices blank.
Confirm the example inventory and generate a plan. Expect six groups, a bottle and balloon activity, and no purchases.
Set balloons to zero, confirm again and select Replan. The inverted cup activity should appear.
Set cups to zero as well, confirm and replan. The app explains the shortages and blocks export.

## Optional live mode

Copy .env.example to a private .env only if one does not already exist. Set GROQ_API_KEY, GROQ_MODEL and
GROQ_VISION_MODEL. For Streamlit hosting, set the same variables as private top-level secrets.
Use Python 3.12, requirements.txt and app.py. Never commit keys. Restart after changing environment variables.

Turn on **AI planning, photos & worksheets**. The app sends the grade, settings, inventory, prices and catalog
information to Groq. Identify materials sends a resized photo only on request. Avoid faces or private information.
Confirm estimates manually. Use mL for water. Try the same demo with the --live option after configuring Groq.

## How planning works

The LangGraph workflow in core/workflow.py is shared by app.py and demo_engine.py.
core/bridge.py converts the teacher form to the agent schema and scales catalog quantities by the number of groups.
Python checks inventory, confirmed purchases, budget, time, grade and restrictions. It prioritizes the lowest
additional cost. A blank rate means unavailable, zero means explicitly free. Water cannot be purchased.

Live selection is constrained to eligible catalog IDs. Safety and science agents check the selected
catalog activity. A revision can try one alternative. Rejection or a failed required review blocks export.
If only the worksheet call fails, the catalog questions are shown. Local mode uses the same catalog
and Python rules with no model calls. Procedures always come from the catalog. Neither mode certifies safety.

Reviewed summaries stay in the session. Optional server copies use SQLite, retain up to five reviewed plans
per session and exclude photos. Download a JSON copy before closing the session. Clear history removes the
current session's saved copies. Server storage may be temporary. No student data is needed.

## Six owners
1. Saqlain starts the shared schemas, loader and project structure. Connect LangGraph, demo and integration tests.
2. Frontend implements app.py and ui/.
3. Backend implements backend/, database/ and backend tests.
4. AI implements agents/llm.py, agents/ and AI tests.
5. Design supplies assets/lwl/ and .streamlit/config.toml.
6. Research supplies data/experiments.json and docs/.

## Limits

Four sample activities cover three topics. Teachers verify sources, materials, actual prices and classroom suitability.
Automated tests use simulated Groq responses. A real account and network are needed to check quotas and image accuracy.
