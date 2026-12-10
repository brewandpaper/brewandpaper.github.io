"""The free 52-week savings chart for 2027 (prompt 17q): one fillable page, in two editions, and the new page's share
picture.

    python tools/make_chart.py --brand "<brew-and-paper>/brand"

It needs reportlab, fontTools, Pillow and pypdfium2 (the product repo's Python has them all); the site build itself
(build.py) uses only the standard library. Writes:

- assets/charts/52-week-savings-challenge-2027-uk-a4.pdf: A4, pounds, en-GB;
- assets/charts/52-week-savings-challenge-2027-us-letter.pdf: US Letter, dollars, en-US;
- assets/og-52-week-savings-challenge.png: the page's share picture, 1200 x 630 in og-home.png's style (Paper, the
  logo, the page's heading and the site's address on the left, a render of the UK chart on the right, the green line
  along the foot).

The page, top to bottom: the title, the line under it, "Saving for:" and "Started on:" side by side, the chart (52
weeks in two columns of 26: the week, that week's amount, the running total and a tick box), the line under the chart
and the footer. The words and the arithmetic are in tools/chart_words.py.

- The checklists' look (tools/make_checklists.py, whose fonts and figure drawing this uses): Fraunces headings, Atkinson
  Hyperlegible with Arimo's plain-zero figures (17n), Ink text, and the money family's Slate Blue for the title, the
  headings and the boxes.
- Low ink: a white page with no filled shapes at all, only text, thin rules and outlined boxes, so it reads printed
  in greyscale. No illustrations.
- Fillable: the two write-in lines are text fields and the 52 tick boxes are check boxes, drawn on the page as well so
  they print and can be ticked with a pen. The fields are made in reading order (the write-ins, then weeks 1 to 52), so
  Tab goes through them in that order, with no /Tabs entry (as the product repo's fillable PDFs).
- Everything stays at least 10 mm inside the paper's edge, so it prints whole at 100% on either paper.
- No links and nothing that phones home: the footer names the shop as plain text.
- Each file's keywords carry a fingerprint of its words and these tools' source (chart_words.fingerprint), so a test
  fails when they change and the PDFs haven't been made again.
"""

import argparse
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import chart_words as cw  # noqa: E402
from tools.make_checklists import INK, LINE, MUTED, SLATE, draw, fonts, runs  # noqa: E402

OUT = ROOT / "assets" / "charts"
SHARE = ROOT / "assets" / "og-52-week-savings-challenge.png"
PAPERS = {"A4": A4, "Letter": LETTER}
SIDE, TOP, FOOT = 16 * mm, 14 * mm, 11 * mm      # the margins; the footer's last line sits FOOT above the paper's foot
GAP = 10 * mm                                     # between the two columns, and between the two write-in lines
BOX = 5.5 * mm                                    # a tick box: big enough for a pen
SHARE_HEADING = "The 52-week savings challenge for 2027"
SHARE_LINE = "Free printable chart"


def width(_c, text: str, font: str, size: float) -> float:
    """How wide a line is drawn, with Arimo's figures (17n)."""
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


