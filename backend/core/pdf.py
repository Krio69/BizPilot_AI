"""PDF rendering with ReportLab."""
import io
import os
from pathlib import Path
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .reports import SOURCES

NAVY = colors.HexColor("#101d36")


def _fonts():
    """Use a Unicode font when one is installed so Nepali names are not lost."""
    candidates = [os.getenv("PDF_FONT_PATH", ""), r"C:\Windows\Fonts\Nirmala.ttf", r"C:\Windows\Fonts\Nirmala.ttc",
                  "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
                  # Shipped with the app for hosts that have no Devanagari font, such as Vercel.
                  str(Path(__file__).parent / "fonts" / "NotoSansDevanagari.ttf")]
    for path in candidates:
        if path and os.path.exists(path):
            try:
                # shapable: Devanagari needs HarfBuzz to reorder vowel signs and join consonants.
                pdfmetrics.registerFont(TTFont("BizUnicode", path, shapable=True))
                return "BizUnicode"
            except Exception:  # unreadable or unsupported font file
                continue
    return "Helvetica"


BASE_FONT = _fonts()


def _text_font(text):
    return BASE_FONT if any(ord(ch) > 255 for ch in text) else "Helvetica"


def _paragraph(text, style):
    text = str(text)
    font = _text_font(text)
    if font != "Helvetica":
        style = ParagraphStyle(f"{style.name}-u", parent=style, fontName=font, shaping=1, wordWrap=None)
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def source_line(item):
    line = f"Source: {SOURCES.get(item['source'], item['source'])}"
    origin = item.get("original_source")
    if origin:
        line += f" (originally: {SOURCES.get(origin, origin)})"
    return line


def render(report):
    business = report.business
    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                                 topMargin=20 * mm, bottomMargin=18 * mm, title=report.title)
    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    small = ParagraphStyle("small", parent=body, fontSize=8, leading=10, textColor=colors.HexColor("#64748b"))
    cell = ParagraphStyle("cell", parent=body, fontSize=8, leading=10, wordWrap="CJK")
    head = ParagraphStyle("head", parent=cell, textColor=colors.white, fontName="Helvetica-Bold")
    generated = timezone.localtime(report.updated_at).strftime("%d %B %Y, %H:%M")

    story = [
        _paragraph(report.title, styles["Title"]),
        _paragraph(business.name, styles["Heading2"]),
        _paragraph(f"Generated {generated} | Version {report.version} | Currency: NPR", small),
        Spacer(1, 6 * mm),
        _paragraph("This report is a planning aid. Figures come from the information entered by the user and are not "
                   "audited, guaranteed or official. Legal, tax and registration matters require verification with the "
                   "relevant authority.", small),
    ]
    for number, item in enumerate(report.sections, 1):
        story += [
            _paragraph(f"{number}. {item['title']}", styles["Heading2"]),
            _paragraph(source_line(item), small),
            _paragraph(item["body"], body),
        ]
        data = item.get("table")
        if data:
            width = document.width
            count = len(data["columns"])
            first = 0.3 if count > 2 else 0.6
            widths = [width * first] + [width * (1 - first) / (count - 1)] * (count - 1)
            rows = [[_paragraph(c, head) for c in data["columns"]]]
            rows += [[_paragraph(c, cell) for c in row] for row in data["rows"]]
            block = Table(rows, colWidths=widths, repeatRows=1)
            block.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            story += [Spacer(1, 2 * mm), block]
        story.append(Spacer(1, 3 * mm))

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(doc.leftMargin, A4[1] - 12 * mm, "BizPilot AI")
        canvas.drawRightString(A4[0] - doc.rightMargin, 10 * mm, f"Page {doc.page}")
        canvas.drawString(doc.leftMargin, 10 * mm, "BizPilot AI, built by Kripesh Bhele. © 2026")
        canvas.restoreState()

    document.build(story, onFirstPage=decorate, onLaterPages=decorate)
    buffer.seek(0)
    return buffer
