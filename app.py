"""LabWithoutLab AI • Streamlit entry point. Run from the repository root."""
from base64 import b64encode
import json
import os
from pathlib import Path

from dotenv import load_dotenv
import pandas as pd
import streamlit as st

from core.catalog import CATALOG
from core.materials import suggestions
from core.design import DesignSession
from core import friction_example
from core.schemas import MATERIALS, TOPICS
from ui.inventory import (identify_photo, inventory_table, make_request, prepare_photo,
                          read_table, sample_for)
from ui.planner import plan_class
from ui.printout import make_pdf

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets" / "lwl"
LOGO = ASSETS / "logo.png"
load_dotenv(ROOT / ".env", override=False)
HAS_KEY = bool(os.getenv("GROQ_API_KEY", "").strip())
st.set_page_config(page_title="LabWithoutLab AI | Experiment planner",
                   page_icon=str(LOGO) if LOGO.is_file() else ":material/science:", layout="wide")
if (ASSETS / "theme.css").is_file():
    st.html(ASSETS / "theme.css")
else:
    st.html(ROOT / "ui" / "preview.css")

state = st.session_state


def clear_confirmation():
    state.pop("design_session", None)
    state.confirmed = False
    state.teacher_reviewed = False


def clear_detection():
    for key in ("detection", "vision_error"):
        state.pop(key, None)


def change_mode():
    state.pop("result", None)
    state.pop("photo_pending", None)
    state.pop("design_topic", None)
    state.method = "Catalog"
    clear_confirmation()
    clear_detection()


def use_inventory(items, source):
    state.inventory = {key: items.get(key, 0) for key in MATERIALS}
    state.inventory_version = state.get("inventory_version", 0) + 1
    state.inventory_source = source
    state.inventory_ordered = source == "photo"
    clear_confirmation()


def change_method():
    state.pop("result", None)
    clear_confirmation()
    if state.method == "AI design" and state.get("inventory_source") == "sample":
        use_inventory({}, "manual")


def new_photo():
    clear_detection()
    state.pop("result", None)
    state.pop("design_topic", None)
    state.photo_pending = state.get("photo") is not None
    if state.get("inventory_source") == "sample" or state.get("inventory_ordered"):
        use_inventory({}, "manual")
    clear_confirmation()


def clear_stock():
    state.pop("result", None)
    state.pop("design_topic", None)
    use_inventory({}, "manual")


def apply_scan(scan):
    counts, other, notes, recommended = scan
    state.method = "AI design"
    state.photo_pending = False
    state.pop("result", None)
    state.pop("design_topic", None)
    state.detection = scan
    use_inventory(counts, "photo")


if "new_scan" in state:
    apply_scan(state.pop("new_scan"))


def change_class():
    if state.get("inventory_source") == "sample" and not state.get("photo_pending"):
        use_inventory(sample_for(state.topic, state.students), "sample")
    clear_confirmation()


def mark_edited():
    state.inventory_source = "manual"
    clear_confirmation()


def help_text(text):
    # Only static interface text. Photos and model output never go into HTML.
    st.html(f'<p class="lwl-help">{text}</p>')


def brand():
    return '<div class="lwl-wordmark"><b>Lab</b>Without<b>Lab</b><sup>AI</sup></div>'


