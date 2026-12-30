"""The free monthly habit tracker (prompt 17zj): its words, its one sum and its files, with the standard library only,
so the site's build and tests can read them without reportlab. tools/make_habit_chart.py draws the PDFs from these
words; build.py works out the page's table of targets from `target`.

One chart in two editions: A4 in UK English and US Letter in US English. It has no year on it, so it's for any month.
It is a simpler chart of its own, not the printable month that comes with the Habit Tracker spreadsheet.
"""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "/assets/charts"
CHART = "habit-tracker"
HABITS, DAYS = 10, 31
MONTH = 30                      # the page's table is for a 30-day month
FILES = {"uk": "monthly-habit-tracker-uk-a4.pdf", "us": "monthly-habit-tracker-us-letter.pdf"}
EDITIONS = {"uk": {"paper": "A4", "lang": "en-GB"}, "us": {"paper": "Letter", "lang": "en-US"}}
WORDS = {
    "title": "Monthly Habit Tracker",
    "intro": {"uk": "Write down up to ten habits and how many days a week you're aiming for. Tick each day you do them.",
              "us": "Write down up to ten habits and how many days a week you're aiming for. Check off each day you do "
                    "them."},
    "write_ins": ("Month:", "Name:"),
    "headings": ("Habit", "Days a week", {"uk": "Tick the days you did it", "us": "Check off the days you did it"},
                 "Total"),
    "note": "What went well, and one small change for next month",
    "tip": "A shorter month? Leave the last boxes empty.",
    "footer": "Free from brewandpaper.co.uk. Want it counted for you? The Habit Tracker is at brewandpaper.etsy.com",
    "copyright": "© 2026 Brew & Paper",
}
# what the fingerprint covers besides these words: this file, the tool, and the savings charts' tool it draws with
TOOLS = tuple(ROOT / "tools" / name for name in ("habit_words.py", "make_habit_chart.py", "make_chart.py"))


def target(days_a_week: int, month: int = MONTH) -> int:
    """How many days a month a habit is aiming for: the weeks in the month times its days a week, to the nearest whole
    day. Sevenths are never exactly halfway, so there's only one nearest."""
    return (2 * month * days_a_week + 7) // 14


def path(chart: str, edition: str) -> str:
    """Where the chart's PDF is on the site. `chart` is there so a page can ask any chart's words the same way."""
    if chart != CHART:
        raise KeyError(chart)
    return f"{FOLDER}/{FILES[edition]}"


def words(edition: str) -> dict:
    """Every line the chart prints, for one edition."""
    def pick(value):
        return value[edition] if isinstance(value, dict) else value
    return {key: tuple(pick(v) for v in value) if isinstance(value, tuple) else pick(value)
            for key, value in WORDS.items()}


def fingerprint(edition: str) -> str:
    """What the chart is made from, as one short code: its words and its tools' own source, so a test fails when either
    changes and the PDF hasn't been made again."""
    parts = [CHART, edition, FILES[edition], *EDITIONS[edition].values(), repr(words(edition))]
    parts += [p.read_text(encoding="utf-8") for p in TOOLS]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]
