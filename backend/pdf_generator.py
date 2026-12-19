from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Teacher approval note PRD ke mutabiq HAMESHA PDF me chhapta hai.
# Agar AI ne note nahi diya to ye default use hoga.
DEFAULT_APPROVAL_NOTE = (
    "MANDATORY: This AI-generated plan requires teacher review, approval, "
    "and active classroom supervision before execution."
)

# resources.py ke status ko PDF me insani zubaan me likhne ke liye.
STATUS_LABELS = {
    "sufficient": "Sufficient",
    "shortage": "Shortage",
    "missing": "Missing",
    "unit_mismatch": "Unit mismatch (check manually)",
}

# Team ke brand colors (team ke sample PDF se liye gaye).
NAVY = colors.HexColor("#0D2632")
TEAL = colors.HexColor("#017F7C")
ORANGE = colors.HexColor("#FB6802")
MUTED = colors.HexColor("#435F69")
BORDER = colors.HexColor("#C6DADB")
MIST = colors.HexColor("#EFF7F6")
DRAFT_COLOR = colors.HexColor("#954309")

# Page ki likhne wali chorai: A4 chorai minus dono taraf 2 cm margin,
# aur minus ReportLab frame ki andar ki padding (6 pt x 2), warna lines text se bahar nikalti hain.
CONTENT_WIDTH = A4[0] - 4 * cm - 12


# ---------------------------------------------------------------------------
# Chhote helpers
# ---------------------------------------------------------------------------

def _safe(text):
    """
    AI ke text me &, <, > ho sakte hain. ReportLab Paragraph ise XML samajh kar
    toot jata hai, isliye har text ko escape karte hain.
    """
    return escape(str(text))


def _num(value):
    """8.0 -> '8', 0.3 -> '0.3', None -> '-'."""
    if value is None:
        return "-"
    return f"{value:g}"


def _money(value):
    """1234.5 -> '1,234.50'."""
    return f"{value:,.2f}"


def _format_material(material):
    """
    required_materials abhi AI se list[str] aati hai ("6 clear bottles").
    Agar baad me structured dict aaye ({"name","quantity","unit"}) to wo bhi chal jayega.
    """
    if isinstance(material, dict):
        return f"{_num(material.get('quantity'))} {material.get('unit', '')} {material.get('name', '')}".strip()
    return str(material)


def _build_styles():
    """Poore PDF ke fonts/styles ek jagah (built-in Helvetica, sirf English)."""
    base = getSampleStyleSheet()

    return {
        "title": ParagraphStyle(
            "LwlTitle", parent=base["Title"], fontSize=20, spaceAfter=6,
            textColor=NAVY,
        ),
        "h1": ParagraphStyle(
            "LwlH1", parent=base["Heading2"], fontSize=13,
            spaceBefore=12, spaceAfter=4, textColor=TEAL,
            keepWithNext=1,  # heading akeli page ke neeche na reh jaye
        ),
        "body": ParagraphStyle(
            "LwlBody", parent=base["BodyText"], fontSize=10, leading=14,
            textColor=NAVY,
        ),
        "item": ParagraphStyle(
            "LwlItem", parent=base["BodyText"], fontSize=10, leading=14,
            leftIndent=18, bulletIndent=4, textColor=NAVY,
        ),
        "question": ParagraphStyle(
            "LwlQuestion", parent=base["BodyText"], fontName="Helvetica-Bold",
            fontSize=10.5, leading=14, spaceBefore=8, spaceAfter=2,
            textColor=NAVY,
        ),
        "cell": ParagraphStyle(
            "LwlCell", parent=base["BodyText"], fontSize=9, leading=11,
            textColor=NAVY,
        ),
        "note": ParagraphStyle(
            "LwlNote", parent=base["BodyText"], fontSize=10, leading=14,
            textColor=NAVY,
            backColor=colors.HexColor("#FFF4CE"),
            borderColor=colors.HexColor("#C9A227"),
            borderWidth=1, borderPadding=6, spaceAfter=10,
        ),
    }


def _bullets(story, items, styles):
    """Har item ke aage bullet laga kar story me daalta hai."""
    for item in items:
        story.append(Paragraph(_safe(item), styles["item"], bulletText="\u2022"))


