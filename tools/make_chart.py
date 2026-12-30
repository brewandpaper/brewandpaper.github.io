"""The free savings charts (prompts 17q, 17r and 17zb): one fillable page each, in two editions, the chart pages'
share pictures, and the small pictures of the charts on the savings challenges page.

    python tools/make_chart.py --brand "<brew-and-paper>/brand"

It needs reportlab, fontTools, Pillow and pypdfium2 (the product repo's Python has them all); the site build itself
(build.py) uses only the standard library. Writes, in assets/charts/, each chart in tools/chart_words.py (the 52-week
chart and its reverse, the 1p chart and the 100 chart; A4 in pounds for the UK, US Letter in dollars for the US), the
share pictures assets/og-52-week-savings-challenge.png, assets/og-1p-savings-challenge.png and
assets/og-100-savings-challenge.png, each 1200 x 630 in og-home.png's style (Paper, the logo, the page's heading and
the site's address on the left, a render of the UK chart on the right, the green line along the foot), and
assets/img/charts/<chart>.webp and -2x.webp (17zb), the whole UK page small.

Every chart, top to bottom: the title (as big as fits, up to 26 pt), the line under it, the write-in lines two to a
row ("Saving for:" and "Started on:"; the 100 chart has three of its own), the chart, the line under it and the footer.

- The 52-week charts: 52 weeks in two columns of 26, each with the week, that week's amount, the running total and a
  5.5 mm tick box.
- The 1p chart: a column for each month and a row for each day of the month, each day with its amount and a tick
  box, and each month's total under its column. Its amounts are 7.5 pt and its boxes as big as the rows allow, at
  least 4 mm (the build stops if they'd be smaller).
- The 100 chart: ten rows of ten boxes, each big enough to colour, with its number in its top corner. The whole box
  is the one to tick by hand; on screen its check box fills the space under the number.
- The checklists' look (tools/make_checklists.py, whose fonts and figure drawing this uses): Fraunces headings, Atkinson
  Hyperlegible with Arimo's plain-zero figures (17n), Ink text, and the money family's Slate Blue for the title, the
  headings and the boxes.
- Low ink: a white page with no filled shapes at all, only text, thin rules and outlined boxes, so it reads printed
  in greyscale. No illustrations.
- Fillable: the two write-in lines are text fields and every tick box is a check box, drawn on the page as well so it
  prints and can be ticked with a pen. The fields are made in the chart's own order (the write-ins, then week 1 to 52,
  or 1 January to 31 December), so Tab goes through them in that order, with no /Tabs entry (as the product repo's
  fillable PDFs).
- The canvas starts in Atkinson Hyperlegible, so the page names no font it doesn't embed.
- Everything stays at least 10 mm inside the paper's edge, so it prints whole at 100% on either paper.
- No links and nothing that phones home: the footer names the shop as plain text.
- Each file's keywords carry a fingerprint of its words and these tools' source (chart_words.fingerprint), so a test
  fails when they change and the PDFs haven't been made again.
"""

import argparse
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import chart_words as cw  # noqa: E402
from tools.make_checklists import INK, LINE, MUTED, SLATE, draw, fonts, runs  # noqa: E402

OUT = ROOT / "assets" / "charts"
SHARES = {"52-week": (ROOT / "assets" / "og-52-week-savings-challenge.png", "The 52-week savings challenge for 2027"),
          "1p": (ROOT / "assets" / "og-1p-savings-challenge.png", "The 1p savings challenge for 2027"),
          "100": (ROOT / "assets" / "og-100-savings-challenge.png", "The 100 savings challenge")}
WITH_CALCULATOR = ("52-week", "1p")                # 17zc: their pages' titles say so, and so do their share pictures
SMALL = ROOT / "assets" / "img" / "charts"        # 17zb: the savings challenges page's three picture links
SMALL_WIDTH = 180
SHARE_LINE, CALCULATOR_LINE = "Free printable chart", "Calculator and free printable chart"
PAPERS = {"A4": A4, "Letter": LETTER}
SIDE, TOP, FOOT = 16 * mm, 14 * mm, 11 * mm      # the margins; the footer's last line sits FOOT above the paper's foot
GAP = 10 * mm                                     # between the two columns, and between the two write-in lines
BOX = 5.5 * mm                                    # a 52-week tick box: big enough for a pen
DAY_BOX, DAY_BOX_LEAST = 4.5 * mm, 4 * mm         # a 1p tick box, as big as the rows allow but never under 4 mm
DAY_SIZE = 7.5                                    # the 1p chart's amounts (17r: 6.5 pt or bigger)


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


