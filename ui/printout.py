"""Printable lesson plan, student sheet and separate teacher key."""
import io
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
)
from core.catalog import CATALOG

LOGO = Path(__file__).resolve().parents[1] / "assets" / "lwl" / "logo.png"
NAVY, TEAL, ORANGE, MUTED, BORDER, MIST = map(
    colors.HexColor, ("#0D2632", "#017F7C", "#FB6802", "#435F69", "#C6DADB", "#EFF7F6")
)
WIDTH, HEIGHT = A4
MARGIN = 43
INNER = WIDTH - 2 * MARGIN


def make_pdf(result: dict, reviewed=False) -> bytes:
    check = result["validation"]
    if not check["feasible"]:
        raise ValueError("Cannot export an infeasible plan.")
    if result.get("mode") in {"AI design", "Local example"} and (not reviewed or result.get("status") != "READY_FOR_REVIEW"):
        raise ValueError("Review the activity before export.")
    item = result.get("experiment") or CATALOG[result["candidate"]]
    if item["id"] != result["candidate"]:
        raise ValueError("The experiment changed.")
    request = result["request"]
    questions = result.get("questions", [])
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, title=f'LabWithoutLab AI | {item["title"]}',
        author="LabWithoutLab AI", leftMargin=MARGIN-6, rightMargin=MARGIN-6,
        topMargin=88, bottomMargin=50
    )

    def frame(canvas, document):
        canvas.saveState()
        if LOGO.is_file():
            canvas.drawImage(str(LOGO), MARGIN-14, HEIGHT-77, width=122, height=61, mask="auto")
        else:
            canvas.setFillColor(NAVY)
            canvas.setFont("Helvetica-Bold", 15)
            canvas.drawString(MARGIN, HEIGHT-50, "LabWithoutLab AI")
        edge = WIDTH - MARGIN
        canvas.setFillColor(NAVY)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawRightString(edge, HEIGHT-42, f"Grade {request['grade']}   /   {request['topic']}")
        canvas.setFillColor(TEAL if reviewed else colors.HexColor("#954309"))
        canvas.setFont("Helvetica-Bold", 8.7)
        canvas.drawRightString(edge, HEIGHT-58, "Teacher self-review confirmed" if reviewed
                               else "DRAFT  /  Teacher review required")
        canvas.setStrokeColor(TEAL)
        canvas.setLineWidth(1.3)
        canvas.line(MARGIN, HEIGHT-81, edge-11, HEIGHT-81)
        canvas.setFillColor(ORANGE)
        canvas.circle(edge-3, HEIGHT-81, 3, fill=1, stroke=0)
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN, 43, edge, 43)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 9)
        canvas.drawString(MARGIN, 27, "LabWithoutLab AI     /     " + result.get("mode", "General Science"))
        canvas.drawRightString(edge, 27, f"Page {document.page}")
        canvas.restoreState()

    def style(name, size, leading, color=NAVY, bold=False, **kw):
        return ParagraphStyle(name, fontName="Helvetica-Bold" if bold else "Helvetica",
                              fontSize=size, leading=leading, textColor=color, **kw)

    title = style("title", 22, 26, bold=True, spaceAfter=6, keepWithNext=True)
    label = style("label", 9, 14, TEAL, True, spaceAfter=4, keepWithNext=True)
    heading = style("heading", 13, 16, TEAL, True, spaceBefore=11,
                    spaceAfter=5, keepWithNext=True)
    body = style("text", 10.7, 14.3, spaceAfter=4)
    small = style("detail", 10, 13.5, MUTED, spaceAfter=3)
    question = style("question", 11, 15, bold=True, spaceBefore=7, spaceAfter=2)
    cell = style("cell", 9.6, 12)
    story = []

    def para(text, kind=body):
        return Paragraph(escape(str(text)), kind)

    def section(name, headline):
        if story:
            story.append(PageBreak())
        story.extend([para(name.upper(), label), para(headline, title)])

    def numbered(lines):
        for n, text in enumerate(lines, 1):
            story.append(para(f"{n}.  {text}"))

    section("Teacher plan", item["title"])
    format_label = "1 teacher demonstration" if request.get("arrangement") == "demo" else f"{check['groups']} groups"
    story.append(para(f"{request['students']} students    /    {format_label}    /    "
                      f"{item['minutes']} minutes    /    Estimated extra cost  PKR {check['cost']:,.2f}", small))
    if item.get("inquiry"):
        story.append(para("Investigation question", heading))
        story.append(para(item["inquiry"]))
        for field_title, key in [("Change", "change"), ("Keep the same", "keep_same"), ("Observe", "observe")]:
            story.append(para(field_title + " - " + item[key]))
    story.append(para("Learning objectives", heading))
    numbered(item["objectives"])
    story.append(para("Materials for the class", heading))
    rows = [["Material", "Required", "Available", "To acquire", "Cost (PKR)"]]
    for m in check["materials"]:
        rows.append([para(m["Material"], cell), str(m["Required"]), str(m["Available"]),
                     str(m["To acquire"]), f"{m['Cost (PKR)']:,.2f}"])
    table = Table(rows, colWidths=[INNER-298, 67, 71, 75, 85], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), NAVY),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("TEXTCOLOR", (0,1), (-1,-1), NAVY),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 9.5),
        ("ALIGN", (1,0), (-1,-1), "RIGHT"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [MIST, colors.white]),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("LINEBELOW", (0,-1), (-1,-1), 0.6, BORDER),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ]))
    story.append(table)
    for caption, key in (("Classroom activity", "procedure"), ("Safety precautions", "precautions")):
        story.append(para(caption, heading))
        numbered(item[key])

    section("Student worksheet", item["title"])
    story.append(Spacer(1, 10))
    story.append(para("Name ___________________________________       Group __________       Date ______________"))
    story.append(Spacer(1, 8))

    def prompt(text, count):
        lines = Table([[""]] * count, colWidths=[INNER], rowHeights=[22] * count)
        lines.setStyle(TableStyle([("LINEBELOW", (0,0), (-1,-1), 0.6, BORDER)]))
        story.append(KeepTogether([para(text, question), lines, Spacer(1, 9)]))

    prompt("Before you start, what do you predict will happen?", 2)
    prompt("What did you observe? Describe any difference from your prediction.", 3)
    story.append(para("Check your understanding", heading))
    for n, q in enumerate(questions, 1):
        prompt(f"{n}.  {q['question']}", 2)

    section("Teacher guide", item["title"])
    story.append(para("Scientific explanation", heading))
    story.append(para(item["science"]))
    story.append(para("Expected observation", heading))
    story.append(para(item["observation"]))
    story.append(para("Teacher answer key", heading))
    if result.get("assessment_source"):
        story.append(para(result["assessment_source"], small))
    for n, q in enumerate(questions, 1):
        story.append(KeepTogether([para(f"{n}.  {q['question']}", question), para(q["answer"])]))
    story.append(para("Reference" if item.get("source_url") else "Source and limits", heading))
    story.append(para(item["source_name"], small))
    if item.get("source_url"):
        story.append(para(item["source_url"], small))
    story.append(para("Before class", heading))
    story.append(para("Check scientific accuracy, equipment, prices, supervision and safety conditions. "
                      "AI output and automated checks cannot certify safety.", small))
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return buffer.getvalue()