def show_photo():
    st.header(":material/photo_camera: Material photo", anchor=False)
    help_text("Use a clear photo of the supplies only. You can also enter counts by hand.")
    upload = st.file_uploader("Classroom materials", type=["jpg", "jpeg", "png"], key="photo",
                              label_visibility="collapsed", max_upload_size=5, on_change=new_photo)
    jpeg = None
    if upload is not None:
        try:
            jpeg = prepare_photo(upload.getvalue())
            st.image(jpeg, width=190)
        except Exception:
            st.warning("Choose a valid JPG or PNG up to 5 MB and 20 megapixels.")
    if jpeg and state.get("photo_pending"):
        st.caption("Identifying replaces the table and clears prices. Check the new counts before planning.")
    if st.button("Identify materials", icon=":material/document_scanner:", width="stretch",
                 disabled=jpeg is None):
        # A failed second scan must never leave an earlier lesson ready for export.
        new_photo()
        with st.spinner("Identifying materials…"):
            try:
                scan = identify_photo(jpeg)
            except Exception:
                state.vision_error = True
            else:
                state.new_scan = scan
                state.pop("vision_error", None)
                st.rerun()
    if state.get("vision_error"):
        st.warning("Could not read the photo. Retry or remove the image to enter items manually.")
    if "detection" in state:
        counts, other, notes, _ = state.detection
        if counts and state.inventory_source == "photo":
            st.success(f"Inventory updated with {len(counts)} material types. Check the table.")
        elif not counts:
            st.info("No supported counts were clear. Enter quantities in the table to continue.")
        if counts or other or notes:
            with st.expander("Photo details", expanded=False):
                if counts:
                    st.markdown("**Original estimates**")
                    for key, count in counts.items():
                        st.text(f"{MATERIALS[key]} · {count}")
                if other:
                    st.markdown("**Unconfirmed or unsupported**")
                    for line in other:
                        st.text(line)
                if notes:
                    st.text(notes)
    with st.container(key="privacy"):
        help_text("Identify sends the photo to Groq. Keep faces and personal information out of the frame.")


with st.sidebar:
    with st.container(key="brand", horizontal=True, horizontal_alignment="center"):
        if LOGO.is_file():
            st.image(str(LOGO), width=225)
        else:
            st.html(brand())
    with st.container(key="class_title"):
        st.header(":material/tune: Classroom settings", anchor=False)
    live = st.toggle("AI planning, photos & worksheets", key="live", disabled=not HAS_KEY,
                     value=False, on_change=change_mode) and HAS_KEY
    if live:
        st.radio("Lesson source", ["Catalog", "AI design"], key="method",
                 horizontal=True, on_change=change_method)
    dynamic = bool(live and state.get("method") == "AI design")
    arrangement = None
    if dynamic:
        st.caption("Choose a suggested topic below the inventory.")
        arrangement = st.selectbox("Class format", ["demo", "groups"], key="arrangement",
                                   format_func=lambda k: "Teacher demonstration" if k == "demo" else "Groups of up to five",
                                   on_change=clear_confirmation)
        topic = None
    else:
        topic = st.selectbox("Science topic", TOPICS, key="topic", on_change=change_class)
    grade = st.selectbox("Grade", list(range(5, 11)), index=2, key="grade", on_change=clear_confirmation)
    students = st.number_input("Students", 1, 120, 30, step=1, key="students", on_change=change_class)
    duration = st.number_input("Class time (minutes)", 10, 120, 40, step=5, on_change=clear_confirmation)
    budget = st.number_input("Additional budget (PKR)", 0, 100000, 200, step=50, on_change=clear_confirmation)
    restrictions = st.multiselect("Materials to avoid", ["latex", "water", "magnets"],
        format_func=lambda key: {"latex": "Latex balloons", "water": "Water activities",
                                 "magnets": "Magnets"}[key],
        placeholder="Select restrictions", on_change=clear_confirmation)
    with st.popover("Teacher guide", icon=":material/help_outline:", width="stretch"):
        st.markdown("**Planning a class**")
        st.write("Catalog uses example counts until you edit them. AI design starts with real supplies. Identify materials replaces the table. Enter totals for the whole class, including water in mL.")
        st.write("Use a blank price if you cannot obtain more. A price of 0 means extra units are free. Water must be on hand.")
        st.write("AI design creates a new investigation. One demonstration uses one set of supplies. A group activity needs one set per group. Replan requests a different design.")
        st.write("A new photo removes the previous result. A failed scan never supplies example stock. Verify estimates, restrictions, equipment and the science before teaching.")
        if not HAS_KEY:
            st.caption("To enable AI, set GROQ_API_KEY privately on the server and restart Streamlit. Manual planning needs no key.")
        st.warning("A teacher must review all materials and supervise the class.")
    if state.get("history"):
        with st.expander("Saved in this session"):
            for entry in state.history:
                st.write(entry)
            if st.button("Clear history"):
                if state.get("history_id"):
                    from database.history import clear
                    try:
                        clear(state.history_id)
                    except Exception:
                        st.warning("Server copies could not be removed. Try again later.")
                        st.stop()
                state.history = []
                st.rerun()

    if state.get("history_id"):
        with st.expander("Server copies for this session"):
            from database.history import recent
            try:
                for row in recent(state.history_id):
                    st.download_button("Download " + row["summary"], row["payload"],
                                       file_name=f"lesson-{row['id']}.json", mime="application/json",
                                       key=f"history_{row['id']}", on_click="ignore")
            except Exception:
                st.warning("Server history is unavailable. You can still plan a lesson.")

