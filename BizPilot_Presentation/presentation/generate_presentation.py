"""Builds BizPilot_AI_Presentation.pptx (and the speaker-notes document).

    pip install -r requirements.txt
    python generate_presentation.py

Everything is drawn with editable PowerPoint shapes; screenshots and icons come from ../assets.
"""
import shutil
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SHOTS, ICONS = ROOT / "assets/screenshots", ROOT / "assets/icons"
OUTPUT = HERE / "BizPilot_AI_Presentation.pptx"


def rgb(value):
    return RGBColor.from_string(value)


NAVY, NAVY2, PURPLE, BLUE = rgb("0F1B35"), rgb("1B2A4D"), rgb("6D4AFF"), rgb("2F7BEA")
INK, MUTED, LINE = rgb("1B2440"), rgb("5B6478"), rgb("D8DCE8")
WHITE, PAPER, LILAC, SKY = rgb("FFFFFF"), rgb("F7F8FC"), rgb("EFEBFF"), rgb("E8F1FD")
GREEN, AMBER, GREY = rgb("0F8A5F"), rgb("B7791F"), rgb("8A93A8")
FONT, BOLD = "Segoe UI", "Segoe UI Semibold"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
NOTES = []


# ---------------------------------------------------------------- drawing helpers
def box(shapes, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None, width=1.0, dash=False):
    s = shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(width)
        if dash:
            s.line.dash_style = 7  # MSO_LINE.DASH
    style = s._element.find(qn("p:style"))  # drop the theme style so no default shadow appears
    if style is not None:
        s._element.remove(style)
    return s


def card(shapes, x, y, w, h, fill=WHITE, line=LINE, **kw):
    return box(shapes, x, y, w, h, fill, line, MSO_SHAPE.ROUNDED_RECTANGLE, radius=kw.pop("radius", 0.08), **kw)


def write(shape, paragraphs, size=16, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=FONT, margin=0.05, space=4):
    """paragraphs: a string, or a list of strings / dicts with text, size, color, font, align."""
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(margin)
    frame.margin_top = frame.margin_bottom = Inches(0.03)
    items = [paragraphs] if isinstance(paragraphs, (str, dict)) else paragraphs
    for i, item in enumerate(items):
        item = {"text": item} if isinstance(item, str) else item
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = item.get("align", align)
        p.space_after = Pt(item.get("space", space))
        run = p.add_run()
        run.text = item["text"]
        f = run.font
        f.size, f.name = Pt(item.get("size", size)), item.get("font", font)
        f.color.rgb = item.get("color", color)
    return shape


def text(shapes, x, y, w, h, paragraphs, **kw):
    return write(shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)), paragraphs, **kw)


def icon(shapes, name, x, y, size):
    return shapes.add_picture(str(ICONS / f"{name}.png"), Inches(x), Inches(y), Inches(size), Inches(size))


def line(shapes, x1, y1, x2, y2, color=GREY, width=1.25, arrow=False, dash=False, head="triangle", both=False):
    c = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb, c.line.width = color, Pt(width)
    ln = c.line._get_or_add_ln()
    if dash:
        ln.append(parse_xml(f'<a:prstDash {nsdecls("a")} val="dash"/>'))
    if both:
        ln.append(parse_xml(f'<a:headEnd {nsdecls("a")} type="{head}" w="med" len="med"/>'))
    if arrow or both:
        ln.append(parse_xml(f'<a:tailEnd {nsdecls("a")} type="{head}" w="med" len="med"/>'))
    style = c._element.find(qn("p:style"))
    if style is not None:
        c._element.remove(style)
    return c


def screenshot(slide, name, x, y, w, crop_bottom=0.0):
    """A real application screen inside a simple browser frame. Aspect ratio is preserved."""
    group = slide.shapes.add_group_shape()
    ratio = 1152 / 2049 * (1 - crop_bottom)
    h = w * ratio
    card(group.shapes, x - 0.05, y - 0.3, w + 0.1, h + 0.35, fill=NAVY2, line=None, radius=0.03)
    for i, color in enumerate(("FF5F57", "FEBC2E", "28C840")):
        box(group.shapes, x + 0.08 + i * 0.16, y - 0.21, 0.09, 0.09, rgb(color), shape=MSO_SHAPE.OVAL)
    picture = group.shapes.add_picture(str(SHOTS / f"{name}.png"), Inches(x), Inches(y), Inches(w), Inches(h))
    picture.crop_bottom = crop_bottom
    picture.name = f"Screenshot: {name}"
    return group


def slide_number(shapes, x, y, color):
    shape = text(shapes, x, y, 0.7, 0.3, " ", size=10, color=rgb(color), align=PP_ALIGN.RIGHT)
    p = shape.text_frame.paragraphs[0]
    for r in list(p.runs):
        p._p.remove(r._r)
    p._p.append(parse_xml(
        f'<a:fld {nsdecls("a")} id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" type="slidenum">'
        f'<a:rPr lang="en-US" sz="1000"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr><a:t>{len(prs.slides)}</a:t></a:fld>'))


