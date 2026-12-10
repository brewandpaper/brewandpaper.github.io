"""The free 52-week savings chart for 2027 (prompt 17q): its words, its arithmetic and its two files, with the standard
library only, so the site's build and tests can read them without reportlab. tools/make_chart.py draws the PDFs from
these words; build.py shows the same arithmetic on /52-week-savings-challenge/.
"""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "/assets/charts"
WEEKS = 52
PER_COLUMN = 26
# the two editions: the file's name, its paper, its currency and its language
EDITIONS = {
    "uk": {"file": "52-week-savings-challenge-2027-uk-a4.pdf", "paper": "A4", "symbol": "£", "lang": "en-GB"},
    "us": {"file": "52-week-savings-challenge-2027-us-letter.pdf", "paper": "Letter", "symbol": "$", "lang": "en-US"},
}
TITLE = "52-Week Savings Challenge 2027"
INTRO = "Save {s}1 in week 1, {s}2 in week 2, and so on. By week 52 you'll have {s}1,378."
WRITE_INS = ("Saving for:", "Started on:")
HEADINGS = ("Week", "Save", "Total", "Done")
TIP = ("Prefer it to get easier? Start at {s}52 and work down. Paid monthly? Add up that month's weeks and move it on "
       "payday.")
FOOTER = ("Free from brewandpaper.co.uk. Want it to add up for you? The Savings Challenge Tracker is at "
          "brewandpaper.etsy.com")
GUIDANCE = "Guidance only, not financial advice."
COPYRIGHT = "© 2026 Brew & Paper"
# what tools/make_chart.py's fingerprint covers besides these words: this file and the tool itself (the look)
TOOLS = (ROOT / "tools" / "chart_words.py", ROOT / "tools" / "make_chart.py")


def amount(week: int) -> int:
    """What to save in a week: its number."""
    return week


def total(week: int) -> int:
    """The running total after a week: 1 + 2 + ... + week."""
    return week * (week + 1) // 2


def money(symbol: str, n: int) -> str:
    return f"{symbol}{n:,}"


def path(edition: str) -> str:
    """Where an edition's PDF is on the site."""
    return f"{FOLDER}/{EDITIONS[edition]['file']}"


def words(edition: str) -> dict:
    """Every line the chart prints, for one edition."""
    s = EDITIONS[edition]["symbol"]
    return {"title": TITLE, "intro": INTRO.format(s=s), "write_ins": WRITE_INS, "headings": HEADINGS,
            "rows": [(str(w), money(s, amount(w)), money(s, total(w))) for w in range(1, WEEKS + 1)],
            "tip": TIP.format(s=s), "footer": FOOTER, "guidance": GUIDANCE, "copyright": COPYRIGHT}


def fingerprint(edition: str) -> str:
    """What a chart is made from, as one short code: its words and the tools' own source, so a test fails when either
    changes and the PDF hasn't been made again."""
    w = words(edition)
    parts = [edition, *EDITIONS[edition].values(), w["title"], w["intro"], *w["write_ins"], *w["headings"],
             *("|".join(r) for r in w["rows"]), w["tip"], w["footer"], w["guidance"], w["copyright"]]
    parts += [p.read_text(encoding="utf-8") for p in TOOLS]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]