if "inventory" not in state:
    if dynamic:
        use_inventory({}, "manual")
    else:
        use_inventory(sample_for(topic, students), "sample")

mobile = brand()
if LOGO.is_file():
    encoded = b64encode(LOGO.read_bytes()).decode("ascii")
    mobile = f'<img alt="LabWithoutLab AI" src="data:image/png;base64,{encoded}"/>'
curves = "".join(f'<i style="--spin:{a}deg"></i>' for a in range(-20, 26, 5))
st.html(f"""
<div class="lwl-mobile">{mobile}</div>
<div class="lwl-banner">
    <div class="plot" aria-hidden="true"><div class="wave">{curves}</div></div>
    <h1>Experiment planner<span>.</span></h1>
    <p>Build a science lesson around the materials you have.</p>
    <div class="lwl-tip">Open the sidebar to change grade, topic or budget.</div>
</div>
""")
if not CATALOG and not dynamic:
    st.error("The science catalog is missing. Check data/experiments.json in the project.")
    st.stop()

with st.container(key="input_row"):
    left, right = st.columns([.37, .63], gap="small")
    with left, st.container(key="photo_panel", border=True):
        if live:
            show_photo()
            help_text("Generate and Replan send class settings and confirmed supply details to Groq.")
        else:
            groups = (students + 4) // 5
            st.header(":material/groups: Your class", anchor=False)
            help_text(f"Grade {grade} &nbsp; / &nbsp; General Science")
            st.subheader(topic, anchor=False)
            with st.container(key="summary"):
                st.metric("Groups of up to five", f"{groups} {'group' if groups == 1 else 'groups'}")
                help_text(f"{students} students &nbsp; · &nbsp; {duration} min &nbsp; · &nbsp; PKR {budget:,}")
            st.markdown("**Plan with your own supplies**")
            help_text("Enter totals for the whole class. Leave prices blank unless you can get extra items. Enter water in mL.")
            with st.container(key="privacy"):
                with st.expander("Use a photo", icon=":material/photo_camera:"):
                    if HAS_KEY:
                        st.write("Turn on AI planning, photos & worksheets in the sidebar to identify materials with Groq.")
                    else:
                        st.write("Photo recognition needs a private Groq key on the server. You can plan with manual counts now.")
                help_text("Local mode · No AI requests.")
    with right, st.container(key="stock_panel", border=True):
        with st.container(horizontal=True, horizontal_alignment="distribute",
                          vertical_alignment="center", key="stock_header"):
            st.header(":material/inventory_2: Material inventory", anchor=False)
            with st.container(horizontal=True, width="content"):
                st.button("Clear", key="clear", type="tertiary", help="Set all counts to zero and clear prices",
                          on_click=clear_stock)
                if "detection" in state:
                    st.button("Restore photo", key="restore", type="tertiary",
                              on_click=use_inventory, args=(state.detection[0], "photo"))
                elif not dynamic and not state.get("photo_pending"):
                    st.button("Reset", key="reset", type="tertiary", help="Restore example counts for this class and clear prices",
                              on_click=use_inventory, args=(sample_for(topic, students), "sample"))
        if state.inventory_source == "sample":
            help_text("These are example quantities. Select a count or unit price to edit it.")
        elif state.inventory_source == "photo":
            help_text("Photo estimates · Check type and count. Enter any water volume manually in mL.")
        else:
            help_text("Enter total quantities. A blank price means you cannot buy more.")
        edited = st.data_editor(
            inventory_table(state.inventory, prioritize=state.get("inventory_ordered", False)), hide_index=True, width="stretch", num_rows="fixed",
            height=376, row_height=31, placeholder="–", key=f"inventory_editor_{state.inventory_version}",
            on_change=mark_edited, disabled=["id", "Material"], column_config={
                "id": None,
                "Material": st.column_config.TextColumn(width=148, help="Use clean, undamaged classroom materials. Check the detailed requirements in the plan."),
                "Available": st.column_config.NumberColumn("Qty", width=60, min_value=0,
                                                           max_value=100000, step=1, required=True),
                "Unit price (PKR)": st.column_config.NumberColumn(
                    "PKR/unit", width=87, min_value=0, max_value=100000, step=0.01,
                    help="Optional price for each extra item. Zero means free. Water cannot be purchased.")
            })
        if dynamic:
            help_text("Add missing items by entering a quantity. A blank price means no extra units can be bought.")
        if pd.notna(edited.loc[edited.id == "water_ml", "Unit price (PKR)"]).any():
            st.caption("The water price is ignored. Only water already available is counted.")

