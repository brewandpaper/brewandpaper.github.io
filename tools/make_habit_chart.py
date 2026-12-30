"""The free monthly habit tracker (prompt 17zj): one fillable landscape page in two editions, and its page's share
picture.

    python tools/make_habit_chart.py --brand "<brew-and-paper>/brand"

It needs reportlab, fontTools, Pillow and pypdfium2 (the product repo's Python has them all); the site build itself
(build.py) uses only the standard library. Writes the two PDFs in tools/habit_words.py to assets/charts/, and
assets/og-habit-tracker.png, in the savings charts' style.

The page, top to bottom: the title; the line under it; "Month" and "Name"; ten rows, each with the habit, its days a
week, 31 numbered boxes and its total; the line for looking back; a tip; and the footer.

It's drawn as the savings charts are (tools/make_chart.py says why), with their fonts, colours and helpers: a white
page with thin lines and no filled shapes, everything at least 10 mm inside the paper's edge, no links, no scripts and
no pictures. Every line is a text field and every box a check box, in reading order: the month, the name, then each
habit's own row from left to right, then the line for looking back. A text field takes no more than it shows, so
nothing typed is missing when it prints.
"""

import argparse
import sys
from pathlib import Path

from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import habit_words as hw  # noqa: E402
from tools.make_chart import INK, MUTED, PAPERS, SHARE_LINE, SLATE, draw, fonts, share_picture, width  # noqa: E402

SHARE = ROOT / "assets" / "og-habit-tracker.png"
SHARE_HEADING = "A free printable habit tracker"
SIDE, TOP, FOOT = 12 * mm, 12 * mm, 11 * mm
HABIT, DAYS, TOTAL = 160, 38, 28               # the widths, in points, of the columns that aren't boxes
BOX_LEAST = 5 * mm                             # a box is never narrower than this, so a pen fits
NUMBER = 7                                     # each box's own number


def field(c, name: str, x: float, y: float, wide: float, tip: str, size: float = 11, most: int | None = None) -> None:
    """A line to type on, or to write on: a rule on the page with a text field on top of it."""
    c.setStrokeColor(INK)
    c.setLineWidth(0.7)
    c.line(x, y - 2, x + wide, y - 2)
    c.acroForm.textfield(name=name, x=x, y=y - 1.5, width=wide, height=16, value="", borderWidth=0, fillColor=None,
                         textColor=INK, fontName="Helvetica", fontSize=size, fieldFlags="doNotScroll", maxlen=most,
                         tooltip=tip, annotationFlags="print")


def head(c, w: dict, pw: float, ph: float) -> float:
    """The title with the two write-in lines beside it, a rule, and the line under it; returns that line's baseline."""
    y = ph - TOP - 20
    c.setFillColor(SLATE)
    c.setFont("Fraunces", 24)
    c.drawString(SIDE, y, w["title"])
    x = SIDE + c.stringWidth(w["title"], "Fraunces", 24) + 28
    wide = (pw - SIDE - x - 20) / 2
    for label, share in zip(w["write_ins"], (0.9, 1.1)):
        c.setFillColor(INK)
        draw(c, x, y, label, "Atkinson-Bold", 12)
        start = x + width(c, label, "Atkinson-Bold", 12) + 2 * mm
        field(c, label.rstrip(":").lower(), start, y, x + wide * share - start, label.rstrip(":"))
        x += wide * share + 20
    y -= 9
    c.setStrokeColor(SLATE)
    c.setLineWidth(1.2)
    c.line(SIDE, y, pw - SIDE, y)
    y -= 18
    c.setFillColor(INK)
    draw(c, SIDE, y, w["intro"], "Atkinson", 12)
    return y


def foot(c, w: dict, pw: float) -> float:
    """The footer, from the paper's foot up, then the line for looking back; returns the top of that line's label."""
    size = 8.5
    c.setFillColor(MUTED)
    draw(c, SIDE, FOOT, w["footer"], "Atkinson", size)
    mine = width(c, w["copyright"], "Atkinson", size)
    if SIDE + width(c, w["footer"], "Atkinson", size) + 12 > pw - SIDE - mine:
        raise SystemExit("the footer doesn't fit on one line")
    draw(c, pw - SIDE - mine, FOOT, w["copyright"], "Atkinson", size)
    return FOOT + 78