def make(edition: str, target: Path) -> None:
    e, w = cw.EDITIONS[edition], cw.words(edition)
    paper = PAPERS[e["paper"]]
    pw, ph = paper
    c = Canvas(str(target), pagesize=paper, invariant=1, lang=e["lang"], pageCompression=1,
               initialFontName="Atkinson")      # so the page names no font it doesn't embed
    c.setTitle(w["title"])
    c.setAuthor("Brew & Paper")
    c.setSubject("A free printable 52-week savings chart for 2027, from brewandpaper.co.uk/52-week-savings-challenge/")
    c.setKeywords(f"52-week savings challenge {cw.fingerprint(edition)}")
    c.setCreator("Brew & Paper")
    c.setProducer("Brew & Paper")
    c.setViewerPreference("DisplayDocTitle", "true")
    room = pw - 2 * SIDE

    # the title and the line under it
    y = ph - TOP - 22
    c.setFillColor(SLATE)
    c.setFont("Fraunces", 26)
    c.drawString(SIDE, y, w["title"])
    y -= 8
    c.setStrokeColor(SLATE)
    c.setLineWidth(1.2)
    c.line(SIDE, y, pw - SIDE, y)
    y -= 19
    c.setFillColor(INK)
    draw(c, SIDE, y, w["intro"], "Atkinson", 12.5)

    # "Saving for:" and "Started on:", side by side, each a line to write on with a text field over it
    y -= 30
    half = (room - GAP) / 2
    for n, label in enumerate(w["write_ins"]):
        x = SIDE + n * (half + GAP)
        c.setFillColor(INK)
        draw(c, x, y, label, "Atkinson-Bold", 12)
        start = x + width(c, label, "Atkinson-Bold", 12) + 2 * mm
        c.setStrokeColor(INK)
        c.setLineWidth(0.7)
        c.line(start, y - 2, x + half, y - 2)
        name = "saving_for" if n == 0 else "started_on"
        c.acroForm.textfield(name=name, x=start, y=y - 1.5, width=x + half - start, height=16, value="",
                             borderWidth=0, fillColor=None, textColor=INK, fontName="Helvetica", fontSize=11,
                             fieldFlags="", maxlen=None, tooltip=label.rstrip(":"), annotationFlags="print")

    # the footer, from the foot up, so the chart takes whatever room is left
    foot_size = 8.5
    c.setFillColor(MUTED)
    draw(c, SIDE, FOOT, w["guidance"], "Atkinson", foot_size)
    copyright_width = width(c, w["copyright"], "Atkinson", foot_size)
    draw(c, pw - SIDE - copyright_width, FOOT, w["copyright"], "Atkinson", foot_size)
    footer_lines = wrap(w["footer"], "Atkinson", foot_size, room)
    fy = FOOT
    for line in reversed(footer_lines):
        fy += foot_size * 1.45
        draw(c, SIDE, fy, line, "Atkinson", foot_size)

    # the line under the chart
    tip_size = 11
    tip = wrap(w["tip"], "Atkinson", tip_size, room)
    tip_top = fy + 8 * mm + len(tip) * tip_size * 1.35
    c.setFillColor(INK)
    ty = tip_top
    for line in tip:
        ty -= tip_size * 1.35
        draw(c, SIDE, ty, line, "Atkinson", tip_size)

    # the chart: a heading row, then 26 weeks in each of two columns
    head_y = y - 34
    rows_top = head_y - 7
    rows_bottom = tip_top + 5 * mm
    row = (rows_top - rows_bottom) / cw.PER_COLUMN
    if row < 6.5 * mm:
        raise SystemExit(f"{target.name}: a row would be {row / mm:.1f} mm, too short to tick")
    row = min(row, 9.5 * mm)
    shares = (0.2, 0.25, 0.34, 0.21)            # week, save, total, done
    for col in range(2):
        x0 = SIDE + col * (half + GAP)
        xs = [x0]
        for share in shares:
            xs.append(xs[-1] + share * half)
        c.setFillColor(SLATE)
        for i, heading in enumerate(w["headings"]):
            if i == 3:
                draw(c, xs[4] - width(c, heading, "Atkinson-Bold", 10), head_y, heading, "Atkinson-Bold", 10)
            else:
                draw(c, xs[i], head_y, heading, "Atkinson-Bold", 10)
        c.setStrokeColor(SLATE)
        c.setLineWidth(1)
        c.line(x0, rows_top, x0 + half, rows_top)
        for r in range(cw.PER_COLUMN):
            week = col * cw.PER_COLUMN + r + 1
            label, save, running = w["rows"][week - 1]
            top = rows_top - r * row
            base = top - row / 2 - 4.2
            c.setFillColor(INK)
            draw(c, xs[0], base, label, "Atkinson-Bold", 12)
            draw(c, xs[1], base, save, "Atkinson", 12)
            draw(c, xs[2], base, running, "Atkinson", 12)
            bx, by = xs[4] - BOX - 1, top - row / 2 - BOX / 2
            c.setStrokeColor(SLATE)
            c.setLineWidth(0.9)
            c.rect(bx, by, BOX, BOX, stroke=1, fill=0)
            c.acroForm.checkbox(name=f"week_{week:02d}", x=bx, y=by, size=BOX, checked=False, buttonStyle="check",
                                borderWidth=0, fillColor=None, textColor=INK, fieldFlags="",
                                tooltip=f"Week {week}: save {save}. Total {running}.", annotationFlags="print")
            c.setStrokeColor(LINE)
            c.setLineWidth(0.6)
            c.line(x0, top - row, x0 + half, top - row)
    c.showPage()
    c.save()