if state.get("photo_pending") and live:
    st.info("Select Identify materials to use this photo, or remove the photo to plan manually.")
    st.stop()

if dynamic:
    try:
        counts, rates = read_table(edited)
    except ValueError:
        st.error("Check the quantities in the table.")
        st.stop()
    ranked = state.detection[3] if state.get("detection") else []
    choices = suggestions(counts, restrictions, ranked)
    with st.container(key="design_topics", border=True):
        st.header(":material/experiment: Design from your materials", anchor=False)
        if not choices:
            st.info("No topic fits these counts yet. Add supported supplies, such as a pencil and a notebook, or check your restrictions.")
            st.stop()
        if state.get("design_topic") not in choices:
            state.design_topic = next(iter(choices))
            clear_confirmation()
        topic_col, kit_col = st.columns([0.48, 0.52], vertical_alignment="center")
        with topic_col:
            topic = st.selectbox("Suggested science topics", list(choices), key="design_topic",
                                 on_change=clear_confirmation)
        with kit_col:
            st.markdown("**Possible materials**")
            st.text(" · ".join(MATERIALS[k] for k in choices[topic]))
        if arrangement == "demo":
            st.caption(f"Teacher demonstration · 1 shared set for {students} students. AI will draft a new investigation.")
        else:
            n = (students+4)//5
            st.caption(f"{n} groups of up to five · {n} sets needed. Choose Teacher demonstration for a single shared set.")
        if counts.get("lamps"):
            st.warning("The inventory includes a desk lamp. Set its quantity to 0 unless a teacher confirms it is a fixed, cool LED light.")
        if counts.get("magnets"):
            st.caption("Confirm all magnets are large, intact classroom magnets. Remove any other magnets.")
        if counts.get("cups") or counts.get("paper_cups"):
            st.caption("Check the cup material. An opaque paper cup cannot stand in for a clear plastic cup.")

try:
    request = make_request(edited, grade, topic, students, duration, budget, restrictions, arrangement)
except ValueError:
    st.error("Check the table. Use whole counts from 0 to 100,000 and non-negative prices.")
    st.stop()

