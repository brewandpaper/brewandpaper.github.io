"""Each guide's free printable checklist (prompt 17l): one or two pages to print and fill in by hand, with the guide's
lists and its routine word for word, tick boxes and lines to write on.

    python tools/make_checklists.py --brand "<brew-and-paper>/brand"

It needs reportlab and fontTools (the product repo's Python has both); the site build itself (build.py) uses only the
standard library. Writes assets/checklists/brew-and-paper_<guide>_checklist.pdf, one for each file in
content/guides/: A4, except the US guide's, which is US Letter and, like the guide, in US spelling.

- The words are the guide's own: its h1, each list under its heading (tick boxes for a checklist, plain bullets for a
  list that explains), and its routine. The debt guide's calculator becomes a table to write your debts in, under
  the calculator's own labels.
- One line points to the guide's first product, in the guide's own "Short of time?" words, with its Share & Save link
  and no price.
- The footer, on every page: the site's address, the copyright line and the guidance line, and under them the site
  footer's AI sentence, read from templates/base.html so it stays exactly as the site shows it.
- No email sign-up, no tracking, nothing that phones home: a plain PDF with one link, to Etsy.
- Each file's keywords carry a fingerprint of the words it was made from (`fingerprint`), so a test fails when a guide
  changes and its checklist hasn't been made again. The words and the fingerprint are in
  tools/checklist_words.py, which needs only the standard library, so the site's tests can read it.
"""

import argparse
import sys
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as ReportLabFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, KeepTogether, PageTemplate,
                                Paragraph, Spacer)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build  # noqa: E402
from tools.checklist_words import FOOTER, ai_sentence, fingerprint, product_line  # noqa: E402

OUT = ROOT / "assets" / "checklists"
INK, GREEN, BREW_DARK, SLATE = HexColor("#22303A"), HexColor("#2F5D50"), HexColor("#7F5230"), HexColor("#4A6B8A")
MUTED, LINE, MILKY, PAPER = HexColor("#4F5B63"), HexColor("#B9AE9C"), HexColor("#E8D9C4"), HexColor("#F6F1E7")
MARGIN = 16 * mm
HEADING = {"wght": 600, "opsz": 36, "SOFT": 0, "WONK": 0}       # the site's headings (tools/prepare_fonts.py)


def words(text: str) -> str:
    """A guide's text with each [words](link) as its words, ready for a Paragraph."""
    return build.esc(build.LINK.sub(r"\1", text))


def fonts(brand: Path) -> None:
    folder = brand / "fonts"
    pdfmetrics.registerFont(ReportLabFont("Atkinson", str(folder / "AtkinsonHyperlegible-Regular.ttf")))
    pdfmetrics.registerFont(ReportLabFont("Atkinson-Bold", str(folder / "AtkinsonHyperlegible-Bold.ttf")))
    pdfmetrics.registerFontFamily("Atkinson", normal="Atkinson", bold="Atkinson-Bold")
    font = instancer.instantiateVariableFont(TTFont(str(folder / "Fraunces-Variable.ttf")), HEADING)
    static = Path(tempfile.mkdtemp()) / "Fraunces-600.ttf"
    font.save(str(static))
    pdfmetrics.registerFont(ReportLabFont("Fraunces", str(static)))


def styles(size: float) -> dict[str, ParagraphStyle]:
    body = ParagraphStyle("body", fontName="Atkinson", fontSize=size, leading=size * 1.32, textColor=INK)
    return {"body": body,
            "label": ParagraphStyle("label", parent=body, fontName="Atkinson-Bold", fontSize=9, textColor=BREW_DARK),
            "title": ParagraphStyle("title", parent=body, fontName="Fraunces", fontSize=19, leading=23,
                                    textColor=GREEN, spaceBefore=2, spaceAfter=4),
            "from": ParagraphStyle("from", parent=body, fontSize=9, textColor=MUTED, spaceAfter=6),
            "h2": ParagraphStyle("h2", parent=body, fontName="Fraunces", fontSize=12.5, leading=15, textColor=GREEN,
                                 spaceBefore=7, spaceAfter=3),
            "note": ParagraphStyle("note", parent=body, textColor=INK)}


class Tick(Flowable):
    """One line of a checklist: an empty box to tick, drawn, and the words beside it. A bullet in place of the box
    for a list that explains rather than asks."""

    def __init__(self, text: str, style: ParagraphStyle, bullet: bool = False, number: str = ""):
        super().__init__()
        self.para = Paragraph((f"<b>{number}</b> " if number else "") + text, style)
        self.style, self.bullet = style, bullet
        self.indent = 7 * mm

    def wrap(self, width, height):
        self.width = width
        _, self.text_height = self.para.wrap(width - self.indent, height)
        self.height = self.text_height + 2.4
        return width, self.height

    def draw(self):
        c = self.canv
        top = self.height - 1.2
        first = top - self.style.leading
        if self.bullet:
            c.setFillColor(INK)
            c.circle(2.2 * mm, first + self.style.leading * 0.36, 0.7 * mm, stroke=0, fill=1)
        else:
            box = 3.6 * mm
            c.setStrokeColor(SLATE)
            c.setFillColor(HexColor("#FFFFFF"))
            c.setLineWidth(0.8)
            c.rect(0.4 * mm, first + (self.style.leading - box) / 2 - 0.6, box, box, stroke=1, fill=1)
        self.para.drawOn(c, self.indent, 1.2)