def rows(c, w: dict, pw: float, top: float, bottom: float) -> float:
    """The ten habits, each with its line, its days a week, 31 numbered boxes and its total. Returns a box's width."""
    first = SIDE + HABIT + 10 + DAYS + 10
    box = (pw - SIDE - TOTAL - 10 - first) / hw.DAYS
    if box < BOX_LEAST:
        raise SystemExit(f"a box would be {box / mm:.1f} mm wide, too small for a pen")
    head_y = top - 30
    c.setFillColor(SLATE)
    habit, days, tick, total = w["headings"]
    for words, x in ((habit, SIDE), (tick, first)):
        draw(c, x, head_y, words, "Atkinson-Bold", 10)
    for words, x, wide in ((days, SIDE + HABIT + 10, DAYS), (total, pw - SIDE - TOTAL, TOTAL)):
        lines = [words] if width(c, words, "Atkinson-Bold", 10) <= wide else words.rsplit(" ", 1)
        for n, line in enumerate(lines):
            draw(c, x + (wide - width(c, line, "Atkinson-Bold", 10)) / 2, head_y + 11 * (len(lines) - 1 - n), line,
                 "Atkinson-Bold", 10)
    rows_top = head_y - 6
    row = (rows_top - bottom) / hw.HABITS
    tall = min(row - 5, 1.6 * box)
    tick_size = min(box - 2, tall - NUMBER - 2.5)
    if tall < 1.25 * box or tick_size < 4 * mm:
        raise SystemExit(f"a box would be {tall / mm:.1f} mm tall, too small to tick")
    for h in range(hw.HABITS):
        y = rows_top - h * row - tall
        name, says = f"habit_{h + 1:02d}", f"Habit {h + 1}"
        line = y + 3                         # level with the boxes' feet, so there's room to write above it
        field(c, name, SIDE, line, HABIT, says, 10)
        field(c, f"{name}_days", SIDE + HABIT + 10 + (DAYS - 18) / 2, line, 18, f"{says}: days a week", 11, 1)
        for d in range(hw.DAYS):
            x = first + d * box
            c.setStrokeColor(SLATE)
            c.setLineWidth(0.8)
            c.rect(x, y, box, tall, stroke=1, fill=0)
            c.setFillColor(MUTED)
            draw(c, x + 2, y + tall - NUMBER, str(d + 1), "Atkinson", NUMBER)
            c.acroForm.checkbox(name=f"{name}_day_{d + 1:02d}", x=x + (box - tick_size) / 2, y=y + 1, size=tick_size,
                                checked=False, buttonStyle="check", borderWidth=0, borderColor=None, fillColor=None,
                                textColor=INK, fieldFlags="", tooltip=f"{says}, day {d + 1}", annotationFlags="print")
        field(c, f"{name}_total", pw - SIDE - TOTAL, line, TOTAL, f"{says}: total", 11, 2)
    return box


def make(edition: str, target: Path) -> float:
    e, w = hw.EDITIONS[edition], hw.words(edition)
    ph, pw = PAPERS[e["paper"]]                          # landscape
    c = Canvas(str(target), pagesize=(pw, ph), invariant=1, lang=e["lang"], pageCompression=1,
               initialFontName="Atkinson")
    c.setTitle(w["title"])
    c.setAuthor("Brew & Paper")
    c.setSubject("A free printable habit tracker for any month, from brewandpaper.co.uk")
    c.setKeywords(f"monthly habit tracker {hw.fingerprint(edition)}")
    c.setCreator("Brew & Paper")
    c.setProducer("Brew & Paper")
    c.setViewerPreference("DisplayDocTitle", "true")
    top = head(c, w, pw, ph)
    note = foot(c, w, pw)
    box = rows(c, w, pw, top, note + 14)
    c.setFillColor(INK)
    draw(c, SIDE, note - 11, w["note"], "Atkinson-Bold", 11)
    tip = width(c, w["tip"], "Atkinson", 10)
    draw(c, pw - SIDE - tip, note - 11, w["tip"], "Atkinson", 10)
    field(c, "looking_back", SIDE, note - 34, pw - 2 * SIDE, w["note"])
    c.showPage()
    c.save()
    return box


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    fonts(args.brand)
    for edition in hw.EDITIONS:
        target = ROOT / hw.path(hw.CHART, edition).lstrip("/")
        box = make(edition, target)
        print(f"{target.name}: {target.stat().st_size:,} bytes, boxes {box / mm:.1f} mm wide")
    share_picture(args.brand, ROOT / hw.path(hw.CHART, "uk").lstrip("/"), SHARE, SHARE_HEADING, SHARE_LINE)
    print(f"{SHARE.name}: {SHARE.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