old = state.get("result", {})
paused = dynamic and "design_session" in state and state.design_session.matches(request)
previous = old.get("candidate", "") if old.get("request", {}).get("topic") == topic else ""
if dynamic:
    previous = old.get("experiment", {}).get("title", "") if old.get("mode") == "AI design" else ""
with st.container(key="approval", border=True, horizontal=True,
                  horizontal_alignment="distribute", vertical_alignment="center"):
    confirmed = st.checkbox("I confirm the quantities and prices.", key="confirmed")
    with st.container(horizontal=True, width="content", horizontal_alignment="right",
                      vertical_alignment="center", key="run_controls"):
        replan = previous and st.button("Replan", icon=":material/autorenew:", disabled=not confirmed,
                                      help="Request another design using current supplies" if dynamic else "Check the previous activity with the current resources")
        generate = st.button("Resume plan" if paused else "Generate experiment", icon=":material/arrow_forward:", icon_position="right",
                             type="primary", disabled=not confirmed)
st.html('<div class="lwl-notice"><p><strong>Teacher supervision required.</strong> Review the equipment, steps and safety precautions before class.</p></div>')

if generate or replan:
    state.teacher_reviewed = False
    with st.spinner("Resuming the interrupted step…" if paused else "Checking materials and preparing the worksheet…"):
        state.pop("result", None)
        if dynamic:
            if not paused:
                state.design_session = DesignSession()
            state.result = state.design_session.run(request, previous if replan else "")
        else:
            state.result = plan_class(request, previous if replan else "", live=live)
    # Refresh the Replan control, which depends on the new result.
    st.rerun()

result = state.get("result")
if not result:
    st.stop()
if result["request"] != request.model_dump(mode="json") or not confirmed:
    st.warning("Your inputs changed. Confirm the quantities and plan again to see current results.")
    st.stop()
valid = result["validation"]
if not valid["feasible"]:
    if paused:
        st.warning(valid["issues"][0])
        wait = state.design_session.remaining()
        if wait:
            minutes, seconds = divmod(wait, 60)
            duration_text = f"{minutes} min {seconds} sec" if minutes else f"{seconds} sec"
            st.write(f"Wait {duration_text}, then select **Resume plan**. Selecting it early only checks the timer.")
        else:
            st.write("Select **Resume plan** to retry the interrupted step.")
        st.caption("Keep this tab open. Changing the photo, class or materials discards progress. All checks must pass before review.")
    else:
        st.error("No plan is ready for review.")
        for issue in valid["issues"]:
            st.text("• " + issue)
    with st.expander("Planning log"):
        for event in result["trace"]:
            st.text(event)
    if dynamic and friction_example.available(request):
        st.write("**Local example · Will the pencil roll or slide?**")
        st.caption("A separate 12-minute teacher demonstration with one empty envelope and one short, blunt, round pencil. No AI call. Check both items before teaching.")
        if paused:
            st.caption("Opening this example discards the paused AI draft.")
        if st.button("Open local example", key="open_friction_example"):
            try:
                example = friction_example.build(request)
            except ValueError as exc:
                st.warning(str(exc))
            else:
                state.pop("design_session", None)
                state.teacher_reviewed = False
                state.result = example
                st.rerun()
    st.stop()

