from base64 import b64encode
import pandas as pd
import json
import streamlit as st

from core.schemas import TeacherRequest, MATERIALS, TOPICS
from core.catalog import CATALOG
from core.llm import AIService
from core.workflow import run_workflow
from agents.vision_agent import recognize_materials
from tools.pdf_export import make_pdf

from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets" / "lwl"
st.set_page_config(page_title="LabWithoutLab AI | Experiment planner", page_icon=str(ASSETS / "logo.png"), layout="wide")
st.html(ASSETS / "theme.css")


def clear_confirmation():
    st.session_state["confirmed"] = False
    st.session_state.pop("teacher_reviewed", None)


def clear_detection():
    for key in ("detected", "vision_notes", "vision_error"):
        st.session_state.pop(key, None)


def use_inventory(items, source):
    st.session_state.inventory = {name: items.get(name, 0) for name in MATERIALS}
    st.session_state.inventory_version += 1
    st.session_state.inventory_source = source
    clear_confirmation()


def notice(lead, body):
    # Fixed copy only. Generated content is rendered separately as plain text.
    st.html(f'<div class="lwl-notice"><p><strong>{lead}</strong> {body}</p></div>')


defaults = {"plastic_bottles":6, "balloons":6, "cups":6, "bowls":6,
            "water_ml":3000, "paper_towels":6, "wood_blocks":0,
            "stones":0, "magnets":0, "paper_clips":0, "pencils":0}
if "inventory" not in st.session_state:
    st.session_state.inventory = defaults.copy()
    st.session_state.inventory_version = 0

with st.sidebar:
    with st.container(key="brand",horizontal=True,horizontal_alignment="center"):
        st.image(str(ASSETS/"logo.png"), width=225)
    with st.container(key="class_title"):
        st.header(":material/tune: Classroom settings",anchor=False)
    topic = st.selectbox("Science topic", TOPICS)
    grade = st.selectbox("Grade", list(range(5,11)), index=2)
    students = st.number_input("Students", 1, 120, 30, step=1)
    duration = st.number_input("Class time (minutes)", 10, 120, 40, step=5)
    budget = st.number_input("Additional budget (PKR)", 0, 100000, 200, step=50)
    restrictions = st.multiselect("Materials to avoid", ["latex","water","magnets"],
        format_func=lambda x: {"latex":"Latex balloons","water":"Water activities","magnets":"Magnets"}[x],
        placeholder="Select restrictions")
    with st.popover("Teacher guide", icon=":material/help_outline:", width="stretch"):
        st.markdown("**Planning a class**")
        st.write("Choose a topic and enter quantities for the whole class. Students work in groups of up to five.")
        st.write("Add a unit price only if you can buy extra items. Leave prices blank for items you cannot buy. Always enter available water in mL.")
        st.write("If your supplies change, update the table and confirm the new quantities. Select Replan to check the previous activity and look for an alternative.")
        st.write("This version has four activities across three topics. Worksheets are in English.")
        st.warning("Supervise all activities. Review scientific accuracy and safety before starting.")

mobile_logo = b64encode((ASSETS / "logo.png").read_bytes()).decode("ascii")
curves = "".join(f'<i style="--spin:{a}deg"></i>' for a in range(-20, 26, 5))
st.html(f"""
<div class="lwl-mobile"><img alt="LabWithoutLab AI" src="data:image/png;base64,{mobile_logo}"/></div>
<div class="lwl-banner">
    <div class="plot" aria-hidden="true"><div class="wave">{curves}</div></div>
    <h1>Experiment planner<span>.</span></h1>
    <p>Build a science lesson around the materials you have.</p>
    <div class="lwl-tip">Open the sidebar to change grade, topic or budget.</div>
</div>
""")