def _numbered(story, items, styles):
    """Har item ke aage 1., 2., 3. laga kar story me daalta hai."""
    for number, item in enumerate(items, start=1):
        story.append(Paragraph(_safe(item), styles["item"], bulletText=f"{number}."))


def _heading(story, text, styles):
    story.append(Paragraph(_safe(text), styles["h1"]))


def _table(rows, column_widths):
    """Ek saaf header wali table banata hai (navy header, halki rangin rows)."""
    table = Table(rows, colWidths=column_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [MIST, colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _writing_lines(count):
    """Student ke likhne ke liye `count` khali lines (worksheet ke liye)."""
    lines = Table([[""]] * count, colWidths=[CONTENT_WIDTH], rowHeights=[22] * count)
    lines.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.6, BORDER)]))
    return lines


def _prompt(story, text, line_count, styles):
    """Sawal + likhne ki lines, ek saath (page ke beech me na toote)."""
    story.append(KeepTogether([
        Paragraph(_safe(text), styles["question"]),
        _writing_lines(line_count),
        Spacer(1, 6),
    ]))


def _make_page_frame(request, reviewed):
    """
    Har page ka header aur footer banane wala function.

    Header: LabWithoutLab AI, (agar request di ho) Grade / Topic, aur review status.
    reviewed=False  -> "DRAFT / Teacher review required"
    reviewed=True   -> "Teacher self-review confirmed"
    (Ye teacher ka khud confirm karna hai, safety certificate nahi.)
    """

    def draw(canvas, doc):
        page_width, page_height = A4
        left = 2 * cm
        edge = page_width - 2 * cm

        canvas.saveState()

        canvas.setFillColor(NAVY)
        canvas.setFont("Helvetica-Bold", 14)
        canvas.drawString(left, page_height - 1.5 * cm, "LabWithoutLab AI")

        if request:
            canvas.setFont("Helvetica-Bold", 10)
            canvas.drawRightString(
                edge, page_height - 1.4 * cm,
                f"Grade {request.get('grade', '-')}   /   {request.get('topic', '')}",
            )

        canvas.setFillColor(TEAL if reviewed else DRAFT_COLOR)
        canvas.setFont("Helvetica-Bold", 8.5)
        canvas.drawRightString(
            edge, page_height - 1.95 * cm,
            "Teacher self-review confirmed" if reviewed
            else "DRAFT  /  Teacher review required",
        )

        # Header ke neeche teal line aur orange nuqta.
        canvas.setStrokeColor(TEAL)
        canvas.setLineWidth(1.3)
        canvas.line(left, page_height - 2.3 * cm, edge - 8, page_height - 2.3 * cm)
        canvas.setFillColor(ORANGE)
        canvas.circle(edge - 3, page_height - 2.3 * cm, 3, fill=1, stroke=0)

        # Footer.
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.6)
        canvas.line(left, 1.6 * cm, edge, 1.6 * cm)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            left, 1.0 * cm,
            "LabWithoutLab AI - AI-generated plan. Teacher review required."
        )
        canvas.drawRightString(edge, 1.0 * cm, f"Page {doc.page}")

        canvas.restoreState()

    return draw


# ---------------------------------------------------------------------------
# Har section ka apna function (taake baad me Urdu/naye sections aasani se judein)
# ---------------------------------------------------------------------------