def head(c, w: dict, pw: float, ph: float) -> float:
    """The title, the line under it and the two write-in lines; returns the write-ins' baseline."""
    room = pw - 2 * SIDE
    size = 26
    while stringWidth(w["title"], "Fraunces", size) > room:
        size -= 0.5
    y = ph - TOP - 22
    c.setFillColor(SLATE)
    c.setFont("Fraunces", size)
    c.drawString(SIDE, y, w["title"])
    y -= 8
    c.setStrokeColor(SLATE)
    c.setLineWidth(1.2)
    c.line(SIDE, y, pw - SIDE, y)
    y -= 19
    c.setFillColor(INK)
    draw(c, SIDE, y, w["intro"], "Atkinson", 12.5)
    y -= 30
    half = (room - GAP) / 2
    for n, label in enumerate(w["write_ins"]):
        if n and n % 2 == 0:                      # the 100 chart's third line, under the first two
            y -= 27
        x = SIDE + n % 2 * (half + GAP)
        c.setFillColor(INK)
        draw(c, x, y, label, "Atkinson-Bold", 12)
        start = x + width(c, label, "Atkinson-Bold", 12) + 2 * mm
        c.setStrokeColor(INK)
        c.setLineWidth(0.7)
        c.line(start, y - 2, x + half, y - 2)
        name = label.rstrip(":").lower().replace(" ", "_")
        c.acroForm.textfield(name=name, x=start, y=y - 1.5, width=x + half - start, height=16, value="",
                             borderWidth=0, fillColor=None, textColor=INK, fontName="Helvetica", fontSize=11,
                             fieldFlags="", maxlen=None, tooltip=label.rstrip(":"), annotationFlags="print")
    return y


def foot(c, w: dict, pw: float) -> float:
    """The footer, from the paper's foot up, then the line under the chart; returns the top of that line, so the
    chart takes whatever room is left."""
    room = pw - 2 * SIDE
    foot_size = 8.5
    c.setFillColor(MUTED)
    draw(c, SIDE, FOOT, w["guidance"], "Atkinson", foot_size)
    copyright_width = width(c, w["copyright"], "Atkinson", foot_size)
    draw(c, pw - SIDE - copyright_width, FOOT, w["copyright"], "Atkinson", foot_size)
    fy = FOOT
    for line in reversed(wrap(w["footer"], "Atkinson", foot_size, room)):
        fy += foot_size * 1.45
        draw(c, SIDE, fy, line, "Atkinson", foot_size)
    tip_size = 11
    tip = wrap(w["tip"], "Atkinson", tip_size, room)
    tip_top = fy + 8 * mm + len(tip) * tip_size * 1.35
    c.setFillColor(INK)
    ty = tip_top
    for line in tip:
        ty -= tip_size * 1.35
        draw(c, SIDE, ty, line, "Atkinson", tip_size)
    return tip_top


def tick(c, name: str, x: float, y: float, size: float, tip: str) -> None:
    """A tick box drawn on the page, so it prints and can be ticked by hand, with a check box field on top of it."""
    c.setStrokeColor(SLATE)
    c.setLineWidth(0.9)
    c.rect(x, y, size, size, stroke=1, fill=0)
    c.acroForm.checkbox(name=name, x=x, y=y, size=size, checked=False, buttonStyle="check", borderWidth=0,
                        fillColor=None, textColor=INK, fieldFlags="", tooltip=tip, annotationFlags="print")


def weeks(c, w: dict, pw: float, top: float, bottom: float, target: Path) -> None:
    """The 52-week chart (17q), or its reverse (17r): a heading row, then 26 weeks in each of two columns."""
    half = (pw - 2 * SIDE - GAP) / 2
    head_y = top - 34
    rows_top = head_y - 7
    row = (rows_top - bottom) / cw.PER_COLUMN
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
            row_top = rows_top - r * row
            base = row_top - row / 2 - 4.2
            c.setFillColor(INK)
            draw(c, xs[0], base, label, "Atkinson-Bold", 12)
            draw(c, xs[1], base, save, "Atkinson", 12)
            draw(c, xs[2], base, running, "Atkinson", 12)
            tick(c, f"week_{week:02d}", xs[4] - BOX - 1, row_top - row / 2 - BOX / 2, BOX,
                 f"Week {week}: save {save}. Total {running}.")
            c.setStrokeColor(LINE)
            c.setLineWidth(0.6)
            c.line(x0, row_top - row, x0 + half, row_top - row)


