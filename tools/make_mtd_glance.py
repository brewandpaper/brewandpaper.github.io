"""The free Making Tax Digital year at a glance (prompt 17s): one fillable A4 page, linked from the guide's print line.

    python tools/make_mtd_glance.py --brand "<brew-and-paper>/brand"

It needs reportlab and fontTools (the product repo's Python has them); the site build (build.py) uses only the
standard library. Writes assets/charts/making-tax-digital-first-year-2027-uk-a4.pdf from tools/glance_words.py.

Top to bottom: the title, the line under it, the four quarters' table (Quarter, Covers, Send your update by and a line
to write the date sent on), the tax return's tick line, the "Your first year is gentler" box, the 20-minute catch-up
and the footer. The free charts' look (tools/make_chart.py, whose fonts and figure drawing this shares): Fraunces
headings and Atkinson Hyperlegible with Arimo's plain-zero figures, Ink text, and, as a printable, marmalade for the
rules and the boxes (never for words: it's too light to read as text). Low ink: a white page with no filled shapes.
The table's words are 12 pt (17s: 11 pt or larger). Fillable: each "Sent on" line is a text field and the tick box a
check box, drawn on the page as well so it prints and can be filled in with a pen, in reading order with no /Tabs.
Everything stays at least 10 mm inside the paper's edge. No links and nothing that phones home.
"""

import argparse
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import glance_words as gw  # noqa: E402
from tools.make_checklists import INK, LINE, MUTED, draw, fonts, runs  # noqa: E402

MARMALADE = HexColor("#E0862F")
SIDE, TOP, FOOT = 18 * mm, 16 * mm, 12 * mm
TABLE_SIZE, ROW_H = 12, 15 * mm
COLUMNS = (0.13, 0.38, 0.26, 0.23)          # shares of the table's width


def width(_c, text: str, font: str, size: float) -> float:
    """How wide a line is drawn: Atkinson Hyperlegible's with Arimo's figures (17n); Fraunces keeps its own."""
    if font == "Fraunces":
        return stringWidth(text, font, size)
    return sum(stringWidth(part, face, size) for part, face in runs(text, font))


def wrap(text: str, font: str, size: float, room: float) -> list[str]:
    lines = [""]
    for word in text.split():
        trial = f"{lines[-1]} {word}".strip()
        if width(None, trial, font, size) > room and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def tick_box(c, name: str, x: float, y: float, size: float, tip: str) -> None:
    c.setStrokeColor(MARMALADE)
    c.setLineWidth(1.2)
    c.rect(x, y, size, size, stroke=1, fill=0)
    c.acroForm.checkbox(name=name, x=x, y=y, size=size, borderWidth=0, borderColor=None, fillColor=None,
                        buttonStyle="check", textColor=INK, tooltip=tip, annotationFlags="print", forceBorder=False)


