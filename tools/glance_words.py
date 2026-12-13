"""The free Making Tax Digital year at a glance (prompt 17s, with 17t's footer): its words and its file, with the
standard library only, so the site's build and tests can read them without reportlab. tools/make_mtd_glance.py draws
the PDF from these words. HQ wrote every line (13 December 2026) and checked the facts on GOV.UK the same day; the
footer is 17u's.
"""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = "making-tax-digital-first-year-2027-uk-a4.pdf"
PATH = f"/assets/charts/{FILE}"
TITLE = "Making Tax Digital: your first year at a glance"
INTRO = "For sole traders and landlords joining on 6 April 2027 (2027 to 2028 tax year)"
HEADINGS = ("Quarter", "Covers", "Send your update by", "Sent on")
ROWS = (("1", "6 April to 5 July 2027", "7 August 2027"),
        ("2", "6 July to 5 October 2027", "7 November 2027"),
        ("3", "6 October 2027 to 5 January 2028", "7 February 2028"),
        ("4", "6 January to 5 April 2028", "7 May 2028"))
TICK = "Tax return for 2027 to 2028 sent, and any tax paid, by 31 January 2029"
GENTLER = ("Your first year is gentler",
           "There are no penalty points for late quarterly updates in your first tax year. It's still worth sending "
           "each one on time, because your tax return can't be finished until all four are in.")
CATCH_UP = ("The 20-minute catch-up", (
    "Make a brew and gather the last three months' bank statements, invoices and receipts.",
    "Check every bit of income and every expense is in your software or spreadsheet.",
    "Send the quarterly update, and write down the date you sent it.",
    "Note anything to ask your accountant before the tax return."))
FOOTER = ("Guidance only, not tax advice. Not connected to HMRC or endorsed by it. Check the latest on GOV.UK. · "
          "brewandpaper.co.uk")                                                        # 17u
COPYRIGHT = "© 2026 Brew & Paper"
# what the fingerprint covers besides these words: this file and the tool that draws the page (the look)
TOOLS = (ROOT / "tools" / "glance_words.py", ROOT / "tools" / "make_mtd_glance.py")


def words() -> dict:
    return {"title": TITLE, "intro": INTRO, "headings": HEADINGS, "rows": ROWS, "tick": TICK, "gentler": GENTLER,
            "catch_up": CATCH_UP, "footer": FOOTER, "copyright": COPYRIGHT}


def fingerprint() -> str:
    """What the page is made from, as one short code: its words and the tools' own source, so a test fails when either
    changes and the PDF hasn't been made again."""
    parts = [FILE, repr(words())] + [p.read_text(encoding="utf-8") for p in TOOLS]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]