def days(c, w: dict, pw: float, top: float, bottom: float, target: Path) -> float:
    """The 1p chart (17r): a column for each month, a row for each day of the month, each day's amount and its tick
    box, and each month's total under its column. Returns the tick boxes' size."""
    room = pw - 2 * SIDE
    day_w = 7 * mm
    col_w = (room - day_w) / 12
    head_y = top - 30
    rows_top = head_y - 6
    total_h = 16
    row = (rows_top - bottom - total_h) / 31
    box = min(DAY_BOX, row - 1.5 * mm)
    if box < DAY_BOX_LEAST:
        raise SystemExit(f"{target.name}: a tick box would be {box / mm:.1f} mm, too small for a pen")
    if width(c, "Total", "Atkinson-Bold", 6.5) > day_w - 1:
        raise SystemExit(f"{target.name}: 'Total' doesn't fit its column")
    c.setFillColor(SLATE)
    draw(c, SIDE, head_y, "Day", "Atkinson-Bold", 8)
    for m, name in enumerate(w["months"]):
        draw(c, SIDE + day_w + m * col_w + 2, head_y, name, "Atkinson-Bold", 9)
    c.setStrokeColor(SLATE)
    c.setLineWidth(1)
    c.line(SIDE, rows_top, pw - SIDE, rows_top)
    grid_bottom = rows_top - 31 * row
    for r in range(31):
        row_top = rows_top - r * row
        base = row_top - row / 2 - DAY_SIZE * 0.36
        c.setFillColor(MUTED)
        draw(c, SIDE, base, str(r + 1), "Atkinson-Bold", DAY_SIZE)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.5)
        c.line(SIDE, row_top - row, pw - SIDE, row_top - row)
    for m in range(12):
        x0 = SIDE + day_w + m * col_w
        c.setStrokeColor(LINE)
        c.setLineWidth(0.5)
        c.line(x0, rows_top, x0, grid_bottom)
        for r, (day, amount, name) in enumerate(w["days"][m]):
            row_top = rows_top - r * row
            base = row_top - row / 2 - DAY_SIZE * 0.36
            if width(c, amount, "Atkinson", DAY_SIZE) + box + 6 > col_w:
                raise SystemExit(f"{target.name}: {amount} and its box don't fit a column")
            c.setFillColor(INK)
            draw(c, x0 + 2, base, amount, "Atkinson", DAY_SIZE)
            tick(c, f"day_{day:03d}", x0 + col_w - box - 2, row_top - row / 2 - box / 2, box,
                 f"{name}: save {amount}")
    c.setStrokeColor(SLATE)
    c.setLineWidth(1)
    c.line(SIDE, grid_bottom, pw - SIDE, grid_bottom)
    base = grid_bottom - total_h / 2 - 2.5
    c.setFillColor(SLATE)
    draw(c, SIDE, base, "Total", "Atkinson-Bold", 6.5)
    c.setFillColor(INK)
    for m, money in enumerate(w["month_totals"]):
        draw(c, SIDE + day_w + m * col_w + 2, base, money, "Atkinson-Bold", DAY_SIZE)
    return box


def hundred(c, w: dict, pw: float, top: float, bottom: float, target: Path) -> float:
    """The 100 chart (17zb): ten rows of ten boxes, each with its number in its top corner. Returns a box's width."""
    gap = 1.6 * mm
    cell = (pw - 2 * SIDE - 9 * gap) / 10
    grid_top = top - 20
    tall = min((grid_top - bottom - 9 * gap) / 10, cell * 1.14)
    field = min(cell - 4 * mm, tall - 8 * mm)
    if tall < cell * 0.95 or field < 9 * mm:
        raise SystemExit(f"{target.name}: a box would be {cell / mm:.1f} x {tall / mm:.1f} mm, too small to colour")
    for n in w["numbers"]:
        row, col = divmod(n - 1, 10)
        x, y = SIDE + col * (cell + gap), grid_top - row * (tall + gap) - tall
        c.setStrokeColor(SLATE)
        c.setLineWidth(0.9)
        c.roundRect(x, y, cell, tall, 1.2 * mm, stroke=1, fill=0)
        c.setFillColor(INK)
        draw(c, x + 1.7 * mm, y + tall - 5 * mm, str(n), "Atkinson-Bold", 12)
        c.acroForm.checkbox(name=f"number_{n:03d}", x=x + (cell - field) / 2, y=y + 1.4 * mm, size=field, checked=False,
                            buttonStyle="check", borderWidth=0, fillColor=None, textColor=INK, fieldFlags="",
                            tooltip=f"Number {n}", annotationFlags="print")
    return cell


def make(chart: str, edition: str, target: Path) -> str:
    e, w = cw.EDITIONS[edition], cw.words(chart, edition)
    paper = PAPERS[e["paper"]]
    pw, ph = paper
    c = Canvas(str(target), pagesize=paper, invariant=1, lang=e["lang"], pageCompression=1,
               initialFontName="Atkinson")
    c.setTitle(w["title"])
    c.setAuthor("Brew & Paper")
    year = "" if chart == "100" else f" for {cw.YEAR}"
    c.setSubject(f"A free printable savings chart{year}, from brewandpaper.co.uk")
    c.setKeywords(f"{chart} savings challenge {cw.fingerprint(chart, edition)}")
    c.setCreator("Brew & Paper")
    c.setProducer("Brew & Paper")
    c.setViewerPreference("DisplayDocTitle", "true")
    top = head(c, w, pw, ph)
    bottom = foot(c, w, pw) + 5 * mm
    note = ""
    if chart == "1p":
        note = f", tick boxes {days(c, w, pw, top, bottom, target) / mm:.1f} mm"
    elif chart == "100":
        note = f", boxes {hundred(c, w, pw, top, bottom, target) / mm:.1f} mm wide"
    else:
        weeks(c, w, pw, top, bottom, target)
    c.showPage()
    c.save()
    return note