def _add_plan_sections(story, plan, styles):
    """Experiment plan ke text sections."""
    story.append(Paragraph(_safe(plan.get("title", "Science Experiment Plan")), styles["title"]))
    story.append(Paragraph(
        _safe(plan.get("teacher_approval_note") or DEFAULT_APPROVAL_NOTE),
        styles["note"],
    ))

    if plan.get("learning_objectives"):
        _heading(story, "Learning Objectives", styles)
        _bullets(story, plan["learning_objectives"], styles)

    if plan.get("required_materials"):
        _heading(story, "Required Materials", styles)
        _bullets(story, [_format_material(m) for m in plan["required_materials"]], styles)

    if plan.get("alternative_materials"):
        _heading(story, "Alternative Materials", styles)
        _bullets(story, plan["alternative_materials"], styles)

    if plan.get("classroom_grouping_and_timing"):
        _heading(story, "Classroom Grouping and Timing", styles)
        story.append(Paragraph(_safe(plan["classroom_grouping_and_timing"]), styles["body"]))

    if plan.get("procedure_steps"):
        _heading(story, "Procedure", styles)
        _numbered(story, plan["procedure_steps"], styles)

    if plan.get("scientific_explanation"):
        _heading(story, "Scientific Explanation", styles)
        story.append(Paragraph(_safe(plan["scientific_explanation"]), styles["body"]))

    if plan.get("expected_observations"):
        _heading(story, "Expected Observations", styles)
        _bullets(story, plan["expected_observations"], styles)

    if plan.get("safety_precautions"):
        _heading(story, "Safety Precautions", styles)
        _bullets(story, plan["safety_precautions"], styles)


def _add_resources_section(story, resources, styles):
    """calculate_resources() ke result ki table."""
    _heading(story, "Resource Check", styles)

    rows = [["Material", "Required", "Available", "Shortage", "Status"]]
    for item in resources.get("items", []):
        rows.append([
            Paragraph(_safe(item["name"]), styles["cell"]),
            f"{_num(item['required'])} {item['unit']}",
            _num(item["available"]),
            _num(item["shortage"]),
            Paragraph(_safe(STATUS_LABELS.get(item["status"], item["status"])), styles["cell"]),
        ])

    story.append(_table(rows, [5 * cm, 3 * cm, 2.5 * cm, 2.5 * cm, 4 * cm]))

    verdict = "All required materials are available." if resources.get("is_feasible") \
        else "Some materials are short, missing or need a manual unit check."
    story.append(Spacer(1, 4))
    story.append(Paragraph(_safe(verdict), styles["body"]))


def _add_unchecked_section(story, names, styles):
    """Jo materials parse nahi hue, unhe chhupate nahi: alag list mein dikhate hain."""
    _heading(story, "Not Checked (could not be read)", styles)
    story.append(Paragraph(
        _safe("These materials could not be checked against the classroom stock. "
              "Please verify them manually."),
        styles["body"],
    ))
    _bullets(story, names, styles)


def _add_budget_section(story, budget, styles):
    """calculate_budget() ke result ki table aur summary."""
    _heading(story, "Budget (PKR)", styles)

    rows = [["Material", "Quantity", "Unit cost", "Line total"]]
    for item in budget.get("items", []):
        rows.append([
            Paragraph(_safe(item["name"]), styles["cell"]),
            f"{_num(item['quantity'])} {item['unit']}",
            _money(item["unit_cost"]),
            _money(item["line_total"]),
        ])

    story.append(_table(rows, [6 * cm, 3.5 * cm, 3.5 * cm, 3.5 * cm]))
    story.append(Spacer(1, 4))

    story.append(Paragraph(
        f"Total cost: PKR {_money(budget['total_cost'])} | "
        f"Budget: PKR {_money(budget['budget'])}",
        styles["body"],
    ))

    if budget.get("is_within_budget"):
        story.append(Paragraph(
            f"Within budget. Remaining: PKR {_money(budget['remaining_budget'])}.",
            styles["body"],
        ))
    else:
        story.append(Paragraph(
            f"OVER BUDGET by PKR {_money(budget['exceeded_by'])}.",
            styles["body"],
        ))

    # Cost 0 wale materials ko chhupana nahi, warning ke taur par likhte hain.
    if budget.get("materials_without_cost"):
        names = ", ".join(budget["materials_without_cost"])
        story.append(Paragraph(
            _safe(f"Note: no cost entered for: {names}."), styles["body"]
        ))


