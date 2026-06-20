"""
pdf_export.py — Clinical PDF with premium formatting (reportlab)
Header banner, color-coded SOAP sections, signature line, footer watermark.
"""
import os
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

# ── Palette ──────────────────────────────────────────────────────────────────
TEAL       = colors.HexColor("#0d9488")
TEAL_DARK  = colors.HexColor("#0f766e")
BLUE       = colors.HexColor("#1d4ed8")
BLUE_LIGHT = colors.HexColor("#dbeafe")
PURPLE     = colors.HexColor("#7c3aed")
PURPLE_L   = colors.HexColor("#ede9fe")
AMBER      = colors.HexColor("#b45309")
AMBER_L    = colors.HexColor("#fef3c7")
GREEN      = colors.HexColor("#15803d")
GREEN_L    = colors.HexColor("#dcfce7")
RED        = colors.HexColor("#dc2626")
RED_L      = colors.HexColor("#fee2e2")
SLATE_900  = colors.HexColor("#0f172a")
SLATE_600  = colors.HexColor("#475569")
SLATE_400  = colors.HexColor("#94a3b8")
SLATE_100  = colors.HexColor("#f1f5f9")
WHITE      = colors.white

# ── SOAP section colours (bg, accent, header) ─────────────────────────────
SECTION_STYLES = {
    "subjective": (BLUE_LIGHT,  BLUE,   "S — Subjective"),
    "objective":  (PURPLE_L,    PURPLE, "O — Objective"),
    "assessment": (AMBER_L,     AMBER,  "A — Assessment"),
    "plan":       (GREEN_L,     GREEN,  "P — Plan"),
}

# ── Text styles ───────────────────────────────────────────────────────────────
def _styles():
    return {
        "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20,
                                textColor=WHITE, alignment=TA_LEFT, spaceAfter=2),
        "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=9,
                                   textColor=colors.HexColor("#ccfbf1"), alignment=TA_LEFT),
        "brand": ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=13,
                                textColor=WHITE, alignment=TA_RIGHT),
        "brand_sub": ParagraphStyle("brand_sub", fontName="Helvetica", fontSize=8,
                                    textColor=colors.HexColor("#99f6e4"), alignment=TA_RIGHT),
        "meta_label": ParagraphStyle("meta_label", fontName="Helvetica-Bold", fontSize=8,
                                     textColor=SLATE_600, spaceAfter=1),
        "meta_val": ParagraphStyle("meta_val", fontName="Helvetica", fontSize=10,
                                   textColor=SLATE_900),
        "sec_head": ParagraphStyle("sec_head", fontName="Helvetica-Bold", fontSize=12,
                                   spaceAfter=6, spaceBefore=2),
        "body": ParagraphStyle("body", fontName="Times-Roman", fontSize=11,
                               textColor=SLATE_900, leading=17, spaceAfter=4),
        "unverified": ParagraphStyle("unverified", fontName="Helvetica-Oblique",
                                     fontSize=8.5, textColor=RED, spaceAfter=4),
        "footer": ParagraphStyle("footer", fontName="Helvetica", fontSize=8,
                                 textColor=SLATE_400, alignment=TA_CENTER),
        "sig_label": ParagraphStyle("sig_label", fontName="Helvetica-Bold", fontSize=9,
                                    textColor=SLATE_600),
        "sig_line": ParagraphStyle("sig_line", fontName="Helvetica", fontSize=9,
                                   textColor=SLATE_400),
    }


def _header_canvas(canvas, doc):
    """Draw colored header banner directly on canvas (called per page)."""
    w, h = doc.pagesize
    canvas.saveState()

    # Main teal band
    canvas.setFillColor(TEAL)
    canvas.rect(0, h - 88, w, 88, fill=1, stroke=0)

    # Darker accent strip at bottom of band
    canvas.setFillColor(TEAL_DARK)
    canvas.rect(0, h - 92, w, 4, fill=1, stroke=0)

    # Title
    canvas.setFillColor(WHITE)
    canvas.setFont("Helvetica-Bold", 21)
    canvas.drawString(40, h - 42, "SOAP Clinical Note")

    # Subtitle
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor("#ccfbf1"))
    canvas.drawString(40, h - 58, "Patient Confidential  ·  Review Before Filing")

    # VoiceScribe branding (right)
    canvas.setFillColor(WHITE)
    canvas.setFont("Helvetica-Bold", 13)
    canvas.drawRightString(w - 40, h - 42, "VoiceScribe")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#99f6e4"))
    canvas.drawRightString(w - 40, h - 57, "AI-Assisted Clinical Documentation")

    # Page number (footer)
    canvas.setFillColor(SLATE_400)
    canvas.setFont("Helvetica", 8)
    canvas.drawCentredString(w / 2, 22, f"Page {doc.page}  ·  VoiceScribe  ·  FOR CLINICAL REVIEW ONLY")

    canvas.restoreState()