def share_picture(brand: Path, pdf: Path, target: Path, heading_words: str, line_under: str) -> None:
    """A chart page's share picture, in og-home.png's style (tools/prepare_assets.home_share_picture), with a render
    of the UK chart where the home page has its hero."""
    import pypdfium2
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    from tools.prepare_assets import GREEN, PAPER

    page = pypdfium2.PdfDocument(str(pdf))[0]
    scale = min(560 / page.get_height(), 600 / page.get_width())        # 17zj: a landscape chart is as wide as fits
    chart = page.render(scale=scale, may_draw_forms=True).to_pil().convert("RGB")
    fonts_dir = brand / "fonts"
    img = Image.new("RGB", (1200, 630), PAPER)
    shadow = Image.new("RGBA", (chart.width + 40, chart.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle((20, 24, chart.width + 20, chart.height + 24), fill=(34, 48, 58, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(9))
    x, y = 1200 - chart.width - 70, (610 - chart.height) // 2
    img.paste(shadow, (x - 20, y - 20), shadow)
    img.paste(chart, (x, y))
    draw_on = ImageDraw.Draw(img)
    draw_on.rectangle((x, y, x + chart.width - 1, y + chart.height - 1), outline=(185, 174, 156))
    logo = Image.open(brand / "logo" / "png" / "brew-and-paper_logo_green.png").convert("RGBA")
    logo.thumbnail((420, 120))
    img.paste(logo, (64, 70), logo)
    heading = ImageFont.truetype(str(fonts_dir / "Fraunces-Variable.ttf"), 50)
    wanted = {"Weight": 600, "Optical Size": 36, "Softness": 0, "Wonky": 0}    # the site's headings (prepare_fonts.py)
    heading.set_variation_by_axes([wanted.get(a["name"].decode() if isinstance(a["name"], bytes) else a["name"],
                                              a["default"]) for a in heading.get_variation_axes()])
    body = ImageFont.truetype(str(fonts_dir / "AtkinsonHyperlegible-Regular.ttf"), 30)
    lines = [""]
    for word in heading_words.split():
        trial = f"{lines[-1]} {word}".strip()
        if draw_on.textlength(trial, font=heading) > x - 64 - 40 and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = trial
    ty = 230
    for line in lines:
        draw_on.text((64, ty), line, font=heading, fill=GREEN)
        ty += 62
    draw_on.text((64, ty + 18), line_under, font=body, fill=GREEN)
    draw_on.text((64, ty + 62), "brewandpaper.co.uk", font=body, fill=GREEN)
    draw_on.rectangle((0, 610, 1200, 630), fill=GREEN)
    img.save(target, optimize=True)


def small_pictures(chart: str, pdf: Path) -> None:
    """The whole page of a UK chart, small, at 1x and 2x (17zb)."""
    import pypdfium2
    from PIL import Image

    page = pypdfium2.PdfDocument(str(pdf))[0]
    SMALL.mkdir(parents=True, exist_ok=True)
    big = page.render(scale=4 * SMALL_WIDTH / page.get_width(), may_draw_forms=False).to_pil().convert("RGB")
    for k, name in ((1, f"{chart}.webp"), (2, f"{chart}-2x.webp")):
        size = (k * SMALL_WIDTH, k * round(SMALL_WIDTH * page.get_height() / page.get_width()))
        big.resize(size, Image.LANCZOS).save(SMALL / name, quality=72, method=6)
        print(f"{name}: {size[0]} x {size[1]}, {(SMALL / name).stat().st_size:,} bytes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    fonts(args.brand)
    OUT.mkdir(parents=True, exist_ok=True)
    for chart in cw.CHARTS:
        for edition in cw.EDITIONS:
            target = ROOT / cw.path(chart, edition).lstrip("/")
            note = make(chart, edition, target)
            print(f"{target.name}: {target.stat().st_size:,} bytes{note}")
    for chart, (target, words) in SHARES.items():
        share_picture(args.brand, ROOT / cw.path(chart, "uk").lstrip("/"), target, words,
                      CALCULATOR_LINE if chart in WITH_CALCULATOR else SHARE_LINE)
        print(f"{target.name}: {target.stat().st_size:,} bytes")
        small_pictures(chart, ROOT / cw.path(chart, "uk").lstrip("/"))


if __name__ == "__main__":
    main()
