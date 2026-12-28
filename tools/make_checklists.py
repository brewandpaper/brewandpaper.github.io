"""Each guide's free printable checklist (prompt 17l): one or two pages to print and fill in by hand, with the guide's
lists and its routine word for word, tick boxes and lines to write on.

    python tools/make_checklists.py --brand "<brew-and-paper>/brand"

It needs reportlab and fontTools (the product repo's Python has both); the site build itself (build.py) uses only the
standard library. Writes assets/checklists/brew-and-paper_<guide>_checklist.pdf, one for each file in
content/guides/: A4, except the US guide's, which is US Letter and, like the guide, in US spelling.

- The words are the guide's own: its h1, each list under its heading (tick boxes for a checklist, plain bullets for a
  list that explains), and its routine. Where a link's words would lead nowhere on paper, a section's `on_paper` gives
  the address in their place (17zh). The debt guide's calculator becomes a table to write your debts in, under
  the calculator's own labels.
- One line points to the guide's first product, in the guide's own "Short of time?" words, with its Share & Save link
  and no price.
- The footer, on every page: the site's address, the copyright line and the guidance line, and under them the site
  footer's AI sentence, read from templates/base.html so it stays exactly as the site shows it.
- The figures 0 to 9 in Atkinson Hyperlegible's text are Arimo's (17n), as on the site: Atkinson Hyperlegible's zero
  is slashed, Arimo's plain. They come from the product repo's brand/fonts/Arimo-Variable.ttf, cut to the ten figures
  at weights 400 and 700 and drawn at DIGITS_SIZE_ADJUST of the type size (tools/prepare_fonts.py), so they stand as
  tall as Atkinson Hyperlegible's. The headings stay Fraunces, figures and all.
- No email sign-up, no tracking, nothing that phones home: a plain PDF with one link, to Etsy.
- Each file's keywords carry a fingerprint of the words it was made from (`fingerprint`), so a test fails when a guide
  changes and its checklist hasn't been made again. The words and the fingerprint are in
  tools/checklist_words.py, which needs only the standard library, so the site's tests can read it.
"""

import argparse
import re
import sys
import tempfile
from pathlib import Path

from fontTools.subset import Options, Subsetter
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
from tools.checklist_words import FOOTER, ai_sentence, fingerprint, paper_list, product_line  # noqa: E402
from tools.prepare_fonts import DIGITS, DIGITS_SIZE_ADJUST  # noqa: E402

OUT = ROOT / "assets" / "checklists"
INK, GREEN, BREW_DARK, SLATE = HexColor("#22303A"), HexColor("#2F5D50"), HexColor("#7F5230"), HexColor("#4A6B8A")
MUTED, LINE, MILKY, PAPER = HexColor("#4F5B63"), HexColor("#B9AE9C"), HexColor("#E8D9C4"), HexColor("#F6F1E7")
MARGIN = 16 * mm
HEADING = {"wght": 600, "opsz": 36, "SOFT": 0, "WONK": 0}       # the site's headings (tools/prepare_fonts.py)
# 17n: the figures' font for each of Atkinson Hyperlegible's, and what to change in markup: a tag or an entity (left
# as it is) or a run of figures
FIGURES = {"Atkinson": "Digits", "Atkinson-Bold": "Digits-Bold"}
RUN = re.compile(r"(<[^>]*>|&#?[0-9A-Za-z]+;)|([0-9]+)")


def words(text: str) -> str:
    """A guide's text with each [words](link) as its words and (17zh) its **words** in bold, ready for a Paragraph."""
    return build.BOLD.sub(r"<b>\1</b>", build.esc(build.LINK.sub(r"\1", text)))


def figures(markup: str, bold: bool = False) -> str:
    """Paragraph markup with each run of figures in Arimo's (17n), in bold where the words are (a bold style, or inside
    <b>); tags and entities are left as they are."""
    depth = int(bold)

    def one(match):
        nonlocal depth
        tag, run = match.groups()
        if tag:
            depth += {"<b>": 1, "</b>": -1}.get(tag, 0)
            return tag
        return f'<font face="{"Digits-Bold" if depth else "Digits"}">{run}</font>'

    return RUN.sub(one, markup)


def para(markup: str, style: ParagraphStyle) -> Paragraph:
    """A Paragraph, with Arimo's figures if its words are in Atkinson Hyperlegible (17n); Fraunces keeps its own."""
    if style.fontName in FIGURES:
        markup = figures(markup, bold=style.fontName == "Atkinson-Bold")
    return Paragraph(markup, style)


def runs(text: str, font: str) -> list[tuple[str, str]]:
    """A line for the canvas in pieces, each with its font: the figures in Arimo's (17n)."""
    return [(part, FIGURES[font] if part.isascii() and part.isdigit() else font)
            for part in re.split(r"([0-9]+)", text) if part]


def draw(c, x: float, y: float, text: str, font: str, size: float) -> None:
    """drawString, with the figures in Arimo's (17n)."""
    for part, face in runs(text, font):
        c.setFont(face, size)
        c.drawString(x, y, part)
        x += c.stringWidth(part, face, size)


def width(c, text: str, font: str, size: float) -> float:
    return sum(c.stringWidth(part, face, size) for part, face in runs(text, font))