template = result.get("experiment") or CATALOG[result["candidate"]]
with st.container(key="results", border=True):
    st.header(template["title"], anchor=False)
    st.caption(result["mode"] + " · Teacher review required before class")
    if result["mode"] == friction_example.MODE:
        st.info("You opened a prewritten activity. No AI review was performed on this example.")
    if result.get("warning"):
        st.warning(result["warning"])
    if result["attempts"] > 1:
        st.info("The first activity did not fit. An alternative is ready. See Planning log for details.")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Shared set" if arrangement == "demo" else "Groups", valid["groups"])
    m2.metric("Activity time", f"{template['minutes']} min")
    m3.metric("Extra cost", f"PKR {valid['cost']:,.2f}")
    m4.metric("Drafts checked" if dynamic else "Activities checked", result["attempts"])
    plan_tab, worksheet_tab, trace_tab = st.tabs(["Experiment plan", "Student worksheet", "Planning log"])
    with plan_tab:
        if dynamic:
            st.markdown("#### Investigation question")
            st.text(template["inquiry"])
            for label, field in [("Change", "change"), ("Keep the same", "keep_same"), ("Observe", "observe")]:
                st.markdown("**" + label + "**")
                st.text(template[field])
        st.markdown("#### Learning objectives")
        for text in template["objectives"]:
            st.write("•", text)
        st.dataframe(pd.DataFrame(valid["materials"]), hide_index=True, width="stretch")
        if any(row["To acquire"] for row in valid["materials"]):
            st.warning("Acquire the missing items and verify the actual cost before class.")
        st.markdown("#### Safety precautions")
        for precaution in template["precautions"]:
            st.write("•", precaution)
        st.markdown("#### Classroom activity")
        for i, step in enumerate(template["procedure"], 1):
            st.write(f"{i}. {step}")
        st.markdown("#### Scientific explanation")
        st.write(template["science"])
        st.markdown("#### Expected observation")
        st.write(template["observation"])
        if template.get("source_url"):
            st.markdown("[" + template["source_name"] + "](" + template["source_url"] + ")")
        else:
            st.caption(template["source_name"])
    with worksheet_tab:
        st.caption(result["assessment_source"])
        st.markdown("**Before and after**")
        st.write("Predict what will happen. Record what you observe and explain any difference.")
        for i, q in enumerate(result["questions"], 1):
            st.text(f"{i}. {q['question']}")
        with st.expander("Teacher answer key"):
            for i, q in enumerate(result["questions"], 1):
                st.text(f"{i}. {q['answer']}")
    with trace_tab, st.container(key="activity"):
        for event in result["trace"]:
            st.text(event)

with st.container(key="review", border=True):
    st.header("Review & export", anchor=False)
    reviewed = st.checkbox("I reviewed the activity, equipment, scientific content, worksheet and safety precautions.",
                           key="teacher_reviewed")
    if not reviewed:
        if dynamic:
            st.info("Review this activity before downloading it or saving a copy.")
            st.stop()
        help_text("The PDF is marked as a draft until you confirm your review.")
    use_db = reviewed and st.checkbox(
        "Save a copy on this server when I select Save summary",
        help="Optional. Saves this plan and classroom settings in SQLite, without the photo. "
             "Only this session can list your copies. Server storage can be temporary.")
    with st.container(horizontal=True):
        try:
            pdf = make_pdf(result, reviewed)
        except Exception:
            st.warning("The PDF could not be prepared. You can still download the JSON.")
        else:
            st.download_button("Download PDF plan", pdf, file_name="LabWithoutLab_Experiment.pdf",
                               mime="application/pdf", on_click="ignore", icon=":material/picture_as_pdf:", type="primary")
        st.download_button("Download JSON", json.dumps(
            {**result, "experiment": {k: v for k, v in template.items() if k != "questions"},
             "teacher_self_review": reviewed}, indent=2, ensure_ascii=False),
            file_name="LabWithoutLab_Experiment.json", mime="application/json", on_click="ignore", icon=":material/data_object:")
        if reviewed and st.button("Save summary", help="Keep the last five summaries in this session"):
            entry = f"{template['title']} · Grade {grade} · {students} students · PKR {valid['cost']:,.2f}"
            if use_db:
                from database.history import save_plan
                from uuid import uuid4
                if not state.get("history_id"):
                    state.history_id = uuid4().hex
                try:
                    save_plan(state.history_id, entry, result, template, reviewed=reviewed)
                except Exception:
                    st.warning("Server storage unavailable. Your downloads still work. Uncheck server storage to save in this session only.")
                    st.stop()
            state.history = [entry] + [s for s in state.get("history", []) if s != entry][:4]
            st.rerun()
