"""Clean pictures of our spreadsheets for the site's pictures (prompt 17l): a part of a tab of a filled example, as
LibreOffice prints it, so there are no gridlines, column letters, row numbers or sheet tabs, only the cells as the
buyer fills them in. tools/prepare_assets.py puts them on the screens of the laptop, tablet and phone.

    python tools/render_screens.py --product "<brew-and-paper>" --images "<the Brew & Paper images folder>"

It needs LibreOffice (soffice), openpyxl and pypdfium2: run it with the product repo's Python. It reads the built
filled examples in the product repo's dist/ and writes <images>/website-screens/<name>.png, which prepare_assets.py
reads. Paths below are relative to the folders given, so nothing about the computer they came from is in this public
repo.
"""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import openpyxl
import pypdfium2
from openpyxl.worksheet.header_footer import HeaderFooter
from PIL import Image, ImageChops

REGISTER = "dist/what-exists-register/v1.1/Brew-and-Paper_What-Exists-Register_v1.1_filled-example.xlsx"
BOOKS = "dist/book-tracker/v1.0/Book-Tracker_Filled-example_v1.0.xlsx"
HABITS = "dist/habit-tracker/v1.0/_previews/Habit-Tracker_Filled-preview.xlsx"         # 17zj: built at its tag
WEDDING = "dist/wedding-planner/v1.0/_previews/Wedding-Planner_Filled-preview.xlsx"      # 17zj: and this at its own
PAYCHECKS = "dist/paycheck-budget/v1.0/_previews/Paycheck-Budget_Filled-preview.xlsx"    # 17zl: built at its tag
MEALS = "dist/meal-planner/v1.0/Meal-Planner_Filled-example_v1.0.xlsx"                  # 17zm: as released, at its tag
OUT = "website-screens"
# name: (workbook, tab, the cells to show). The laptop shows only the register's Summary's first three columns, so
# its words are big enough to read on a desktop; a tablet shows a tab as it opens; a phone, its first columns.
SHOTS = {
    "register-summary-laptop": (REGISTER, "Summary", "A1:C15"),
    "register-summary-tablet": (REGISTER, "Summary", "A1:E30"),
    "register-bank-phone": (REGISTER, "Bank and savings", "A1:B30"),
    "books-dashboard-tablet": (BOOKS, "Dashboard", "A1:J34"),
    "books-library-phone": (BOOKS, "Library", "A1:B30"),
    # 17zj: a table that's cut short stops at a cell's own line, so every cell still shows its lines
    "habits-january-tablet": (HABITS, "January", "A1:Q15"),
    "habits-year-phone": (HABITS, "Year", "A1:D38"),
    "wedding-budget-tablet": (WEDDING, "Budget", "A1:G30"),
    "wedding-guests-phone": (WEDDING, "Guest list", "A1:C30"),
    "paycheck-bills-tablet": (PAYCHECKS, "Paychecks", "N3:Q18"),       # 17zl: the panel with one paycheck's bills
    "paycheck-calendar-phone": (PAYCHECKS, "Bill calendar", "A1:E42"),
    "meals-week-tablet": (MEALS, "Week 1", "A1:H13"),                  # 17zm: the whole week, nothing cut short
    "meals-shopping-phone": (MEALS, "Shopping list", "A1:E31"),        # the last whole row the phone has room for
}
# and the US edition's pages for its card, copied as the build drew them: the filled "open this first" page, the cover
# and the filled bank page, as the England and Wales card shows its own three
US_PAGES = "dist/if-anything-happens-file/us-v1.0/_previews"
PAGES = {"iahf-us-open-this-first": "example_p01.png", "iahf-us-cover": "file_p01.png", "iahf-us-bank": "example_p02.png"}
SCALE = 4                      # PDFium's scale: 288 pixels an inch, so the 3x pictures stay sharp


def soffice() -> str:
    found = os.environ.get("SOFFICE") or shutil.which("soffice.com") or shutil.which("soffice")
    default = Path("C:/Program Files/LibreOffice/program/soffice.com")
    if not found and default.exists():
        found = str(default)
    if not found:
        raise SystemExit("LibreOffice (soffice) isn't on this computer: set SOFFICE to it")
    return found


def render(workbook: Path, tab: str, cells: str, target: Path) -> tuple[int, int]:
    """One part of one tab, printed on one page with nothing around it, as a PNG trimmed to the cells."""
    wb = openpyxl.load_workbook(workbook)
    for ws in wb.worksheets:
        if ws.title != tab:
            ws.sheet_state = "hidden"
            ws.print_area = None            # LibreOffice still prints a hidden tab that has its own print area
    ws = wb[tab]
    ws.sheet_state = "visible"
    wb.active = wb.sheetnames.index(tab)
    ws.print_area = cells
    ws.print_options.gridLines = False
    ws.print_options.headings = False
    ws.HeaderFooter = HeaderFooter()        # no copyright line or page number: the picture is the screen
    ws.page_margins.left = ws.page_margins.right = ws.page_margins.top = ws.page_margins.bottom = 0.2
    ws.page_margins.header = ws.page_margins.footer = 0
    ws.page_setup.paperSize = ws.PAPERSIZE_A3
    ws.page_setup.orientation = "portrait"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1
    ws.print_options.horizontalCentered = ws.print_options.verticalCentered = False
    with tempfile.TemporaryDirectory() as tmp:
        single = Path(tmp) / "shot.xlsx"
        wb.save(single)
        profile = (Path(tmp) / "profile").as_uri()
        subprocess.run([soffice(), f"-env:UserInstallation={profile}", "--headless", "--convert-to", "pdf",
                        "--outdir", tmp, str(single)], check=True, capture_output=True, timeout=300)
        pdf = pypdfium2.PdfDocument(Path(tmp) / "shot.pdf")
        image = pdf[0].render(scale=SCALE).to_pil().convert("RGB")
        pdf.close()
    box = ImageChops.difference(image, Image.new("RGB", image.size, "white")).getbbox()
    pad = 6 * SCALE
    image = image.crop((max(0, box[0] - pad), max(0, box[1] - pad), box[2] + pad, box[3] + pad))
    image.save(target, optimize=True)
    return image.size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--product", required=True, type=Path, help="the brew-and-paper repo, with its products built")
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--only", nargs="+", choices=sorted(SHOTS), help="render these and copy no pages")
    args = parser.parse_args()
    out = args.images / OUT
    out.mkdir(exist_ok=True)
    for name in args.only or SHOTS:
        workbook, tab, cells = SHOTS[name]
        size = render(args.product / workbook, tab, cells, out / f"{name}.png")
        print(f"{name}: {size[0]} x {size[1]}")
    if not args.only:
        for name, page in PAGES.items():
            shutil.copyfile(args.product / US_PAGES / page, out / f"{name}.png")
            print(f"{name}: copied from {page}")


if __name__ == "__main__":
    main()
