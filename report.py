"""PDF gap report using ReportLab."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DISCLAIMER = ("Disclaimer: This is a self-assessment aid. It is not an official inspection or "
              "legal advice. AI-generated CAPA suggestions must be verified by a qualified QA expert.")


def _p(text, style):
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def make_pdf(unit_name, assessed_on, overall, band, sections_df, gaps_df) -> bytes:
    """sections_df: section, score. gaps_df: category, section, question, answer, note, capa."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm,
                            title="Schedule M self-assessment report")
    s = getSampleStyleSheet()
    small = s["BodyText"]
    story = [
        _p("Schedule M self-assessment report", s["Title"]),
        _p(f"Unit: {unit_name}", s["Heading3"]),
        _p(f"Assessment date: {assessed_on}", s["Normal"]),
        Spacer(1, 6),
        _p(f"Overall score: {overall}%  ({band})", s["Heading2"]),
    ]

    rows = [["Section", "Score %"]] + [[_p(r.section, small), f"{r.score}"] for r in sections_df.itertuples()]
    t = Table(rows, colWidths=[140 * mm, 30 * mm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [t, Spacer(1, 10), _p(f"Gaps found: {len(gaps_df)}", s["Heading2"])]

    if gaps_df.empty:
        story.append(_p("No gaps (all applicable answers are Yes).", s["Normal"]))
    for i, r in enumerate(gaps_df.itertuples(), start=1):
        story.append(_p(f"{i}. [{r.category}] {r.section}", s["Heading4"]))
        story.append(_p(f"Question: {r.question}", small))
        story.append(_p(f"Answer: {r.answer}", small))
        if getattr(r, "note", None):
            story.append(_p(f"Note: {r.note}", small))
        if getattr(r, "capa", None):
            story.append(_p(f"CAPA suggestion (AI):\n{r.capa}", small))
        story.append(Spacer(1, 6))

    story += [Spacer(1, 10), _p(DISCLAIMER, s["Italic"])]
    doc.build(story)
    return buf.getvalue()