def new_slide(title=None, section="", background=PAPER):
    slide = prs.slides.add_slide(prs.slide_layouts[5 if title else 6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = background
    if title:
        # A real title placeholder keeps the outline view and accessibility working.
        t = slide.shapes.title
        t.left, t.top, t.width, t.height = Inches(0.55), Inches(0.42), Inches(12.2), Inches(0.65)
        write(t, title, size=28, color=NAVY, font=BOLD, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.LEFT)
        box(slide.shapes, 0.6, 0.2, 0.55, 0.07, PURPLE)
        text(slide.shapes, 1.25, 0.1, 6, 0.28, section.upper(), size=10, color=PURPLE, font=BOLD)
        box(slide.shapes, 0.6, 7.1, 12.13, 0.012, LINE)
        text(slide.shapes, 0.55, 7.13, 8, 0.3, "BizPilot AI  ·  © 2026 Kripesh Bhele", size=10, color=MUTED)
        slide_number(slide.shapes, 12.05, 7.13, "5B6478")
    return slide


def notes(slide, value):
    slide.notes_slide.notes_text_frame.text = value.strip()
    title = slide.shapes.title.text if slide.shapes.title is not None else ("BizPilot AI" if not NOTES else "Closing")
    NOTES.append((title, value.strip()))


# ---------------------------------------------------------------- animation and transitions
EFFECTS = {"fade": (10, 0), "wipe": (22, 8), "wipedown": (22, 1), "zoom": (23, 16)}


def animate(slide, steps, on_click=False):
    """steps: [(shape or [shapes], effect)]. Each step plays after the previous one, or on click."""
    counter = [2]

    def nid():
        counter[0] += 1
        return counter[0]

    def target(shape):
        return f'<p:tgtEl><p:spTgt spid="{shape.shape_id}"/></p:tgtEl>'

    def effect(shape, kind, node):
        preset, subtype = EFFECTS[kind]
        head = (f'<p:par><p:cTn id="{nid()}" presetID="{preset}" presetClass="entr" presetSubtype="{subtype}" fill="hold" nodeType="{node}">'
                '<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
                f'<p:set><p:cBhvr><p:cTn id="{nid()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>{target(shape)}'
                '<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>')
        if kind == "zoom":
            body = "".join(
                f'<p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="{nid()}" dur="500" fill="hold"/>{target(shape)}'
                f'<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst>'
                f'<p:tav tm="0"><p:val><p:strVal val="{start}"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#{attr}"/></p:val></p:tav></p:tavLst></p:anim>'
                for attr, start in (("ppt_w", "#ppt_w*0.8"), ("ppt_h", "#ppt_h*0.8")))
        else:
            name = {"fade": "fade", "wipe": "wipe(left)", "wipedown": "wipe(up)"}[kind]
            body = f'<p:animEffect transition="in" filter="{name}"><p:cBhvr><p:cTn id="{nid()}" dur="500"/>{target(shape)}</p:cBhvr></p:animEffect>'
        return head + body + "</p:childTnLst></p:cTn></p:par>"

    def timed(step, node, delay):
        shapes, kind = step
        shapes = shapes if isinstance(shapes, list) else [shapes]
        inner = "".join(effect(s, kind, node if i == 0 else "withEffect") for i, s in enumerate(shapes))
        return (f'<p:par><p:cTn id="{nid()}" fill="hold"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>'
                f'<p:childTnLst>{inner}</p:childTnLst></p:cTn></p:par>')

    def group(body, automatic):
        begin = '<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond>' if automatic else ""
        identifier = nid()
        return (f'<p:par><p:cTn id="{identifier}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>{begin}</p:stCondLst>'
                f'<p:childTnLst>{body()}</p:childTnLst></p:cTn></p:par>')

    if on_click:
        groups = group(lambda: timed(steps[0], "afterEffect", 0), True)
        for step in steps[1:]:
            groups += group(lambda s=step: timed(s, "clickEffect", 0), False)
    else:
        groups = group(lambda: "".join(timed(s, "afterEffect", i * 500) for i, s in enumerate(steps)), True)
    slide._element.append(parse_xml(
        f'<p:timing {nsdecls("p")}><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
        f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{groups}</p:childTnLst></p:cTn>'
        '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
        '</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>'))


def transitions():
    section_starts = {7, 17, 20}
    for number, slide in enumerate(prs.slides, 1):
        effect = '<p:push dir="u"/>' if number in section_starts else "<p:fade/>"
        node = parse_xml(f'<p:transition {nsdecls("p")} spd="med">{effect}</p:transition>')
        timing = slide._element.find(qn("p:timing"))
        if timing is None:
            slide._element.append(node)
        else:
            timing.addprevious(node)


# ---------------------------------------------------------------- reusable blocks
def icon_card(slide, x, y, w, h, name, title, body="", fill=WHITE):
    g = slide.shapes.add_group_shape()
    card(g.shapes, x, y, w, h, fill=fill)
    icon(g.shapes, name, x + 0.2, y + 0.22, 0.45)
    paragraphs = [{"text": title, "font": BOLD, "size": 15}]
    if body:
        paragraphs.append({"text": body, "size": 12.5, "color": MUTED})
    text(g.shapes, x + 0.75, y + 0.14, w - 0.85, h - 0.2, paragraphs, anchor=MSO_ANCHOR.MIDDLE)
    return g


def bullets(slide, x, y, w, items, step=0.62, size=14):
    shapes = []
    for i, (title, body) in enumerate(items):
        g = slide.shapes.add_group_shape()
        top = y + i * step
        box(g.shapes, x, top + 0.1, 0.07, step - 0.2, PURPLE if i % 2 == 0 else BLUE)
        paragraphs = [{"text": title, "font": BOLD, "size": size, "space": 0}]
        if body:
            paragraphs.append({"text": body, "size": size - 2.5, "color": MUTED})
        text(g.shapes, x + 0.15, top, w - 0.15, step, paragraphs, anchor=MSO_ANCHOR.MIDDLE)
        shapes.append(g)
    return shapes


def flow(slide, x, y, w, h, labels, gap=0.28, fill=WHITE, size=13):
    """Horizontal process; returns one group per step (arrow included)."""
    each = (w - gap * (len(labels) - 1)) / len(labels)
    groups = []
    for i, value in enumerate(labels):
        g = slide.shapes.add_group_shape()
        left = x + i * (each + gap)
        if i:
            box(g.shapes, left - gap + 0.04, y + h / 2 - 0.1, gap - 0.08, 0.2, PURPLE, shape=MSO_SHAPE.RIGHT_ARROW)
        write(card(g.shapes, left, y, each, h, fill=fill), value, size=size, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BOLD)
        groups.append(g)
    return groups


def pill(shapes, x, y, w, value, fill=LILAC, color=NAVY, h=0.38, size=12):
    return write(card(shapes, x, y, w, h, fill=fill, line=None, radius=0.5), value, size=size, color=color,
                 align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BOLD)


def style_chart(chart, colors):
    chart.font.size, chart.font.name, chart.font.color.rgb = Pt(12), FONT, INK
    chart.has_legend = True
    chart.legend.position, chart.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
    for series, color in zip(chart.series, colors):
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = color
    axis = chart.value_axis
    axis.has_major_gridlines = True
    axis.major_gridlines.format.line.color.rgb = LINE
    axis.tick_labels.number_format, axis.tick_labels.number_format_is_linked = '#,##0,"k"', False
    axis.format.line.fill.background()


# ================================================================ slides
def slide_title():
    s = new_slide(background=NAVY)
    for x, y, d, color in ((9.3, -1.6, 5.6, NAVY2), (10.6, 3.9, 4.6, NAVY2), (11.4, 0.9, 1.5, PURPLE), (9.9, 5.4, 0.7, BLUE)):
        box(s.shapes, x, y, d, d, color, shape=MSO_SHAPE.OVAL)
    for (x1, y1, x2, y2) in ((10.25, 5.75, 12.15, 1.65), (12.15, 1.65, 9.2, 0.7), (10.25, 5.75, 8.9, 6.6)):
        line(s.shapes, x1, y1, x2, y2, color=rgb("3A4C7A"), width=1)
    mark = box(s.shapes, 0.85, 1.05, 0.5, 0.5, PURPLE, shape=MSO_SHAPE.DIAMOND)
    title = text(s.shapes, 0.75, 1.75, 9, 1.3, "BizPilot AI", size=66, color=WHITE, font=BOLD)
    sub = text(s.shapes, 0.8, 3.05, 9.5, 0.6, "AI-Powered Business Setup & Growth Platform", size=26, color=rgb("B9A9FF"))
    tag = text(s.shapes, 0.8, 3.75, 8.3, 0.9, "An Intelligent Platform for Business Planning, Setup, Financial Analysis and Growth.", size=16, color=rgb("C9D2E8"))
    who = text(s.shapes, 0.8, 5.5, 8, 1.2, [
        "Presented by: Kripesh Bhele", "Organization / Institution: [add here]", "Date: [add here]"], size=14, color=WHITE)
    text(s.shapes, 0.8, 6.95, 8, 0.3, "Built by Kripesh Bhele  ·  © 2026. All rights reserved.", size=10, color=GREY)
    animate(s, [(mark, "zoom"), (title, "fade"), (sub, "wipe"), (tag, "fade"), (who, "fade")])
    notes(s, """
Good morning. My project is BizPilot AI, a web platform that helps people set up and grow a business.
It is built for Nepal: amounts are in Nepali rupees and the reference data covers Nepali registration and employment topics.
In the next fifteen to twenty minutes I will explain the problem, show the working application with real screens,
and then explain how it is designed. All screens in this presentation use fictional demonstration data.
Let us start with what the platform is.
""")


def slide_introduction():
    s = new_slide("Introduction", "Overview")
    lead = text(s.shapes, 0.6, 1.35, 6.2, 1.0, "One place where new entrepreneurs and existing business owners plan, set up, analyse and grow a business.", size=19, color=INK)
    items = bullets(s, 0.6, 2.5, 6.2, [
        ("Business setup guidance", "A guided questionnaire and a step-by-step roadmap"),
        ("Financial planning", "Costs, profit, funding gap and break-even"),
        ("Regulatory information", "Only records an administrator has approved"),
        ("Resource planning", "Staff, premises and equipment costs"),
        ("AI-assisted recommendations", "A Gemini advisor that knows the business profile"),
    ], step=0.82, size=15)
    hub = s.shapes.add_group_shape()
    cx, cy = 10.0, 4.1
    around = [("ClipboardList", "Setup", 0, -2.15), ("Calculator", "Finance", 2.15, -0.7), ("ShieldCheck", "Rules", 1.35, 1.85),
              ("Users", "Resources", -1.35, 1.85), ("Bot", "AI advice", -2.15, -0.7)]
    for _, _, dx, dy in around:
        line(hub.shapes, cx, cy, cx + dx, cy + dy, color=LINE, width=2)
    write(box(hub.shapes, cx - 0.95, cy - 0.95, 1.9, 1.9, NAVY, shape=MSO_SHAPE.OVAL), "BizPilot AI", size=17, color=WHITE, font=BOLD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    for name, label, dx, dy in around:
        box(hub.shapes, cx + dx - 0.55, cy + dy - 0.55, 1.1, 1.1, WHITE, PURPLE, MSO_SHAPE.OVAL, width=1.5)
        icon(hub.shapes, name, cx + dx - 0.23, cy + dy - 0.37, 0.46)
        text(hub.shapes, cx + dx - 0.55, cy + dy + 0.08, 1.1, 0.3, label, size=10, align=PP_ALIGN.CENTER, font=BOLD)
    animate(s, [(lead, "fade"), (hub, "zoom")] + [(i, "wipe") for i in items])
    notes(s, """
BizPilot AI is a centralized platform for two kinds of people: someone who wants to start a business, and someone who already runs one.
It brings five things together. First, guidance through a questionnaire and roadmap. Second, financial planning.
Third, regulatory information, which is shown only after an administrator has approved it. Fourth, planning for staff, premises and equipment.
Fifth, an AI advisor built on Google Gemini. It is a planning aid. It does not replace legal, tax or financial advice.
Next, why is this needed?
""")


def slide_problem():
    s = new_slide("Problem Statement", "Overview")
    lead = text(s.shapes, 0.6, 1.3, 11, 0.45, "Common difficulties for new entrepreneurs and small business owners", size=16, color=MUTED)
    cards = []
    for i, (name, title, body) in enumerate([
        ("Search", "Scattered information", "Business information sits in many different sources."),
        ("Scale", "Unclear registration", "It is hard to know which registrations apply."),
        ("Calculator", "Difficult cost estimates", "Startup and monthly costs are easy to underestimate."),
        ("Users", "Complex rules", "Employment and rental rules are difficult to interpret."),
        ("Puzzle", "Too many tools", "Financial planning is spread across spreadsheets and notes."),
        ("Compass", "No central guidance", "There is no single place that says what to do next."),
    ]):
        x, y = 0.6 + (i % 3) * 4.1, 2.0 + (i // 3) * 2.4
        g = s.shapes.add_group_shape()
        card(g.shapes, x, y, 3.9, 2.15)
        box(g.shapes, x + 0.25, y + 0.25, 0.75, 0.75, LILAC, shape=MSO_SHAPE.OVAL)
        icon(g.shapes, name, x + 0.4, y + 0.4, 0.45)
        text(g.shapes, x + 0.2, y + 1.1, 3.5, 1.0, [{"text": title, "font": BOLD, "size": 16}, {"text": body, "size": 12.5, "color": MUTED}])
        cards.append(g)
    animate(s, [(lead, "fade")] + [(c, "fade") for c in cards])
    notes(s, """
These are the difficulties the project addresses. Information about starting a business is scattered. It is not obvious which registrations apply.
Costs are hard to estimate, and people often forget deposits, salaries or contingency. Employment and rental rules are hard to read.
Planning happens across spreadsheets and notes, and nobody tells the owner what to do next.
I am describing these as practical difficulties; I have not run a market survey, so I do not quote statistics.
Next, how BizPilot AI responds to them.
""")


def slide_solution():
    s = new_slide("Proposed Solution", "Overview")
    heads = []
    columns = [
        ("Problems", 0.6, ["Scattered information", "Unclear requirements", "Hard cost estimates", "Separate tools", "No next step"], WHITE),
        ("BizPilot AI", 4.95, ["Centralized information", "Data-driven cost estimation", "Approved regulatory records", "Deterministic calculations", "Business planning", "AI assistance"], LILAC),
        ("Outcomes", 9.3, ["A clear business profile", "An itemised budget", "A compliance checklist", "Profit and funding view", "An editable PDF report"], SKY),
    ]
    for title, x, rows, fill in columns:
        g = s.shapes.add_group_shape()
        card(g.shapes, x, 1.5, 3.45, 5.25, fill=fill)
        text(g.shapes, x, 1.65, 3.45, 0.45, title, size=19, font=BOLD, color=NAVY, align=PP_ALIGN.CENTER)
        each = 4.4 / len(rows)
        for i, row in enumerate(rows):
            write(card(g.shapes, x + 0.2, 2.25 + i * each, 3.05, each - 0.14, fill=WHITE), row, size=13.5, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        heads.append(g)
    arrows = [box(s.shapes, x, 3.85, 0.65, 0.55, PURPLE, shape=MSO_SHAPE.RIGHT_ARROW) for x in (4.18, 8.53)]
    animate(s, [(heads[0], "fade"), (arrows[0], "wipe"), (heads[1], "fade"), (arrows[1], "wipe"), (heads[2], "fade")])
    notes(s, """
The idea is simple: problems go in on the left, the platform is in the middle, and planning outcomes come out on the right.
The platform keeps the business information in one place. It calculates costs from the user's own figures.
It shows regulatory records only after review. All arithmetic is done by normal program code, not by the AI.
The result is a business profile, an itemised budget, a checklist, a financial view and a report that can be edited and downloaded.
Next, the objectives I set for the project.
""")


def slide_objectives():
    s = new_slide("Project Objectives", "Overview")
    cards = [icon_card(s, 0.6 + (i % 2) * 6.15, 1.5 + (i // 2) * 1.33, 5.95, 1.15, name, title, body) for i, (name, title, body) in enumerate([
        ("Rocket", "Simplify business setup", "Guide the owner from idea to a structured plan"),
        ("Database", "Centralize information", "Profile, costs, staff, premises and reports together"),
        ("Calculator", "Estimate expenses", "Startup and operating costs with low and high ranges"),
        ("ShieldCheck", "Explain requirements", "Show approved registration and compliance records"),
        ("Users", "Support resource planning", "Employment and premises assumptions"),
        ("ChartNoAxesCombined", "Project finances", "Profit, funding gap, break-even and scenarios"),
        ("Bot", "AI-assisted advice", "Answers based on the saved business context"),
        ("TrendingUp", "Support growth", "Performance report for existing businesses"),
    ])]
    animate(s, [(c, "fade") for c in cards])
    notes(s, """
I set eight objectives. Simplify setup, centralize information, estimate expenses, and explain requirements.
Then support resource planning, project the finances, give AI-assisted advice and support growth for existing businesses.
Each of these maps to a module that you will see shortly. Before the modules, let us look at who uses the system.
""")


def slide_roles():
    s = new_slide("Target Users and System Roles", "Overview")
    groups = []
    for i, (name, title, who, can) in enumerate([
        ("Lightbulb", "Entrepreneur", "Wants to start a business", ["Questionnaire about the idea", "Costs, staff, premises, finance", "Startup and feasibility report", "AI advisor and plan draft"]),
        ("Store", "Existing Business Owner", "Already runs a business", ["Questionnaire about performance", "Revenue and expense analysis", "Performance and growth report", "AI advisor and plan draft"]),
        ("Lock", "Administrator", "Runs the platform", ["Separate admin dashboard", "Manage users and roles", "Import and approve reference data", "Analytics and activity logs"]),
    ]):
        x = 0.6 + i * 4.1
        g = s.shapes.add_group_shape()
        card(g.shapes, x, 1.45, 3.9, 4.55)
        box(g.shapes, x + 1.5, 1.7, 0.9, 0.9, NAVY, shape=MSO_SHAPE.OVAL)
        icon(g.shapes, f"{name}_white", x + 1.7, 1.9, 0.5)
        text(g.shapes, x, 2.7, 3.9, 0.75, [{"text": title, "font": BOLD, "size": 17, "space": 0}, {"text": who, "size": 12, "color": MUTED}], align=PP_ALIGN.CENTER)
        for j, item in enumerate(can):
            pill(g.shapes, x + 0.25, 3.6 + j * 0.56, 3.4, item, fill=LILAC if i < 2 else SKY, h=0.44, size=12)
        groups.append(g)
    rule = write(card(s.shapes, 0.6, 6.2, 12.1, 0.7, fill=NAVY, line=None),
                 "The server decides the role and checks permission on every request. Owners see only their own business data.",
                 size=14, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    animate(s, [(g, "fade") for g in groups] + [(rule, "wipe")])
    notes(s, """
There are three roles. An entrepreneur and an existing owner share the same tools, but get different questions and a different report.
The administrator has a completely separate dashboard and does not use the business workspace.
The important technical point is at the bottom. The browser never decides the role. The server does, and it checks every request.
A normal user who types the admin address sees an access-denied page, and the admin API answers with status 403.
Now, the list of features.
""")


def slide_features():
    s = new_slide("Major System Features", "The product")
    features = [
        ("Lock", "Authentication", "full"), ("LayoutDashboard", "User dashboard", "full"), ("Database", "Admin dashboard", "full"),
        ("ClipboardList", "Setup wizard", "full"), ("Building2", "Business profiles", "full"), ("Wallet", "Cost management", "full"),
        ("ShieldCheck", "Registration & compliance", "part"), ("Users", "Employment planning", "part"), ("MapPin", "Premises & rent", "part"),
        ("Calculator", "Financial planning", "full"), ("FileText", "Reports and PDF", "full"), ("Briefcase", "Business plan draft", "part"),
        ("Bot", "AI business advisor", "full"), ("Upload", "Excel import & approval", "full"), ("Bell", "Notifications", "part"),
    ]
    rows = []
    for r in range(5):
        row = []
        for c in range(3):
            name, title, state = features[r * 3 + c]
            x, y = 0.6 + c * 4.1, 1.35 + r * 1.03
            g = s.shapes.add_group_shape()
            card(g.shapes, x, y, 3.9, 0.88)
            icon(g.shapes, name, x + 0.18, y + 0.22, 0.44)
            text(g.shapes, x + 0.72, y + 0.1, 2.3, 0.68, title, size=13.5, font=BOLD, anchor=MSO_ANCHOR.MIDDLE)
            box(g.shapes, x + 3.45, y + 0.33, 0.22, 0.22, GREEN if state == "full" else AMBER, shape=MSO_SHAPE.OVAL)
            row.append(g)
        rows.append(row)
    legend = s.shapes.add_group_shape()
    for x, color, value in ((3.9, GREEN, "Implemented and tested"), (7.0, AMBER, "Partly implemented (explained on its slide)")):
        box(legend.shapes, x, 6.66, 0.18, 0.18, color, shape=MSO_SHAPE.OVAL)
        text(legend.shapes, x + 0.25, 6.58, 4.6, 0.35, value, size=12, color=MUTED)
    animate(s, [(row, "fade") for row in rows] + [(legend, "fade")])
    notes(s, """
This is the module list, taken from the source code. Green means implemented and tested. Amber means partly implemented, and I will be honest about each one.
Registration depends on records an administrator approves. Employment and premises calculate from the owner's own figures, and statutory rules are shown as reference text.
The business plan draft is filled from a template, not written by AI. Notifications are inside the application only; there is no email or SMS reminder.
Let us follow a user through the system.
""")


def slide_user_journey():
    s = new_slide("Registration and Personalized Dashboard", "The product")
    steps = flow(s, 0.6, 1.3, 12.1, 0.62, ["Register and choose a role", "Answer guided questions", "Business profile saved", "Personalized dashboard"], gap=0.4)
    fields = []
    for i, value in enumerate(["Business type", "Industry", "Location", "Budget and capital", "Objectives", "Expected employees"]):
        fields.append(pill(s.shapes, 0.6, 2.6 + i * 0.52, 2.5, value, h=0.42, size=12.5))
    label = text(s.shapes, 0.6, 2.15, 2.6, 0.35, "Information collected", size=13, font=BOLD)
    shot = screenshot(s, "user_dashboard", 3.55, 2.45, 7.9, crop_bottom=0.0)
    shot_note = text(s.shapes, 11.6, 3.1, 1.3, 2.6, ["Greeting and business details", "Money figures from the user's inputs", "Roadmap and risks"], size=11.5, color=MUTED, space=14)
    animate(s, [(g, "wipe") for g in steps] + [([label] + fields, "fade"), (shot, "zoom"), (shot_note, "fade")])
    notes(s, """
A visitor registers and says whether they are starting a business or already own one. They answer the guided questions, and the answers are saved as a business profile.
The dashboard is built from that profile. Here you see a demonstration cafe. The header shows the business, type, industry and district.
The cards show startup investment, monthly costs, revenue, capital, funding gap and profit, all calculated from this user's inputs.
Below are a roadmap and the risks found, for example that the stated budget is larger than the capital reported.
If setup is incomplete, the dashboard asks the user to finish it. Next, the administrator's side.
""")


def slide_admin():
    s = new_slide("Administrator Dashboard", "The product")
    shot = screenshot(s, "admin_dashboard", 0.65, 1.65, 7.9)
    analytics = screenshot(s, "admin_analytics", 8.85, 1.65, 3.85)
    caption = text(s.shapes, 8.8, 3.95, 4.0, 0.3, "Analytics page", size=11, color=MUTED, align=PP_ALIGN.CENTER)
    items = bullets(s, 8.85, 4.3, 3.9, [
        ("Users and businesses", "Totals, active, inactive, new"),
        ("Charts", "Growth, roles, industry, type, location"),
        ("Management", "Users, businesses, roles, status"),
        ("Data and logs", "Pending approvals, activity"),
    ], step=0.66, size=13)
    foot = text(s.shapes, 0.6, 6.45, 7.9, 0.5, "Figures are counted from the database at the time of viewing. The values shown here come from a demonstration database.", size=11.5, color=MUTED)
    animate(s, [(shot, "zoom"), (analytics, "fade"), (caption, "fade")] + [(i, "wipe") for i in items] + [(foot, "fade")])
    notes(s, """
When an administrator signs in, they see a different application: the admin control centre, with its own sidebar.
The overview counts users, active and inactive accounts, administrators, businesses, new registrations and completed setups.
There are charts for user growth by day, week or month, users by role, businesses by industry, type and location, and platform activity.
The administrator can search users, activate or deactivate them and, with super-administrator rights, change roles. Businesses are view only.
The numbers on screen are real counts from the demonstration database; nothing is typed in by hand. Next, how a business profile is created.
""")


def slide_wizard():
    s = new_slide("Business Setup Wizard", "The product")
    items = bullets(s, 0.6, 1.4, 4.3, [
        ("1. Your business", "Name, type, industry, legal structure"),
        ("2. Location and premises", "Province, district, rented or owned"),
        ("3. Products and customers", "Offer, customers, competitors"),
        ("4. Money, people and equipment", "Budget, capital, staff, revenue"),
        ("5. Concerns and goals", "Challenges, objectives, launch date"),
    ], step=0.82, size=14.5)
    shot = screenshot(s, "setup_wizard", 5.25, 1.7, 7.45)
    facts = text(s.shapes, 5.2, 6.1, 7.55, 0.8, [
        "Questions change with the journey and industry. Progress is saved and can be resumed.",
        "Answers fill the profile, premises and finance records that drive the roadmap and recommendations."], size=12.5, color=MUTED)
    animate(s, [(shot, "fade")] + [(i, "wipe") for i in items] + [(facts, "fade")])
    notes(s, """
The wizard has five groups of questions. It is configuration driven, so questions can be added in one file without changing the screens.
New and existing businesses are asked different things, and some questions appear only for certain industries, for example seating for hospitality.
Users can save and come back later. When they finish, the answers update the business profile, premises and financial records.
If a required answer is missing, the application jumps to that section and marks the box in red. Next, costs.
""")


def slide_costs():
    s = new_slide("Business Cost Management", "The product")
    shot = screenshot(s, "costs", 0.65, 1.65, 6.3)
    data = CategoryChartData()
    data.categories = ["Assets and equipment", "Premises and infrastructure"]
    data.add_series("Low estimate", (244000, 250000))
    data.add_series("High estimate", (356000, 350000))
    title = text(s.shapes, 7.3, 1.3, 5.4, 0.35, "Startup cost by category, NPR (demonstration data)", size=12.5, font=BOLD)
    chart = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(7.2), Inches(1.65), Inches(5.6), Inches(2.6), data)
    style_chart(chart.chart, [rgb("A897FF"), PURPLE])
    chart.chart.category_axis.reverse_order = True
    formula = write(card(s.shapes, 7.3, 4.45, 5.4, 0.62, fill=NAVY, line=None), "Line total = quantity × unit cost (low, typical, high)", size=13.5, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    cats = s.shapes.add_group_shape()
    for i, value in enumerate(["Startup", "Operating", "Assets and equipment", "Premises", "Technology", "Marketing and sales", "Transport and logistics", "Legal and professional", "Employee benefits", "Utilities", "Expansion"]):
        pill(cats.shapes, 7.3 + (i % 2) * 2.75, 5.22 + (i // 2) * 0.3, 2.65, value, h=0.26, size=10)
    foot = text(s.shapes, 0.6, 5.55, 6.4, 1.3, [
        "Each item is one-off (startup) or monthly.",
        "Items can be typed in, or added from an approved price list; the source of each figure is recorded."], size=13, color=MUTED, space=8)
    animate(s, [(shot, "fade"), ([title, chart], "wipe"), (formula, "fade"), (cats, "fade"), (foot, "fade")])
    notes(s, """
The owner records each cost with a category, a quantity and a low, typical and high unit cost, marked as one-off or monthly.
The line total is quantity multiplied by unit cost. There are eleven categories.
Items can be entered by hand or added from the price list, but only from records an administrator has approved, and the source is stored with the item.
The chart is an editable PowerPoint chart built from the demonstration cafe's figures. Next, registration requirements.
""")


def slide_registration():
    s = new_slide("Registration and Regulatory Management", "The product")
    items = bullets(s, 0.6, 1.35, 4.5, [
        ("Company incorporation", "Fee records by capital band"),
        ("Firm registration", "Sole proprietorship and partnership"),
        ("Tax registration", "Shown where approved records apply"),
        ("Local and sector permits", "Checklist reminder to confirm locally"),
        ("Renewals and fees", "Shown as records; no automatic renewal tracking"),
    ], step=0.74, size=14)
    shot = screenshot(s, "compliance", 6.1, 1.65, 6.55)
    chips = []
    for i, value in enumerate(["Source and link", "Authority", "Effective date", "Last verified", "Approval status"]):
        chips.append(pill(s.shapes, 0.6 + i * 1.75, 5.48, 1.65, value, fill=SKY, size=11.5))
    warn = write(card(s.shapes, 0.6, 5.95, 12.1, 0.85, fill=rgb("FFF6E5"), line=rgb("F0C36A")), [
        "Only approved records are shown. A registration record cannot be approved without an authority and a source link.",
        "Every requirement must still be confirmed with the relevant authority; this is not legal advice."],
        size=13, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space=0)
    animate(s, [(shot, "fade")] + [(i, "wipe") for i in items] + [(chips, "fade"), (warn, "fade")])
    notes(s, """
This module helps the owner see what may be required: company incorporation, firm registration, tax registration and permits.
The content comes from reference records, not from the AI. A record is shown only after an administrator approves it, and it carries its source, authority and dates.
The owner can build a starter checklist, set due dates and tick tasks off. Permits and renewals are not tracked automatically.
The approvals in these screenshots were made for demonstration only. Real use needs a qualified person to verify each record against official sources.
Next, staff and premises.
""")


def slide_employment_premises():
    s = new_slide("Employment and Premises Planning", "The product")
    panels = []
    for i, (title, name, shot_name, calculated, reference) in enumerate([
        ("Employment planning", "Users", "staff", ["Positions and head count", "Monthly salary", "Benefits and overtime (your figures)", "Total monthly employment cost"],
         "Working hours, leave, overtime law, minimum wage and Social Security Fund appear as approved reference records, not calculations."),
        ("Premises planning", "MapPin", "premises", ["Rent and security deposit", "Utilities and maintenance", "Rental tax (your own figure)", "Owned premises: rent excluded"],
         "Annual rent increase is saved but not yet used in calculations. Rental tax is not computed from tax law."),
    ]):
        x = 0.6 + i * 6.15
        g = s.shapes.add_group_shape()
        card(g.shapes, x, 1.3, 5.95, 5.65)
        icon(g.shapes, name, x + 0.25, 1.48, 0.42)
        text(g.shapes, x + 0.8, 1.45, 4.9, 0.45, title, size=17, font=BOLD)
        for j, value in enumerate(calculated):
            pill(g.shapes, x + 0.25 + (j % 2) * 2.75, 2.05 + (j // 2) * 0.48, 2.65, value, h=0.4, size=10.5)
        text(g.shapes, x + 0.2, 6.15, 5.55, 0.75, reference, size=11.5, color=MUTED)
        panels.append((g, screenshot(s, shot_name, x + 0.55, 3.35, 4.85)))
    animate(s, [([panels[0][0], panels[0][1]], "fade"), ([panels[1][0], panels[1][1]], "fade")])
    notes(s, """
On the left is employment planning. The owner lists positions, numbers and salaries, with benefits and overtime as their own figures.
The application adds them into the monthly cost. It does not calculate statutory items such as Social Security Fund contributions by itself; those rules are shown from approved records.
On the right is premises planning: rent, deposit, utilities, maintenance and rental tax. If the premises are owned, rent and deposit are excluded.
One honest limitation: the yearly rent increase is stored but not yet used. All these amounts feed the financial engine, which is next.
""")


def slide_finance():
    s = new_slide("Financial Planning and Analysis", "The product")
    metrics = []
    for i, (label, value) in enumerate([("Startup investment", "NPR 8,26,000"), ("Monthly expenses", "NPR 1,35,500"), ("Funding gap", "NPR 26,000"), ("Break-even revenue", "NPR 1,35,500")]):
        g = s.shapes.add_group_shape()
        x = 0.6 + i * 3.08
        card(g.shapes, x, 1.3, 2.9, 1.05)
        text(g.shapes, x + 0.15, 1.38, 2.6, 0.9, [{"text": label, "size": 12, "color": MUTED}, {"text": value, "size": 22, "font": BOLD, "color": NAVY}])
        metrics.append(g)
    data = CategoryChartData()
    data.categories = ["Conservative", "Expected", "Optimistic"]
    data.add_series("Revenue", (220000, 350000, 450000))
    data.add_series("Monthly cost", (135500, 131500, 127500))
    data.add_series("Profit", (84500, 218500, 322500))
    title = text(s.shapes, 0.6, 2.55, 7, 0.35, "Monthly scenarios, NPR (illustrative demonstration data)", size=13, font=BOLD)
    chart = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.55), Inches(2.9), Inches(7.2), Inches(4.05), data)
    style_chart(chart.chart, [NAVY2, rgb("F0A64B"), PURPLE])
    formulae = bullets(s, 8.15, 2.6, 4.55, [
        ("Startup = items + deposit", "plus a contingency percentage"),
        ("Monthly = operating + staff + premises + variable", ""),
        ("Profit = revenue − monthly cost", ""),
        ("Funding gap = required − capital", "never below zero"),
        ("Break-even = fixed ÷ (1 − variable ÷ revenue)", ""),
    ], step=0.64, size=12.5)
    rule = write(card(s.shapes, 8.15, 5.95, 4.55, 0.95, fill=NAVY, line=None), "Calculated by program code using exact decimal arithmetic. The AI never does the arithmetic.",
                 size=13, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    animate(s, [(m, "fade") for m in metrics] + [([title, chart], "wipe")] + [(f, "fade") for f in formulae] + [(rule, "zoom")])
    notes(s, """
The financial engine is the core of the system. It takes cost items, staff, premises and revenue assumptions and produces the totals.
For the demonstration cafe, the startup investment is about 8.26 lakh rupees, monthly expenses about 1.36 lakh and the funding gap 26 thousand.
The chart compares conservative, expected and optimistic cases; these depend on the low and high revenue the owner enters.
Cash flow is limited to monthly net profit and the closing cash after the first month; there is no multi-year projection yet.
The key design decision: arithmetic is done in ordinary code with decimal numbers, so results are repeatable. Next, the AI features.
""")


def slide_ai():
    s = new_slide("AI Business Advisor and Business Plan", "The product")
    shot = screenshot(s, "advisor", 0.65, 1.65, 7.2)
    how = text(s.shapes, 8.15, 1.3, 4.6, 0.35, "How an answer is produced", size=13.5, font=BOLD)
    chain = []
    for i, value in enumerate(["Question + business profile", "Server calculations + approved records", "Google Gemini", "Answer, with a note on unverified figures"]):
        g = s.shapes.add_group_shape()
        if i:
            box(g.shapes, 10.3, 1.7 + i * 0.72 - 0.2, 0.3, 0.18, PURPLE, shape=MSO_SHAPE.DOWN_ARROW)
        write(card(g.shapes, 8.15, 1.7 + i * 0.72, 4.55, 0.5, fill=LILAC if i == 2 else WHITE), value, size=12.5, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BOLD)
        chain.append(g)
    done = write(card(s.shapes, 8.15, 4.65, 4.55, 1.15, fill=rgb("EAF7F1"), line=rgb("9AD6BB")), [
        {"text": "Implemented", "font": BOLD, "color": GREEN}, "Chat with history, daily limit, AI recommendations section in reports"], size=12)
    part = write(card(s.shapes, 8.15, 5.92, 4.55, 1.05, fill=rgb("FFF6E5"), line=rgb("F0C36A")), [
        {"text": "Partial or not done", "font": BOLD, "color": AMBER}, "Plan draft is template-filled, not AI-written. No market research data."], size=12)
    foot = text(s.shapes, 0.6, 6.05, 7.3, 0.8, "AI suggestions are not verified advice. Questions and business details are sent to Google Gemini, and users are told this at registration.", size=12, color=MUTED)
    animate(s, [(shot, "fade"), (how, "fade")] + [(g, "wipedown") for g in chain] + [(done, "fade"), (part, "fade"), (foot, "fade")])
    notes(s, """
The advisor is a chat that already knows the business. The server sends Gemini the question, the profile, the calculated figures and relevant approved records.
The system instructions tell the model not to invent official requirements. A simple check adds a note when an answer contains figures that were not supplied; it is a safeguard, not a guarantee.
Reports can include an AI recommendations section, clearly labelled as AI. The separate plan draft is filled from a template and edited by the owner.
If Gemini is not configured or the quota is used up, the user sees a clear message and the rest of the application keeps working.
Next, where the reference records come from.
""")


def slide_import():
    s = new_slide("Excel Data Import and Approval Workflow", "The product")
    top = flow(s, 0.6, 1.35, 12.1, 0.85, ["Excel upload (.xlsx)", "Worksheet detection", "Data extraction", "Validation"], gap=0.45)
    turn = box(s.shapes, 11.05, 2.28, 0.3, 0.42, PURPLE, shape=MSO_SHAPE.DOWN_ARROW)
    bottom = []
    labels = ["Duplicate and change detection", "Administrator review", "Approve or reject", "Used by the application"]
    each = (12.1 - 0.45 * 3) / 4
    for i, value in enumerate(labels):  # right to left
        g = s.shapes.add_group_shape()
        x = 0.6 + (3 - i) * (each + 0.45)
        if i:
            box(g.shapes, x + each + 0.05, 3.03, 0.35, 0.22, PURPLE, shape=MSO_SHAPE.LEFT_ARROW)
        write(card(g.shapes, x, 2.72, each, 0.85, fill=LILAC if i else WHITE), value, size=13, font=BOLD, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        bottom.append(g)
    shot = screenshot(s, "data_management", 0.65, 4.2, 4.75)
    facts = bullets(s, 5.75, 3.85, 3.45, [
        ("Provenance", "Worksheet, row and original values"), ("Source", "Source name, link, authority"),
        ("Status", "Pending, approved, rejected, expired"), ("Dates", "Effective and last verified"),
    ], step=0.76, size=13.5)
    checks = write(card(s.shapes, 9.45, 3.95, 3.25, 2.95, fill=WHITE), [
        {"text": "Quality and safety checks", "font": BOLD, "size": 13.5},
        "Four sheets: Items, Registration fees, Employment rules, Premises rules",
        "Preview before anything is saved", "10 MB and 5,000 rows per sheet limits",
        "Nothing is approved automatically", "A newer approval expires the old version"], size=12, space=6)
    animate(s, [(g, "wipe") for g in top] + [(turn, "wipedown")] + [(g, "fade") for g in bottom] + [(shot, "fade")] + [(f, "fade") for f in facts] + [(checks, "fade")])
    notes(s, """
This is an important technical feature. An administrator uploads an Excel workbook. The system reads four known worksheets with openpyxl.
It validates each row, flags duplicates, and compares with earlier imports to find new, changed and unchanged rows. A preview is shown before anything is saved.
Imported rows wait as Pending Review. A person checks each source and approves or rejects it, with a comment. Only approved records reach users and the AI.
Every record keeps its worksheet, row number and original values, so any figure can be traced back. Next, the design diagrams, starting with use cases.
""")


def slide_use_case():
    s = new_slide("UML Use Case Diagram", "Technical design")
    system = s.shapes.add_group_shape()
    box(system.shapes, 2.55, 1.2, 8.65, 5.8, WHITE, NAVY, width=1.5)
    text(system.shapes, 6.0, 1.22, 5.1, 0.3, "«system» BizPilot AI", size=12, font=BOLD, color=NAVY, align=PP_ALIGN.RIGHT)

    ya = {name: 1.45 + i * 0.46 for i, name in enumerate([
        "Register", "Sign in", "Reset password", "Set up business profile", "View personal dashboard", "Estimate business costs",
        "Plan employment and premises", "Perform financial planning", "View registration records", "Draft business plan", "Consult AI advisor", "Generate report"])}
    AX, AW, H = 3.55, 2.6, 0.37

    def case(shapes, x, y, w, value, fill=LILAC):
        write(box(shapes, x, y - H / 2, w, H, fill, PURPLE, MSO_SHAPE.OVAL), value, size=10.5, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0)

    def actor(shapes, cx, cy, name, color=NAVY):
        box(shapes, cx - 0.11, cy - 0.42, 0.22, 0.22, WHITE, color, MSO_SHAPE.OVAL, width=1.75)
        for x1, y1, x2, y2 in ((cx, cy - 0.2, cx, cy + 0.12), (cx - 0.22, cy - 0.08, cx + 0.22, cy - 0.08), (cx, cy + 0.12, cx - 0.18, cy + 0.42), (cx, cy + 0.12, cx + 0.18, cy + 0.42)):
            line(shapes, x1, y1, x2, y2, color=color, width=1.75)
        text(shapes, cx - 0.7, cy + 0.44, 1.4, 0.45, name, size=10.5, font=BOLD, align=PP_ALIGN.CENTER, margin=0)

    def stereotype(shapes, x, y, value):
        text(shapes, x, y, 0.95, 0.24, value, size=9, color=MUTED, align=PP_ALIGN.CENTER, margin=0)

    visitor = s.shapes.add_group_shape()
    for name in ("Register", "Sign in", "Reset password"):
        case(visitor.shapes, AX, ya[name], AW, name, SKY)
        line(visitor.shapes, 1.8, 1.95, AX, ya[name])
    actor(visitor.shapes, 1.6, 1.9, "Visitor")

    business = s.shapes.add_group_shape()
    for name in list(ya)[3:]:
        case(business.shapes, AX, ya[name], AW, name)
        line(business.shapes, 2.3, 4.55, AX, ya[name])
    actor(business.shapes, 2.05, 4.55, "Business user")
    for cy, name in ((3.45, "Entrepreneur"), (5.7, "Existing Business Owner")):
        actor(business.shapes, 0.75, cy, name)
        line(business.shapes, 1.05, cy, 1.78, 4.4 if cy < 4.55 else 4.75, color=NAVY, head="arrow", arrow=False)
        angle = 1 if cy < 4.55 else -1
        tri = box(business.shapes, 1.67, (4.4 if cy < 4.55 else 4.75) - 0.09, 0.19, 0.17, WHITE, NAVY, MSO_SHAPE.ISOSCELES_TRIANGLE)
        tri.rotation = 90 + angle * 38

    included = s.shapes.add_group_shape()
    refs_y, ai_y = ya["Draft business plan"], ya["Generate report"]
    case(included.shapes, 6.75, refs_y, 1.95, "Load approved references", WHITE)
    line(included.shapes, AX + AW - 0.05, ya["Consult AI advisor"] - 0.12, 6.8, refs_y + 0.1, color=MUTED, dash=True, arrow=True, head="arrow")
    stereotype(included.shapes, 6.3, 5.8, "«include»")
    case(included.shapes, 6.75, ai_y, 1.95, "Add AI recommendations", WHITE)
    line(included.shapes, 6.75, ai_y, AX + AW, ai_y, color=MUTED, dash=True, arrow=True, head="arrow")
    stereotype(included.shapes, 5.98, ai_y - 0.25, "«extend»")

    yc = {name: 2.35 + i * 0.52 for i, name in enumerate(["View admin analytics", "Manage users and roles", "View businesses", "Import Excel workbook", "Approve or reject records", "View activity logs"])}
    admin = s.shapes.add_group_shape()
    for name, y in yc.items():
        case(admin.shapes, 8.95, y, 2.1, name, SKY)
        line(admin.shapes, 11.05, y, 12.05, 3.5)
    line(admin.shapes, AX + AW, ya["Sign in"], 12.3, ya["Sign in"])
    line(admin.shapes, 12.3, ya["Sign in"], 12.3, 3.05)
    check_y = yc["Import Excel workbook"]
    case(admin.shapes, 6.55, check_y, 1.75, "Validate and detect duplicates", WHITE)
    line(admin.shapes, 8.95, check_y, 8.3, check_y, color=MUTED, dash=True, arrow=True, head="arrow")
    stereotype(admin.shapes, 8.15, check_y - 0.27, "«include»")
    actor(admin.shapes, 12.3, 3.5, "Administrator")

    gemini = s.shapes.add_group_shape()
    line(gemini.shapes, AX + AW, ya["Consult AI advisor"], 12.0, 5.95)
    line(gemini.shapes, 8.7, ai_y, 12.0, 6.2)
    actor(gemini.shapes, 12.3, 5.9, "Gemini AI «external»", color=BLUE)

    animate(s, [(system, "fade"), (visitor, "fade"), (business, "fade"), (included, "fade"), (admin, "fade"), (gemini, "fade")], on_click=True)
    notes(s, """
This is the use case diagram. Please click to build it actor by actor.
First the visitor, who can register, sign in and reset a password. Second the business user. Entrepreneur and Existing Business Owner are specialisations of it, shown with the hollow triangle, so they share these use cases.
Third the included and extended cases: consulting the advisor always loads approved references, and a report can optionally be extended with AI recommendations.
Fourth the administrator, who also signs in, and whose Excel import always includes validation and duplicate detection. Last, Gemini as an external actor.
Next, how these are built.
""")


def slide_architecture():
    s = new_slide("System Architecture", "Technical design")
    layers = [
        ("Presentation", ["React 18 + Vite 6", "Tailwind CSS", "React Router 7", "Chart.js", "Axios"], SKY),
        ("Application / API", ["Django 5.2", "Django REST Framework", "Expiring token auth", "Role permissions", "Rate limits"], LILAC),
        ("Business logic", ["Questionnaire and roadmap", "Finance engine", "Approved-record matching", "Reports and PDF", "AI advisor service"], SKY),
        ("Data management", ["Excel upload", "openpyxl parser", "Validation and duplicates", "Admin approval"], LILAC),
        ("Database (Django ORM)", ["Users and profiles", "Businesses and costs", "Reference records", "Import batches", "Plans and reports"], SKY),
    ]
    groups = []
    for i, (name, chips, fill) in enumerate(layers):
        g = s.shapes.add_group_shape()
        y = 1.22 + i * 1.14
        if i:
            line(g.shapes, 4.9, y - 0.3, 4.9, y, color=NAVY, width=2, both=True)
        card(g.shapes, 0.6, y, 9.3, 0.84, fill=fill, radius=0.1)
        text(g.shapes, 0.72, y, 1.75, 0.84, name, size=13, font=BOLD, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
        each = 7.3 / len(chips)
        for j, chip in enumerate(chips):
            write(card(g.shapes, 2.5 + j * each, y + 0.13, each - 0.1, 0.58), chip, size=11, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.03)
        groups.append(g)
    labels = s.shapes.add_group_shape()
    text(labels.shapes, 5.05, 2.05, 3.0, 0.3, "HTTPS / JSON, token", size=10, color=MUTED)

    external = s.shapes.add_group_shape()
    write(card(external.shapes, 10.85, 3.5, 1.85, 0.85, fill=NAVY, line=None), ["Google Gemini API", {"text": "External AI service", "size": 9.5}], size=12, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BOLD, space=0)
    line(external.shapes, 9.9, 3.92, 10.85, 3.92, color=NAVY, width=2, both=True)
    text(external.shapes, 9.92, 3.6, 0.95, 0.28, "HTTPS", size=10, color=MUTED, align=PP_ALIGN.CENTER)
    write(card(external.shapes, 10.85, 2.36, 1.85, 0.85, fill=WHITE, line=GREY, dash=True), ["SMTP e-mail", {"text": "Supported, not set up", "size": 9.5}], size=12, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BOLD, space=0)
    line(external.shapes, 9.9, 2.78, 10.85, 2.78, color=GREY, dash=True, arrow=True)

    database = s.shapes.add_group_shape()
    write(box(database.shapes, 10.85, 5.65, 1.85, 0.6, NAVY2, shape=MSO_SHAPE.CAN), "SQLite (in use)", size=11.5, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BOLD)
    write(box(database.shapes, 10.85, 6.35, 1.85, 0.6, WHITE, GREY, MSO_SHAPE.CAN, dash=True), "PostgreSQL (untested)", size=10, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    line(database.shapes, 9.9, 6.0, 10.85, 5.95, color=NAVY, width=2, both=True)
    line(database.shapes, 9.9, 6.2, 10.85, 6.65, color=GREY, dash=True)
    legend = text(s.shapes, 10.8, 1.25, 1.95, 0.9, ["Solid: working connection", "Dashed: supported, not in use"], size=10, color=MUTED)
    animate(s, [(groups[0], "wipedown"), ([groups[1], labels], "wipedown"), (groups[2], "wipedown"), (groups[3], "wipedown"),
                ([groups[4], database], "wipedown"), ([external, legend], "fade")], on_click=True)
    notes(s, """
This is the architecture as it exists in the code. Please click to reveal it layer by layer.
The presentation layer is a React single-page application. It talks to the API over JSON with a token that expires.
The API layer is Django REST Framework, which authenticates, checks the role and limits request rates.
The logic layer holds the questionnaire, finance engine, record matching, reports and the AI service.
The data layer handles Excel import and approval. Everything is stored through the Django ORM; SQLite is used now, and PostgreSQL is supported by configuration but not yet tested.
Gemini is the only external service in use. Next, the technology list.
""")


def slide_stack():
    s = new_slide("Technology Stack and Tools", "Technical design")
    groups = []
    for i, (title, items) in enumerate([
        ("Frontend", [("react", "React 18"), ("vite", "Vite 6"), ("tailwindcss", "Tailwind CSS"), ("javascript", "JavaScript"), ("reactrouter", "React Router"), ("chartdotjs", "Chart.js")]),
        ("Backend and data", [("python", "Python 3.13"), ("django", "Django 5.2"), (None, "Django REST Framework"), (None, "openpyxl"), (None, "ReportLab (PDF)"), ("sqlite", "SQLite")]),
        ("AI, quality and tools", [("googlegemini", "Google Gemini"), ("vitest", "Vitest"), (None, "Django tests"), (None, "Playwright + axe"), (None, "VS Code"), ("postgresql", "PostgreSQL (ready)")]),
    ]):
        x = 0.6 + i * 4.1
        g = s.shapes.add_group_shape()
        card(g.shapes, x, 1.3, 3.9, 4.75)
        text(g.shapes, x, 1.42, 3.9, 0.4, title, size=16, font=BOLD, color=NAVY, align=PP_ALIGN.CENTER)
        for j, (logo, label) in enumerate(items):
            y = 1.98 + j * 0.66
            card(g.shapes, x + 0.2, y, 3.5, 0.55, fill=PAPER)
            if logo and (ICONS / f"brand_{logo}.png").exists():
                icon(g.shapes, f"brand_{logo}", x + 0.36, y + 0.11, 0.33)
            else:
                box(g.shapes, x + 0.43, y + 0.18, 0.19, 0.19, PURPLE, shape=MSO_SHAPE.DIAMOND)
            text(g.shapes, x + 0.85, y, 2.8, 0.55, label, size=13, anchor=MSO_ANCHOR.MIDDLE)
        groups.append(g)
    tests = write(card(s.shapes, 0.6, 6.25, 12.1, 0.68, fill=NAVY, line=None),
                  "Verified: 61 backend tests  ·  25 frontend tests  ·  23 browser journeys  ·  automated accessibility scan clean",
                  size=15, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=BOLD)
    animate(s, [(g, "fade") for g in groups] + [(tests, "wipe")])
    notes(s, """
The frontend uses React, Vite, Tailwind, React Router and Chart.js. The backend uses Python, Django and Django REST Framework, with openpyxl for Excel and ReportLab for PDF files.
Pandas appears in the requirements file but the importer does not actually use it, so I have not listed it.
The AI is Google Gemini. Quality is checked with Django tests, Vitest and browser journeys using Playwright with an accessibility scan.
These tests passed on a Windows laptop; Linux, PostgreSQL and load testing are still to be done. Finally, benefits and future work.
""")


def slide_conclusion():
    s = new_slide("Benefits, Future Scope and Conclusion", "Wrap-up")
    panels = []
    for i, (title, name, items) in enumerate([
        ("Benefits", "CircleCheck", ["Centralized business planning", "Better financial visibility", "Easier access to information", "Structured regulatory guidance", "Less manual data handling", "AI-assisted decision support"]),
        ("Future scope", "Rocket", ["More verified government data", "More countries and jurisdictions", "Market research and monitoring", "Advanced forecasting", "External integrations and mobile app", "More capable AI recommendations"]),
    ]):
        x = 0.6 + i * 6.15
        g = s.shapes.add_group_shape()
        card(g.shapes, x, 1.3, 5.95, 3.55)
        icon(g.shapes, name, x + 0.25, 1.46, 0.42)
        text(g.shapes, x + 0.8, 1.43, 4.8, 0.45, title, size=18, font=BOLD)
        for j, item in enumerate(items):
            pill(g.shapes, x + 0.25, 2.02 + j * 0.45, 5.45, item, fill=LILAC if i == 0 else SKY, h=0.38, size=12.5)
        panels.append(g)
    quote = write(card(s.shapes, 0.6, 5.05, 12.1, 0.95, fill=NAVY, line=None),
                  "“BizPilot AI aims to make business planning, setup, and growth more accessible through centralized data, intelligent assistance, and structured financial analysis.”",
                  size=16, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.2)
    thanks = text(s.shapes, 0.6, 6.1, 12.1, 0.9, [{"text": "Thank you", "size": 30, "font": BOLD, "color": PURPLE, "space": 0},
                                                  {"text": "Questions and discussion  ·  Built by Kripesh Bhele", "size": 12, "color": MUTED}], align=PP_ALIGN.CENTER, space=0)
    animate(s, [(panels[0], "fade"), (panels[1], "fade"), (quote, "wipe"), (thanks, "zoom")])
    notes(s, """
To summarise the benefits: one place for planning, clearer finances, structured information and AI support.
The next steps are verifying more official data, more jurisdictions, better forecasting and monitoring, integrations, a mobile application and stronger AI recommendations. None of these exist yet.
Before public launch the project also needs a legal review of the privacy notice, verified reference data, and hosting with monitoring.
BizPilot AI aims to make business planning, setup and growth more accessible. Thank you. I am happy to take questions.
""")


def build():
    for make in (slide_title, slide_introduction, slide_problem, slide_solution, slide_objectives, slide_roles, slide_features,
                 slide_user_journey, slide_admin, slide_wizard, slide_costs, slide_registration, slide_employment_premises,
                 slide_finance, slide_ai, slide_import, slide_use_case, slide_architecture, slide_stack, slide_conclusion):
        make()
    transitions()
    prs.core_properties.title = "BizPilot AI – AI-Powered Business Setup & Growth Platform"
    prs.core_properties.author = "Kripesh Bhele"
    prs.save(OUTPUT)
    shutil.copy(OUTPUT, ROOT.parent / OUTPUT.name)
    words = sum(len(n.split()) for _, n in NOTES)
    body = "".join(f"## Slide {i}: {title}\n\n{value}\n\n" for i, (title, value) in enumerate(NOTES, 1))
    (ROOT / "documentation/presentation_notes.md").write_text(
        f"# Speaker notes\n\n{words} words: about {round(words / 140)} minutes at a calm pace, plus time on screens and diagrams.\n\n{body}", encoding="utf-8")
    print(f"{OUTPUT.name}: {len(prs.slides)} slides, {words} words of notes")


if __name__ == "__main__":
    build()
