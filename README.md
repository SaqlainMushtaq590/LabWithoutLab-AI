# LabWithoutLab AI — Agentic Six

**No Lab. No Limits.** A controlled EdTech hackathon MVP for practical science planning using existing classroom materials, a constrained catalog and coordinated AI decisions.

## Start on Windows (existing project)
1. Extract the ZIP contents directly into your existing `LabWithoutLab-AI` folder, alongside the working `.env` and `.venv`. Do not delete the original API test scripts or overwrite your private .env.
2. Open the folder in VS Code. In its PowerShell terminal run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The browser opens the local app. Only use the existing free Groq account. Ensure your private .env has GROQ_API_KEY, GROQ_MODEL=openai/gpt-oss-120b, and GROQ_VISION_MODEL=qwen/qwen3.8-27b. Never commit .env or share keys.

Run the live engine separately with:
```powershell
.\.venv\Scripts\python.exe demo_engine.py
```

## Demo
1. Use Grade 7, Air pressure, 30 students, PKR 200, 40 minutes.
2. Check the sample quantities. Confirm inventory and Generate experiment.
3. In the result check Actual agent log, plan, and worksheet.
4. If the chosen plan uses balloons, set Available balloons to zero. If it uses cups, set Available cups to zero. Leave unit prices blank. Keep other materials available and confirm the edited inventory.
5. Click Replan using updated resources. Previous plan fails resource validation; the bounded graph requests a suitable alternative and validates it.
6. If preferred, upload a materials-only photo and identify objects. Apply estimates to the inventory, correct the quantities and manually enter water volume. Applying an estimate resets the inventory to detected objects; manually add other available materials.
7. Review every detail before using the generated worksheet or activity. PDF and JSON exports retain whether the teacher checked their review box.

## Architecture
- **Streamlit**: form, photo upload, material confirmation, results, real agent logs and exports.
- **Groq**: planning choice from a fixed catalog, conceptual assessment generation, and optional image recognition.
- **LangGraph**: bounded plan → validate → (replan or assessment) state graph.
- **Python/Pydantic**: topic, grade, time, inventory, confirmed price, budget and explicit material restriction checks.
- **JSON catalog**: 4 teaching activities across 3 topics. Source references distinguish direct adaptations from related science concepts. All classroom activities need qualified teacher review.
- **ReportLab**: English PDF export.

The catalog does not allow arbitrary AI-generated hazardous procedures or new physical materials. The science explanation/procedure comes from the local catalog, not a fabricated citation. Planning and assessment agents use actual API calls. The API is not used to do arithmetic; Python computes costs.

## Limitations
- Prototype uses a catalog rather than unrestricted experiment generation; three selected topics only. No comprehensive curriculum alignment, independent teacher validation or safety certification.
- Inventory is confirmed by the teacher. Image recognition is an estimate, not proof of quantities/condition. Water volume is always manual. Water cannot be purchased in this version; enter available water in mL.
- Price estimates use manually confirmed prices only; unknown prices make shortages infeasible.
- A previous candidate is rechecked, then at most one replanning attempt is made. Free-tier limits may interrupt calls. A prewritten assessment fallback is clearly labelled if AI assessment fails. No silent fake live API output.
- English worksheets and PDF only; session-memory history, no permanent accounts/database, no Urdu translation yet. Browser access is local until deployment.
- Automated material restriction checks cover latex, water and magnets. They cannot assess all real classroom hazards. Teacher review is a self-confirmation, not certification.
- If the app is publicly deployed, protect the API secret and consider rate limits or access control to prevent abuse. Use Streamlit Community Cloud secrets (root-level keys) rather than uploading .env.

## Testing
Unit tests use a fake AI client to test selection, automatic replanning, rejection, budget, restrictions, and PDF generation. The user's actual API access is not embedded in the package: test live on the laptop with the existing .env.

## License and provenance
Original prototype code for the team. Science references are linked inside each catalog record; activities are short adaptations or concept demonstrations. No third-party images or copied textbook passages are bundled.