with st.container(key="input_row"):
    left, right = st.columns([.38, .62], gap="small")
    with left, st.container(key="photo_panel",border=True):
        st.header(":material/photo_camera: Material photo",anchor=False)
        st.html('<p class="lwl-help">Upload a photo to estimate quantities, or enter them in the table.</p>')
        photo = st.file_uploader("Upload a photo of classroom materials", type=["jpg","jpeg","png"], key="photo",
                                 label_visibility="collapsed",on_change=clear_detection)
        if photo is not None:
            st.image(photo, width=200)
        if st.button("Identify materials", icon=":material/document_scanner:", disabled=photo is None, width="stretch"):
            clear_detection()
            try:
                with st.spinner("Identifying materials..."):
                    detected, notes = recognize_materials(AIService(), photo.getvalue())
                st.session_state["detected"] = detected
                st.session_state["vision_notes"] = notes
            except Exception as exc:
                st.session_state.vision_error = type(exc).__name__
        if st.session_state.get("vision_error"):
            st.error(f"Image recognition failed ({st.session_state.vision_error}). Enter quantities manually.")
        if "detected" in st.session_state:
            if st.session_state.detected:
                st.write("**Estimated quantities**")
                st.dataframe(pd.DataFrame([
                    {"Material": MATERIALS[k], "Count":v}
                    for k,v in st.session_state.detected.items() if k in MATERIALS
                ]), hide_index=True,width="stretch")
                st.caption("Applying replaces the table and clears prices. Check the counts and add water manually.")
                if st.button("Use estimates in inventory",width="stretch"):
                    use_inventory(st.session_state.detected, "photo")
            else:
                st.info("No matching catalog materials detected.")
            if st.session_state.get("vision_notes"):
                st.text(st.session_state.vision_notes)
        with st.container(key="privacy"):
            st.html('<p class="lwl-help">Photos go to Groq for recognition. Keep faces and private information out of the frame.</p>')
    with right, st.container(key="stock_panel",border=True):
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center", key="stock_header"):
            st.header(":material/inventory_2: Material inventory", anchor=False)
            if st.button("Reset",icon=":material/restart_alt:",type="tertiary",help="Restore example quantities and clear unit prices"):
                use_inventory(defaults, "sample")
        if st.session_state.get("inventory_source") == "photo":
            st.html('<p class="lwl-help">Check the estimates and enter the water volume in mL.</p>')
        else:
            st.html('<p class="lwl-help">Edit sample quantities for your class. Add unit prices only for items you can buy.</p>')
        rows = [
            {"id":k, "Material":label, "Available":st.session_state.inventory.get(k,0), "Unit price (PKR)":None}
            for k,label in MATERIALS.items()
        ]
        inventory_frame = pd.DataFrame(rows)
        inventory_frame["Unit price (PKR)"] = inventory_frame["Unit price (PKR)"].astype(float)

        edited = st.data_editor(
            inventory_frame, hide_index=True, width="stretch", num_rows="fixed", height=376, row_height=31,placeholder="–",
            key=f"inventory_editor_{st.session_state.inventory_version}", on_change=clear_confirmation,
            disabled=["id","Material"], column_config={
              "id":None,
              "Material":st.column_config.TextColumn(width="stretch"),
              "Available":st.column_config.NumberColumn("Available",width=87,min_value=0,max_value=100000,step=1,required=True),
              "Unit price (PKR)":st.column_config.NumberColumn("PKR / unit",width=100,
                  min_value=0,max_value=100000,step=0.5,
                  help="Optional confirmed additional purchase price per item. Leave blank if unavailable. Water cannot be purchased in the prototype.")
            }
        )

materials = {str(row.id): int(row.Available) if pd.notna(row.Available) else 0 for row in edited.itertuples()}
prices = {}
for _, row in edited.iterrows():
    if pd.notna(row["Unit price (PKR)"]) and row["id"] != "water_ml":
        prices[row["id"]] = str(row["Unit price (PKR)"])
request = TeacherRequest(grade=grade,topic=topic,students=students,duration=duration,
                         budget=budget,materials=materials,prices=prices,restrictions=restrictions)