def make(target: Path) -> float:
    w = gw.words()
    pw, ph = A4
    room = pw - 2 * SIDE
    c = Canvas(str(target), pagesize=A4, invariant=1, lang="en-GB", pageCompression=1, initialFontName="Atkinson")
    c.setTitle(w["title"])
    c.setAuthor("Brew & Paper")
    c.setSubject("A free printable for Making Tax Digital for Income Tax, from brewandpaper.co.uk")
    c.setKeywords(f"making tax digital {gw.fingerprint()}")
    c.setCreator("Brew & Paper")
    c.setProducer("Brew & Paper")
    c.setViewerPreference("DisplayDocTitle", "true")

    # the title, as big as fits up to 26 pt, the marmalade rule and the line under it
    size = 26
    while width(c, w["title"], "Fraunces", size) > room:
        size -= 0.5
    y = ph - TOP - size
    c.setFillColor(INK)
    c.setFont("Fraunces", size)
    c.drawString(SIDE, y, w["title"])
    y -= 9
    c.setStrokeColor(MARMALADE)
    c.setLineWidth(1.6)
    c.line(SIDE, y, pw - SIDE, y)
    y -= 20
    for line in wrap(w["intro"], "Atkinson", 12.5, room):
        draw(c, SIDE, y, line, "Atkinson", 12.5)
        y -= 12.5 * 1.4

    # the table
    y -= 14
    xs = [SIDE]
    for share in COLUMNS:
        xs.append(xs[-1] + share * room)
    for x, heading in zip(xs, w["headings"]):
        draw(c, x, y, heading, "Atkinson-Bold", TABLE_SIZE)
    y -= 7
    c.setStrokeColor(MARMALADE)
    c.setLineWidth(1.2)
    c.line(SIDE, y, pw - SIDE, y)
    for n, row in enumerate(w["rows"], start=1):
        top = y
        cells = [wrap(text, "Atkinson-Bold" if i == 2 else "Atkinson", TABLE_SIZE, xs[i + 1] - xs[i] - 4 * mm)
                 for i, text in enumerate(row)]
        lines = max(len(cell) for cell in cells)
        height = max(ROW_H, lines * TABLE_SIZE * 1.35 + 9 * mm)
        first = top - (height - lines * TABLE_SIZE * 1.35) / 2 - TABLE_SIZE * 0.8
        for i, cell in enumerate(cells):
            for k, line in enumerate(cell):
                draw(c, xs[i], first - k * TABLE_SIZE * 1.35, line, "Atkinson-Bold" if i == 2 else "Atkinson",
                     TABLE_SIZE)
        base = top - height + 4 * mm
        c.setStrokeColor(INK)
        c.setLineWidth(0.7)
        c.line(xs[3], base, xs[4], base)
        c.acroForm.textfield(name=f"quarter_{n}_sent_on", x=xs[3], y=base + 0.5, width=xs[4] - xs[3], height=17,
                             value="", borderWidth=0, fillColor=None, textColor=INK, fontName="Helvetica",
                             fontSize=11, fieldFlags="", maxlen=None, tooltip=f"Quarter {n}: sent on",
                             annotationFlags="print")
        y = top - height
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.line(SIDE, y, pw - SIDE, y)

    # the tax return's tick line
    y -= 13 * mm
    box = 6 * mm
    tick_lines = wrap(w["tick"], "Atkinson-Bold", 12.5, room - box - 4 * mm)
    for k, line in enumerate(tick_lines):
        draw(c, SIDE, y - k * 12.5 * 1.35, line, "Atkinson-Bold", 12.5)
    last = tick_lines[-1]
    bx = SIDE + width(c, last, "Atkinson-Bold", 12.5) + 3 * mm
    tick_box(c, "tax_return_sent", bx, y - (len(tick_lines) - 1) * 12.5 * 1.35 - 1.6 * mm, box, w["tick"])
    y -= (len(tick_lines) - 1) * 12.5 * 1.35

    # the "Your first year is gentler" box
    heading, text = w["gentler"]
    pad = 6 * mm
    body = wrap(text, "Atkinson", 12, room - 2 * pad)
    box_h = pad + 14 + 8 + len(body) * 12 * 1.4 + pad - 4
    y -= 11 * mm
    c.setStrokeColor(MARMALADE)
    c.setLineWidth(1.4)
    c.roundRect(SIDE, y - box_h, room, box_h, 3 * mm, stroke=1, fill=0)
    ty = y - pad - 11
    c.setFillColor(INK)
    c.setFont("Fraunces", 15)
    c.drawString(SIDE + pad, ty, heading)
    ty -= 8 + 12 * 1.2
    for line in body:
        draw(c, SIDE + pad, ty, line, "Atkinson", 12)
        ty -= 12 * 1.4
    y -= box_h

    # the 20-minute catch-up
    heading, steps = w["catch_up"]
    y -= 12 * mm
    c.setFont("Fraunces", 17)
    c.drawString(SIDE, y, heading)
    y -= 6
    c.setStrokeColor(MARMALADE)
    c.setLineWidth(1.2)
    c.line(SIDE, y, SIDE + width(c, heading, "Fraunces", 17), y)
    y -= 18
    indent = 7 * mm
    for n, step in enumerate(steps, start=1):
        draw(c, SIDE, y, f"{n}.", "Atkinson-Bold", 12)
        for k, line in enumerate(wrap(step, "Atkinson", 12, room - indent)):
            draw(c, SIDE + indent, y, line, "Atkinson", 12)
            y -= 12 * 1.4
        y -= 4

    # the footer, from the paper's foot up
    foot_size = 9
    c.setFillColor(MUTED)
    copyright_width = width(c, w["copyright"], "Atkinson", foot_size)
    footer = wrap(w["footer"], "Atkinson", foot_size, room - copyright_width - 6 * mm)
    fy = FOOT + (len(footer) - 1) * foot_size * 1.4
    for line in footer:
        draw(c, SIDE, fy, line, "Atkinson", foot_size)
        fy -= foot_size * 1.4
    draw(c, pw - SIDE - copyright_width, FOOT, w["copyright"], "Atkinson", foot_size)
    top_of_footer = FOOT + len(footer) * foot_size * 1.4
    if y < top_of_footer + 6 * mm:
        raise ValueError(f"the page is {top_of_footer + 6 * mm - y:.0f} pt too full")
    c.showPage()
    c.save()
    return y - top_of_footer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    fonts(args.brand)
    target = ROOT / gw.PATH.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    spare = make(target)
    print(f"{target.name}: one A4 page, {target.stat().st_size:,} bytes, {spare / mm:.0f} mm to spare above the footer")


if __name__ == "__main__":
    main()