def digit_font(source: Path, weight: int, folder: Path) -> Path:
    """Arimo's figures 0 to 9 at one weight, drawn at DIGITS_SIZE_ADJUST of the type size (17n): a font's outlines are
    measured in its units per em, so more units to the em draws the same outlines smaller."""
    font = instancer.instantiateVariableFont(TTFont(str(source)), {"wght": weight}, updateFontNames=True)
    options = Options()
    options.hinting = False
    options.name_IDs = ["*"]           # the copyright notice and the licence stay in the file
    options.name_languages = [0x409]
    options.notdef_outline = True
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=DIGITS)
    subsetter.subset(font)
    font["head"].unitsPerEm = round(font["head"].unitsPerEm / DIGITS_SIZE_ADJUST)
    target = folder / f"Arimo-digits-{weight}.ttf"
    font.save(str(target))
    return target


def fonts(brand: Path) -> None:
    folder = brand / "fonts"
    pdfmetrics.registerFont(ReportLabFont("Atkinson", str(folder / "AtkinsonHyperlegible-Regular.ttf")))
    pdfmetrics.registerFont(ReportLabFont("Atkinson-Bold", str(folder / "AtkinsonHyperlegible-Bold.ttf")))
    pdfmetrics.registerFontFamily("Atkinson", normal="Atkinson", bold="Atkinson-Bold")
    temp = Path(tempfile.mkdtemp())
    font = instancer.instantiateVariableFont(TTFont(str(folder / "Fraunces-Variable.ttf")), HEADING)
    static = temp / "Fraunces-600.ttf"
    font.save(str(static))
    pdfmetrics.registerFont(ReportLabFont("Fraunces", str(static)))
    for name, weight in (("Digits", 400), ("Digits-Bold", 700)):
        pdfmetrics.registerFont(ReportLabFont(name, str(digit_font(folder / "Arimo-Variable.ttf", weight, temp))))
    pdfmetrics.registerFontFamily("Digits", normal="Digits", bold="Digits-Bold", italic="Digits",
                                  boldItalic="Digits-Bold")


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
        self.para = para((f"<b>{number}</b> " if number else "") + text, style)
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
        c.setFillColor(INK)
        for x, end, label in zip(xs, xs[1:], self.labels):
            if width(c, label, "Atkinson-Bold", 8.5) > end - x - 3 * mm:
                raise SystemExit(f"The debt table's heading {label!r} doesn't fit its column.")
            draw(c, x + 1.5 * mm, self.height - 6 * mm, label, "Atkinson-Bold", 8.5)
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
    out = [para("BREW &amp; PAPER · FREE PRINTABLE CHECKLIST", s["label"]),
           para(build.esc(g["h1"]), s["title"]),
           para(f"From the free guide at brewandpaper.co.uk{g['path']}", s["from"])]
    for section in g["sections"]:
        if section.get("calculator"):
            c = section["calculator"]
            out.append(KeepTogether([para(build.esc(section["h2"]), s["h2"]),
                                     DebtTable(list(c["fields"].values()), 5, s["body"])]))
            continue
        if not section.get("list"):
            continue
        bullet = section.get("style", "checklist") == "bullets"
        items = [Tick(words(i), s["body"], bullet=bullet) for i in paper_list(section)]
        out += [CondPageBreak(30 * mm), KeepTogether([para(build.esc(section["h2"]), s["h2"]), *items[:2]]),
                *items[2:]]
    r = g["ritual"]
    routine = [para(build.esc(r["h2"]), s["h2"]), para(words(r["intro"]), s["body"]), Spacer(1, 2)]
    routine += [Tick(words(step), s["body"], number=f"{n}.") for n, step in enumerate(r["steps"], 1)]
    routine += [Spacer(1, 2), para(words(r["after"]), s["body"])]
    out += [CondPageBreak(45 * mm), KeepTogether(routine)]
    line, url = product_line(site, g)
    out += [Spacer(1, 6), para(f'{build.esc(line)} <link href="{url}" color="#2F5D50"><u>{url}</u></link>',
                               s["note"]),
            Spacer(1, 4), Lines("Notes" if not us else "Notes", s["body"])]
    return out


def make(site: build.Site, g: dict, target: Path) -> int:
    """One guide's checklist; the largest text size, from 10.5 pt down to 9, that fits it on two pages, or on the guide's
    own `checklist_pages` (17zh)."""
    most = g.get("checklist_pages", 2)
    paper = LETTER if g["lang"] == "en-US" else A4
    for size in (10.5, 10, 9.5, 9):
        pages = []

        def footer(canvas, doc):
            canvas.saveState()
            canvas.setFillColor(MUTED)
            draw(canvas, MARGIN, 11 * mm, FOOTER, "Atkinson", 7.5)
            draw(canvas, MARGIN, 7.6 * mm, ai_sentence(), "Atkinson", 7.5)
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
        if len(pages) <= most:
            return len(pages)
    raise ValueError(f"{g['path']}: the checklist won't fit on {most} page(s)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    fonts(args.brand)
    site = build.Site(ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    for g in site.guides:
        if not site.has_checklist(g):          # 17s: a guide with its own printable (tools/make_mtd_glance.py)
            continue
        target = ROOT / site.checklist_path(g).lstrip("/")
        print(f"{target.name}: {make(site, g, target)} page(s), {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
