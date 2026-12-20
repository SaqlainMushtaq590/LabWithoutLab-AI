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

Turn on **AI planning, photos & worksheets**. Groq receives relevant class settings, inventory, prices and
lesson details. **Identify materials** sends a resized image. Keep faces and private information out of the frame.
Each scan, draft and review uses API quota. Access, charges and limits depend on the configured account.

## Design an experiment from a photo

1. Photograph a notebook and two pencils of different lengths. Use a JPG or PNG under 5 MB.
2. Choose **Identify materials**. This opens **AI design**, replaces the example inventory and clears prices.
   Check the counts and remove incorrect entries. Enter any water volume manually in mL. Items under
   **Unconfirmed or unsupported** are excluded unless you enter an appropriate supported material yourself.
3. Select **Teacher demonstration** for one shared set. Groups of up to five need one set per group.
   Select **Measurement and length** from the topics below the inventory. Choose a grade, time and budget.
4. Confirm quantities and prices, then select **Generate experiment**. See the plan, student worksheet and
   planning log. **Replan** requests another design. A teacher must review the experiment and answer key
   before unlocking exports. Never teach from an unverified draft.

You can also select **AI design** and type counts without uploading an image. Remove a failed upload
to plan manually. A failed AI request never substitutes an example lesson. To rehearse offline,
turn off the AI toggle and use the catalog. Select **Reset** to load example counts if needed.

## How planning works

The catalog workflow in core/workflow.py is shared by app.py and demo_engine.py.
core/bridge.py converts the teacher form to the agent schema and scales catalog quantities by the number of groups.
Python checks inventory, confirmed purchases, budget, time, grade and restrictions. It prioritizes the lowest
additional cost. A blank rate means unavailable, zero means explicitly free. Water cannot be purchased.

Live selection is constrained to eligible catalog IDs. Safety and science agents check the selected
catalog activity. A revision can try one alternative. Rejection or a failed required review blocks export.
If only the worksheet call fails, the catalog questions are shown. Local mode uses the same catalog
and Python rules with no model calls.

In **AI design**, core/materials.py filters suggested topics against positive counts and restrictions.
The LangGraph workflow in core/design.py asks for a new experiment, variables, steps and questions.
Python checks the declared materials, quantities, restrictions, time and costs. Separate AI calls review
safety and science. A correctable problem can trigger one revision. A safety veto, failed review call or
unresolved issue blocks the draft. These checks can miss mistakes and do not certify safety.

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

The catalog contains four example activities across three topics. AI design currently supports 37 material
types and 14 topics. A suggested topic may still lack enough sets for a group activity. Teachers verify
the actual materials, estimates, equipment, class conditions, science and safety before use.
Automated tests use simulated Groq responses. A real account and network are needed to check quotas and image accuracy.
