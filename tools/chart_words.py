"""The free savings charts (prompts 17q, 17r and 17zb): their words, their arithmetic and their files, with the
standard library only, so the site's build and tests can read them without reportlab. tools/make_chart.py draws the
PDFs from these words; build.py shows the same arithmetic on each chart's page.

Four charts, each in two editions (UK on A4 in pounds, US on US Letter in dollars):

- "52-week" (17q): £1 in week 1 up to £52 in week 52, 1,378 in all;
- "52-week-reverse" (17r): the same weeks the other way round, £52 down to £1;
- "1p" (17r): 1p on 1 January up to £3.65 on 31 December, 667.95 over 2027's 365 days, a column for each month;
- "100" (17zb): the numbers 1 to 100, once each in any order, each worth whatever its reader writes in. No year: it
  starts any day.
"""

import hashlib
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "/assets/charts"
YEAR = 2027
WEEKS = 52
PER_COLUMN = 26
DAYS = 365                      # 2027 isn't a leap year
NUMBERS = 100                   # the 100 chart: ten rows of ten
WORTHS = (1, 10, 50, 100)       # what its page's table says a number could be worth, in pennies
EDITIONS = {
    "uk": {"paper": "A4", "symbol": "£", "lang": "en-GB"},
    "us": {"paper": "Letter", "symbol": "$", "lang": "en-US"},
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
CHARTS = {
    "52-week": {
        "files": {"uk": "52-week-savings-challenge-2027-uk-a4.pdf",
                  "us": "52-week-savings-challenge-2027-us-letter.pdf"},
        "title": {"uk": "52-Week Savings Challenge 2027", "us": "52-Week Savings Challenge 2027"},
        "intro": "Save {s}1 in week 1, {s}2 in week 2, and so on. By week 52 you'll have {s}1,378.",
        "tip": "Prefer it to get easier? Start at {s}52 and work down. Paid monthly? Add up that month's weeks and move "
               "it on payday.",
    },
    "52-week-reverse": {
        "files": {"uk": "52-week-savings-challenge-2027-reverse-uk-a4.pdf",
                  "us": "52-week-savings-challenge-2027-reverse-us-letter.pdf"},
        "title": {"uk": "52-Week Savings Challenge 2027: Reverse", "us": "52-Week Savings Challenge 2027: Reverse"},
        "intro": "Save {s}52 in week 1, {s}51 in week 2, and so on down to {s}1. By week 52 you'll have {s}1,378.",
        "tip": "Paid monthly? Add up that month's weeks and move it on payday.",
    },
    "1p": {
        "files": {"uk": "1p-savings-challenge-2027-uk-a4.pdf", "us": "penny-savings-challenge-2027-us-letter.pdf"},
        "title": {"uk": "1p Savings Challenge 2027", "us": "365-Day Penny Challenge 2027"},
        "intro": {"uk": "Save 1p on 1 January, 2p on 2 January, and so on. By 31 December you'll have £667.95.",
                  "us": "Save 1¢ on January 1, 2¢ on January 2, and so on. By December 31 you'll have $667.95."},
        "tip": "Prefer it to get easier? Start at {s}3.65 and work down. Paid monthly? Move each month's total on "
               "payday.",
    },
    "100": {
        "files": {"uk": "100-savings-challenge-uk-a4.pdf", "us": "100-savings-challenge-us-letter.pdf"},
        "title": {"uk": "100 Savings Challenge", "us": "100 Savings Challenge"},
        "intro": {"uk": "Save each number once, in any order, and tick or colour its box.",
                  "us": "Save each number once, in any order, and check off or color its box."},
        "tip": {"uk": "At 1p a number it adds up to £50.50; at 10p, £505; at 50p, £2,525; at £1, £5,050.",
                "us": "At 1¢ a number it adds up to $50.50; at 10¢, $505; at 50¢, $2,525; at $1, $5,050."},
        "write_ins": ("Name:", "Saving for:", "Each number is worth:"),
    },
}
WRITE_INS = ("Saving for:", "Started on:")
HEADINGS = ("Week", "Save", "Total", "Done")
FOOTER = ("Free from brewandpaper.co.uk. Want it to add up for you? The Savings Challenge Tracker is at "
          "brewandpaper.etsy.com")
GUIDANCE = "Guidance only, not financial advice."
COPYRIGHT = "© 2026 Brew & Paper"
# what tools/make_chart.py's fingerprint covers besides these words: this file and the tool itself (the look)
TOOLS = (ROOT / "tools" / "chart_words.py", ROOT / "tools" / "make_chart.py")


# ---- the 52-week charts: whole pounds ---------------------------------------------------------------------------------
def amount(week: int, reverse: bool = False) -> int:
    """What to save in a week: its number, or 53 less its number in reverse."""
    return WEEKS + 1 - week if reverse else week


def total(week: int, reverse: bool = False) -> int:
    """The running total after a week."""
    return sum(amount(w, reverse) for w in range(1, week + 1))


def money(symbol: str, n: int) -> str:
    return f"{symbol}{n:,}"


# ---- the 1p chart: pennies --------------------------------------------------------------------------------------------
def day_date(day: int) -> date:
    """The date of a day of 2027, 1 to 365."""
    return date(YEAR, 1, 1) + timedelta(days=day - 1)


def month_days(month: int) -> list[int]:
    """The days of 2027 (1 to 365) that fall in a month (1 to 12)."""
    return [d for d in range(1, DAYS + 1) if day_date(d).month == month]


def pennies_total(days) -> int:
    """What those days save, in pennies: each day saves its number."""
    return sum(days)


def pounds(symbol: str, pennies: int) -> str:
    """Pennies as money: £4.96, £667.95."""
    return f"{symbol}{pennies // 100:,}.{pennies % 100:02d}"


def day_amount(edition: str, day: int) -> str:
    """A day's amount as its chart shows it: 1p to 99p, then £1.00 to £3.65 (1¢ to 99¢, then $1.00 to $3.65)."""
    if day < 100:
        return f"{day}{'p' if edition == 'uk' else '¢'}"
    return pounds(EDITIONS[edition]["symbol"], day)


def day_name(edition: str, day: int) -> str:
    d = day_date(day)
    return f"{d.day} {MONTHS[d.month - 1]}" if edition == "uk" else f"{MONTHS[d.month - 1]} {d.day}"


def through_month(month: int) -> int:
    """The running total, in pennies, at the end of a month."""
    return pennies_total(d for m in range(1, month + 1) for d in month_days(m))


# ---- the 100 chart ----------------------------------------------------------------------------------------------------
def hundred_total(worth: int) -> int:
    """What the numbers 1 to 100 come to, in pennies, when each is worth this many."""
    return sum(n * worth for n in range(1, NUMBERS + 1))


def short(symbol: str, pennies: int) -> str:
    """Money without needless pennies: 50p, £1, £50.50, £5,050."""
    if pennies < 100:
        return f"{pennies}{'p' if symbol == '£' else '¢'}"
    return money(symbol, pennies // 100) if pennies % 100 == 0 else pounds(symbol, pennies)


# ---- the 1p challenge by week (17zb) ----------------------------------------------------------------------------------
def penny_week(week: int) -> int:
    """A week's seven days of the 1p challenge, in pennies: 28 in week 1, 49 more each week. Day 365 is on its own."""
    return pennies_total(range(7 * week - 6, 7 * week + 1))


# ---- files and words --------------------------------------------------------------------------------------------------
def path(chart: str, edition: str) -> str:
    """Where a chart's PDF is on the site."""
    return f"{FOLDER}/{CHARTS[chart]['files'][edition]}"


def words(chart: str, edition: str) -> dict:
    """Every line a chart prints, for one edition."""
    c, s = CHARTS[chart], EDITIONS[edition]["symbol"]
    intro, tip = (c[k][edition] if isinstance(c[k], dict) else c[k].format(s=s) for k in ("intro", "tip"))
    out = {"title": c["title"][edition], "intro": intro, "write_ins": c.get("write_ins", WRITE_INS), "tip": tip,
           "footer": FOOTER, "guidance": GUIDANCE, "copyright": COPYRIGHT}
    if chart == "1p":
        out["months"] = [m[:3] for m in MONTHS]
        out["days"] = [[(d, day_amount(edition, d), day_name(edition, d)) for d in month_days(m)] for m in range(1, 13)]
        out["month_totals"] = [pounds(s, pennies_total(month_days(m))) for m in range(1, 13)]
    elif chart == "100":
        out["numbers"] = list(range(1, NUMBERS + 1))
    else:
        reverse = chart == "52-week-reverse"
        out["headings"] = HEADINGS
        out["rows"] = [(str(w), money(s, amount(w, reverse)), money(s, total(w, reverse)))
                       for w in range(1, WEEKS + 1)]
    return out


def fingerprint(chart: str, edition: str) -> str:
    """What a chart is made from, as one short code: its words and the tools' own source, so a test fails when either
    changes and the PDF hasn't been made again."""
    parts = [chart, edition, CHARTS[chart]["files"][edition], *EDITIONS[edition].values(), repr(words(chart, edition))]
    parts += [p.read_text(encoding="utf-8") for p in TOOLS]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]