old = st.session_state.get("result", {})
previous = old.get("candidate","") if old.get("validation",{}).get("feasible") else ""
replan = False
with st.container(key="approval", border=True, horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    confirmed = st.checkbox("I confirm the quantities and prices.", key="confirmed")
    with st.container(horizontal=True, width="content", horizontal_alignment="right",vertical_alignment="center", key="run_controls"):
        if previous:
            replan = st.button("Replan", icon=":material/autorenew:", help="Replan using updated resources", disabled=not confirmed)
        generate = st.button("Generate experiment", icon=":material/arrow_forward:", icon_position="right",
                             type="primary", disabled=not confirmed)
notice("Teacher supervision required.", "Review the plan and equipment before class. Automated checks cannot certify safety.")
if generate or replan:
    st.session_state.pop("teacher_reviewed", None)
    st.session_state.pop("result", None)
    try:
        with st.spinner("Running planning, constraint checks and assessment agents..."):
            st.session_state.result = run_workflow(AIService(),request,previous if replan else "")
    except Exception as exc:
        st.error(f"Workflow could not start ({type(exc).__name__}). Check .env and API connectivity.")

result = st.session_state.get("result")
if result:
    valid = result["validation"]
    stale = result["request"] != request.model_dump(mode="json")
    if stale:
        st.warning("Inputs have changed. Replan before reviewing or exporting this result.")
    if not valid["feasible"]:
        st.error("No feasible experiment could be selected.")
        for issue in valid["issues"]:
            st.write("•", issue)
        if result.get("error"):
            st.info("AI request failed. Check API connectivity or free-tier limits.")
        with st.expander("Actual workflow log", expanded=True):
            for event in result["trace"]:
                st.text(event)
    else:
        template = CATALOG[result["candidate"]]
        with st.container(key="results",border=True):
            st.header(template["title"],anchor=False)
            if not stale:
                st.success("Classroom constraints met. Check the procedure and safety notes before use.",icon=":material/check_circle:")
            m1,m2,m3,m4 = st.columns(4)
            m1.metric("Groups", valid["groups"])
            m2.metric("Planned time", f"{template['minutes']} min")
            m3.metric("Additional cost", f"PKR {valid['cost']:,.2f}")
            m4.metric("Planning attempts", result["attempts"])
            plan_tab, worksheet_tab, trace_tab = st.tabs(["Experiment plan","Student worksheet","Agent log"])
            with plan_tab:
                st.markdown("#### Learning objectives")
                for text in template["objectives"]:
                    st.write("•",text)
                st.dataframe(pd.DataFrame(valid["materials"]),hide_index=True,width="stretch")
                if any(row["To acquire"] for row in valid["materials"]):
                    st.info("Purchase estimates are based on your supplied prices; obtain the missing items and confirm actual cost before the activity.")
                st.markdown("#### Classroom activity")
                for i,step in enumerate(template["procedure"],1):
                    st.write(f"{i}. {step}")
                st.markdown("#### Scientific explanation")
                st.write(template["science"])
                st.markdown("#### Expected observation")
                st.write(template["observation"])
                st.markdown("#### Safety precautions")
                for precaution in template["precautions"]:
                    st.write("•",precaution)
                st.markdown("Reference: ["+template["source_name"]+"]("+template["source_url"]+")")
            with worksheet_tab:
                st.caption(result["assessment_source"])
                for i,q in enumerate(result["questions"],1):
                    st.text(f"{i}. {q['question']}")
                with st.expander("Teacher answer key"):
                    for i,q in enumerate(result["questions"],1):
                        st.text(f"{i}. {q['answer']}")
            with trace_tab, st.container(key="activity"):
                for event in result["trace"]:
                    st.text(event)
        if not stale and confirmed:
            with st.container(key="review",border=True):
                st.header("Review & export",anchor=False)
                reviewed = st.checkbox("I reviewed the procedure, equipment, scientific content, worksheet and safety precautions.",key="teacher_reviewed")
                if not reviewed:
                    st.html('<p class="lwl-help">Until you confirm your review, the PDF will be marked as a draft.</p>')
                with st.container(horizontal=True):
                    st.download_button("Download PDF plan", make_pdf(result,reviewed),
                                    file_name="LabWithoutLab_Experiment.pdf",mime="application/pdf",
                                    icon=":material/picture_as_pdf:",type="primary")
                    st.download_button("Download JSON",json.dumps(
                        {**result,"teacher_self_review":reviewed},indent=2,ensure_ascii=False),
                        file_name="LabWithoutLab_Experiment.json",mime="application/json",icon=":material/data_object:")