def _add_worksheet_section(story, assessment, styles):
    """Student worksheet (is page par jawab NAHI hote)."""
    story.append(PageBreak())
    story.append(Paragraph(_safe(assessment.get("worksheet_title", "Student Worksheet")), styles["title"]))
    story.append(Paragraph(
        "Name ______________________________     Group ________     Date ____________",
        styles["body"],
    ))

    if assessment.get("student_instructions"):
        _heading(story, "Instructions", styles)
        story.append(Paragraph(_safe(assessment["student_instructions"]), styles["body"]))

    # Har experiment ke liye common sawal: pehle andaza, phir mushahida.
    _prompt(story, "Before you start, what do you predict will happen?", 2, styles)

    if assessment.get("observation_table_prompts"):
        _heading(story, "Observation Table", styles)
        _bullets(story, assessment["observation_table_prompts"], styles)

    _prompt(story, "What did you observe? Describe any difference from your prediction.", 3, styles)

    if assessment.get("short_answer_questions"):
        _heading(story, "Short Answer Questions", styles)
        for number, question in enumerate(assessment["short_answer_questions"], start=1):
            _prompt(story, f"{number}.  {question}", 2, styles)

    quiz = assessment.get("quiz") or []
    if quiz:
        _heading(story, "Quiz", styles)
        for number, question in enumerate(quiz, start=1):
            story.append(Paragraph(_safe(question["question"]), styles["item"], bulletText=f"{number}."))
            for letter, option in zip("ABCD", question.get("options", [])):
                story.append(Paragraph(_safe(f"{letter}) {option}"), styles["item"]))


def _add_answer_key_section(story, assessment, styles):
    """Teacher answer key alag aakhri page par, taake student page par jawab na aayein."""
    quiz = assessment.get("quiz") or []
    if not quiz:
        return

    story.append(PageBreak())
    story.append(Paragraph("Teacher Answer Key", styles["title"]))

    for number, question in enumerate(quiz, start=1):
        story.append(Paragraph(
            _safe(f"Answer: {question['correct_answer']}"),
            styles["item"], bulletText=f"{number}.",
        ))
        if question.get("explanation"):
            story.append(Paragraph(_safe(question["explanation"]), styles["item"]))


# ---------------------------------------------------------------------------
# Main function
# ---------------------------------------------------------------------------

def generate_experiment_pdf(
    plan,
    output,
    assessment=None,
    budget=None,
    resources=None,
    request=None,
    reviewed=False,
    unchecked_materials=None,
):
    """
    Experiment plan ka PDF banata hai (abhi sirf English).

    Input (sab plain dict, taake ye module src.agents ya Groq key par depend na kare):
        plan        : ExperimentPlan ka dict (state.experiment_plan.model_dump())
        output      : file ka path (str) YA file-like object (jaise io.BytesIO,
                      Streamlit download_button ke liye)
        assessment  : optional, AssessmentPack ka dict (worksheet + quiz + answer key)
        budget      : optional, calculate_budget() ka result
        resources   : optional, calculate_resources() ka result
        request     : optional dict (sirf "grade" aur "topic" use hote hain),
                      header me Grade / Topic dikhane ke liye
        reviewed    : False -> header me "DRAFT / Teacher review required"
                      True  -> "Teacher self-review confirmed"
                      (teacher ka khud confirm karna, safety certificate nahi)
        unchecked_materials : optional list of str, wo materials jo parse nahi hue
                      aur isliye check nahi ho sake ("Not Checked" section me dikhte hain)

    Output: wahi `output` wapas milta hai.

    Note:
    - budget/resources ke numbers aapke deterministic Python se aate hain,
      AI ke andaze (estimated_total_pkr) se nahi.
    - Rejected plan ka PDF banana caller ki zimmedari hai: pipeline me
      final_status == "APPROVED_FOR_TEACHER" check karke hi ye function bulayein.
    """
    styles = _build_styles()
    story = []

    _add_plan_sections(story, plan, styles)

    if resources:
        _add_resources_section(story, resources, styles)

    if unchecked_materials:
        _add_unchecked_section(story, unchecked_materials, styles)

    if budget:
        _add_budget_section(story, budget, styles)

    if assessment:
        _add_worksheet_section(story, assessment, styles)
        _add_answer_key_section(story, assessment, styles)

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=3 * cm, bottomMargin=2.2 * cm,
        title=str(plan.get("title", "Science Experiment Plan")),
        author="LabWithoutLab AI",
    )

    frame = _make_page_frame(request, reviewed)
    document.build(story, onFirstPage=frame, onLaterPages=frame)

    return output