class Lines(Flowable):
    """Ruled lines to write on, filling the rest of the frame (at least `least` of them), under a label."""

    def __init__(self, label: str, style: ParagraphStyle, least: int = 3, gap: float = 8 * mm, fill: bool = True):
        super().__init__()
        self.label, self.style, self.least, self.gap, self.fill = label, style, least, gap, fill

    def wrap(self, width, height):
        self.width = width
        count = max(self.least, int((height - 8 * mm) // self.gap)) if self.fill else self.least
        self.count = count
        self.height = 6 * mm + count * self.gap
        return width, self.height

    def draw(self):
        c = self.canv
        c.setFont("Fraunces", 12.5)
        c.setFillColor(GREEN)
        c.drawString(0, self.height - 4.6 * mm, self.label)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        for i in range(self.count):
            y = self.height - 6 * mm - (i + 1) * self.gap
            c.line(0, y, self.width, y)


class DebtTable(Flowable):
    """The debt guide's calculator, on paper: a row for each debt under the calculator's own labels."""

    def __init__(self, labels: list[str], rows: int, style: ParagraphStyle):
        super().__init__()
        self.labels, self.rows, self.style = labels, rows, style

    def wrap(self, width, height):
        self.width = width
        self.height = 10 * mm + self.rows * 8 * mm
        return width, self.height

    def draw(self):
        c = self.canv
        shares = [0.3, 0.18, 0.23, 0.29]
        xs = [0]
        for share in shares:
            xs.append(xs[-1] + share * self.width)
        c.setFont("Atkinson-Bold", 8.5)
        c.setFillColor(INK)
        for x, end, label in zip(xs, xs[1:], self.labels):
            if c.stringWidth(label, "Atkinson-Bold", 8.5) > end - x - 3 * mm:
                raise SystemExit(f"The debt table's heading {label!r} doesn't fit its column.")
            c.drawString(x + 1.5 * mm, self.height - 6 * mm, label)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        top = self.height - 8.5 * mm
        for i in range(self.rows + 1):
            c.line(0, top - i * 8 * mm, self.width, top - i * 8 * mm)
        for x in xs:
            c.line(x, top, x, top - self.rows * 8 * mm)


def story(site: build.Site, g: dict, size: float) -> list:
    s = styles(size)
    us = g["lang"] == "en-US"
    out = [Paragraph("BREW &amp; PAPER · FREE PRINTABLE CHECKLIST", s["label"]),
           Paragraph(build.esc(g["h1"]), s["title"]),
           Paragraph(f"From the free guide at brewandpaper.co.uk{g['path']}", s["from"])]
    for section in g["sections"]:
        if section.get("calculator"):
            c = section["calculator"]
            out.append(KeepTogether([Paragraph(build.esc(section["h2"]), s["h2"]),
                                     DebtTable(list(c["fields"].values()), 5, s["body"])]))
            continue
        if not section.get("list"):
            continue
        bullet = section.get("style", "checklist") == "bullets"
        items = [Tick(words(i), s["body"], bullet=bullet) for i in section["list"]]
        out += [CondPageBreak(30 * mm), KeepTogether([Paragraph(build.esc(section["h2"]), s["h2"]), *items[:2]]),
                *items[2:]]
    r = g["ritual"]
    routine = [Paragraph(build.esc(r["h2"]), s["h2"]), Paragraph(words(r["intro"]), s["body"]), Spacer(1, 2)]
    routine += [Tick(words(step), s["body"], number=f"{n}.") for n, step in enumerate(r["steps"], 1)]
    routine += [Spacer(1, 2), Paragraph(words(r["after"]), s["body"])]
    out += [CondPageBreak(45 * mm), KeepTogether(routine)]
    line, url = product_line(site, g)
    out += [Spacer(1, 6), Paragraph(f'{build.esc(line)} <link href="{url}" color="#2F5D50"><u>{url}</u></link>',
                                    s["note"]),
            Spacer(1, 4), Lines("Notes" if not us else "Notes", s["body"])]
    return out


def make(site: build.Site, g: dict, target: Path) -> int:
    """One guide's checklist; the smallest text size it needs to fit on two pages, from 10.5 pt down to 9."""
    paper = LETTER if g["lang"] == "en-US" else A4
    for size in (10.5, 10, 9.5, 9):
        pages = []

        def footer(canvas, doc):
            canvas.saveState()
            canvas.setFont("Atkinson", 7.5)
            canvas.setFillColor(MUTED)
            canvas.drawString(MARGIN, 11 * mm, FOOTER)
            canvas.drawString(MARGIN, 7.6 * mm, ai_sentence())
            canvas.restoreState()
            pages.append(doc.page)

        doc = BaseDocTemplate(str(target), pagesize=paper, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN,
                              bottomMargin=MARGIN + 4 * mm, title=f"{g['h1']}: free printable checklist",
                              author="Brew & Paper", subject=f"brewandpaper.co.uk{g['path']}",
                              keywords=f"checklist {fingerprint(site, g)}", creator="Brew & Paper",
                              producer="Brew & Paper", invariant=1)
        frame = Frame(MARGIN, doc.bottomMargin, paper[0] - 2 * MARGIN, paper[1] - MARGIN - doc.bottomMargin,
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        doc.addPageTemplates([PageTemplate("page", frames=[frame], onPage=footer)])
        doc.build(story(site, g, size))
        if len(pages) <= 2:
            return len(pages)
    raise ValueError(f"{g['path']}: the checklist won't fit on two pages")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    fonts(args.brand)
    site = build.Site(ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    for g in site.guides:
        target = ROOT / site.checklist_path(g).lstrip("/")
        print(f"{target.name}: {make(site, g, target)} page(s), {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