def share_picture(brand: Path, pdf: Path, target: Path) -> None:
    """The page's share picture, in og-home.png's style (tools/prepare_assets.home_share_picture), with a render of the
    UK chart where the home page has its hero."""
    import pypdfium2
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    from tools.prepare_assets import GREEN, PAPER

    page = pypdfium2.PdfDocument(str(pdf))[0]
    chart = page.render(scale=560 / page.get_height(), may_draw_forms=True).to_pil().convert("RGB")
    fonts_dir = brand / "fonts"
    img = Image.new("RGB", (1200, 630), PAPER)
    shadow = Image.new("RGBA", (chart.width + 40, chart.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle((20, 24, chart.width + 20, chart.height + 24), fill=(34, 48, 58, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(9))
    x, y = 1200 - chart.width - 70, (610 - chart.height) // 2
    img.paste(shadow, (x - 20, y - 20), shadow)
    img.paste(chart, (x, y))
    draw = ImageDraw.Draw(img)
    draw.rectangle((x, y, x + chart.width - 1, y + chart.height - 1), outline=(185, 174, 156))
    logo = Image.open(brand / "logo" / "png" / "brew-and-paper_logo_green.png").convert("RGBA")
    logo.thumbnail((420, 120))
    img.paste(logo, (64, 70), logo)
    heading = ImageFont.truetype(str(fonts_dir / "Fraunces-Variable.ttf"), 50)
    wanted = {"Weight": 600, "Optical Size": 36, "Softness": 0, "Wonky": 0}    # the site's headings (prepare_fonts.py)
    heading.set_variation_by_axes([wanted.get(a["name"].decode() if isinstance(a["name"], bytes) else a["name"],
                                              a["default"]) for a in heading.get_variation_axes()])
    body = ImageFont.truetype(str(fonts_dir / "AtkinsonHyperlegible-Regular.ttf"), 30)
    lines = [""]
    for word in SHARE_HEADING.split():
        trial = f"{lines[-1]} {word}".strip()
        if draw.textlength(trial, font=heading) > x - 64 - 40 and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = trial
    ty = 230
    for line in lines:
        draw.text((64, ty), line, font=heading, fill=GREEN)
        ty += 62
    draw.text((64, ty + 18), SHARE_LINE, font=body, fill=GREEN)
    draw.text((64, ty + 62), "brewandpaper.co.uk", font=body, fill=GREEN)
    draw.rectangle((0, 610, 1200, 630), fill=GREEN)
    img.save(target, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    fonts(args.brand)
    OUT.mkdir(parents=True, exist_ok=True)
    for edition in cw.EDITIONS:
        target = ROOT / cw.path(edition).lstrip("/")
        make(edition, target)
        print(f"{target.name}: {target.stat().st_size:,} bytes")
    share_picture(args.brand, ROOT / cw.path("uk").lstrip("/"), SHARE)
    print(f"{SHARE.name}: {SHARE.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