def _soap_section(field: str, content: str, verified: bool, styles: dict):
    """Build the flowable list for one SOAP section."""
    bg, accent, label = SECTION_STYLES[field]
    items = []

    # Section header bar — coloured background table
    safe_label = label
    head_para = Paragraph(f"<b>{safe_label}</b>", styles["sec_head"])
    head_para.style.textColor = accent

    header_table = Table(
        [[head_para]],
        colWidths=["100%"],
    )
    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEAFTER", (0, 0), (0, -1), 4, accent),  # left border trick
        ("LINEBEFORE", (0, 0), (0, -1), 4, accent),
        ("ROUNDEDCORNERS", [4, 4, 0, 0]),
    ]))
    items.append(header_table)

    # Unverified warning
    if not verified:
        warn_table = Table(
            [[Paragraph(
                "⚠  UNVERIFIED — This field could not be confirmed in the original transcript. "
                "Please review carefully before filing.",
                styles["unverified"]
            )]],
            colWidths=["100%"],
        )
        warn_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), RED_L),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBEFORE", (0, 0), (0, -1), 3, RED),
        ]))
        items.append(warn_table)

    # Content
    safe = content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    content_table = Table(
        [[Paragraph(safe, styles["body"])]],
        colWidths=["100%"],
    )
    content_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), WHITE),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("LINEBEFORE", (0, 0), (0, -1), 4, accent),
    ]))
    items.append(content_table)
    items.append(Spacer(1, 12))
    return items


def export_pdf(soap, grounding_flags, patient_name="", clinician="",
               date_str="", output_path=None) -> str:
    if not date_str:
        date_str = datetime.now().strftime("%Y-%m-%d")
    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = str(Path.cwd() / f"soap_{ts}.pdf")

    S = _styles()
    W, H = LETTER
    MARGIN = 0.85 * inch

    doc = SimpleDocTemplate(
        output_path, pagesize=LETTER,
        rightMargin=MARGIN, leftMargin=MARGIN,
        topMargin=1.2 * inch,   # space for header banner
        bottomMargin=0.7 * inch,
        title="SOAP Clinical Note — VoiceScribe",
    )

    story = []

    # ── Patient metadata table ────────────────────────────────────────────
    story.append(Spacer(1, 6))

    def ml(t): return Paragraph(t, S["meta_label"])
    def mv(t): return Paragraph(t or "—", S["meta_val"])

    meta = Table(
        [
            [ml("PATIENT NAME"), mv(patient_name), ml("DATE"), mv(date_str)],
            [ml("CLINICIAN"),    mv(clinician),    ml("DOCUMENT TYPE"), mv("SOAP Note (Voice Dictation)")],
        ],
        colWidths=[1.1*inch, 2.9*inch, 1.2*inch, 2.2*inch],
    )
    meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SLATE_100),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [SLATE_100, WHITE]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(meta)
    story.append(Spacer(1, 18))

    # ── SOAP sections ─────────────────────────────────────────────────────
    for field in ("subjective", "objective", "assessment", "plan"):
        content = soap.get(field, "Not mentioned")
        verified = grounding_flags.get(field, True)
        story.extend(_soap_section(field, content, verified, S))

    # ── Clinician sign-off ────────────────────────────────────────────────
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=12))

    sig_data = [
        [Paragraph("CLINICIAN REVIEW & SIGN-OFF", S["meta_label"]), "", ""],
        [
            Paragraph("Signature: ________________________", S["sig_line"]),
            Paragraph("Print Name: ______________________", S["sig_line"]),
            Paragraph(f"Date: ____________________________", S["sig_line"]),
        ],
    ]
    sig_table = Table(sig_data, colWidths=[2.6*inch, 2.6*inch, 2.2*inch])
    sig_table.setStyle(TableStyle([
        ("SPAN", (0, 0), (-1, 0)),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(sig_table)

    # ── Footer disclaimer ─────────────────────────────────────────────────
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5,
                             color=colors.HexColor("#e2e8f0"), spaceAfter=6))
    story.append(Paragraph(
        f"Generated by VoiceScribe on {datetime.now().strftime('%Y-%m-%d %H:%M')}  ·  "
        "FOR CLINICAL REVIEW ONLY  ·  Not a substitute for professional medical judgment.",
        S["footer"]))

    doc.build(story, onFirstPage=_header_canvas, onLaterPages=_header_canvas)
    return os.path.abspath(output_path)


if __name__ == "__main__":
    s = {"subjective": "Patient reports chest pain since morning, 7/10 pressure-like.",
         "objective": "BP 140/90, HR 88. No fever.", "assessment": "Possible angina.",
         "plan": "EKG, aspirin 325mg, refer cardiology."}
    f = {"subjective": True, "objective": True, "assessment": True, "plan": False}
    out = export_pdf(s, f, patient_name="John Doe", clinician="Dr. Smith")
    print(f"PDF: {out}")
