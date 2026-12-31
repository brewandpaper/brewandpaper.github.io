"""Tests for the free savings charts and their pages (prompts 17q, 17r and 17zb). Standard library only, like the
site's other tests:

    python -m unittest discover -s tests -v

The PDFs are made by tools/make_chart.py (it needs reportlab), so these tests read the files in assets/charts/ as
committed, and fail if their words or the tool changed after they were made (the fingerprint in their keywords).
"""

import json
import re
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
from tools import chart_words as cw  # noqa: E402
from test_site import CHART_PAGE, CLAIMS, HUNDRED_PAGE, ONE_P_PAGE, SAVINGS_PAGE, Page, build_into, pdf_text_runs  # noqa: E402

MM = 72 / 25.4
PAPERS = {"A4": (595.2756, 841.8898), "Letter": (612, 792)}
EDGE = 10 * MM                       # nothing nearer the paper's edge than this, so it prints whole at 100%
FILES = {   # 17q and 17r: each chart's two files, by the names HQ gave
    ("52-week", "uk"): "52-week-savings-challenge-2027-uk-a4.pdf",
    ("52-week", "us"): "52-week-savings-challenge-2027-us-letter.pdf",
    ("52-week-reverse", "uk"): "52-week-savings-challenge-2027-reverse-uk-a4.pdf",
    ("52-week-reverse", "us"): "52-week-savings-challenge-2027-reverse-us-letter.pdf",
    ("1p", "uk"): "1p-savings-challenge-2027-uk-a4.pdf",
    ("1p", "us"): "penny-savings-challenge-2027-us-letter.pdf",
    ("100", "uk"): "100-savings-challenge-uk-a4.pdf",                       # 17zb
    ("100", "us"): "100-savings-challenge-us-letter.pdf",
}
TITLES = {("52-week", "uk"): "52-Week Savings Challenge 2027", ("52-week", "us"): "52-Week Savings Challenge 2027",
          ("52-week-reverse", "uk"): "52-Week Savings Challenge 2027: Reverse",
          ("52-week-reverse", "us"): "52-Week Savings Challenge 2027: Reverse",
          ("1p", "uk"): "1p Savings Challenge 2027", ("1p", "us"): "365-Day Penny Challenge 2027",
          ("100", "uk"): "100 Savings Challenge", ("100", "us"): "100 Savings Challenge"}
# 17r: the 1p chart's month totals, in pennies, as HQ gave them
MONTH_TOTALS = [496, 1274, 2325, 3165, 4216, 4995, 6107, 7068, 7755, 8959, 9585, 10850]
PAGES_HQ = {
    CHART_PAGE: {
        "title": "52-Week Savings Challenge 2027: Free Money Saving Chart",
        "h1": "The 52-week savings challenge for 2027: a free money saving chart and calculator",
        "description": "A free 52-week savings calculator and one-page chart for 2027. Save £1 in week 1 and £52 in "
                       "week 52, and you'll have £1,378. No sign-up.",
        "buttons": [("52-week", "Download the UK chart (A4, £)"), ("52-week", "Download the US chart (US Letter, $)")],
        "in_short": "In short: the 52-week savings challenge means saving £1 in week one, £2 in week two and so on. "
                    "After 52 weeks you'll have £1,378. A calculator and a free money saving chart to print are below.",
        "h2": ["52-week challenge calculator", "What's on the chart",                                     # 17zb
               "How it adds up", "The 52-week challenge week by week", "Monthly totals, if you're paid monthly",      # 17zf
               "Want a bigger or smaller total?", "The catch, and two ways round it", "Want it to add up for you?",
               "Questions and answers", "More on savings challenges"],
        "questions": ["How much do you save with the 52-week challenge?", "How much is the yearly savings challenge?",      # 17zf
                      "Can I do it as a Friday savings challenge?",                                                  # 17zg
                      "What's the reverse 52-week challenge?",
                      "Can I do it if I'm paid monthly?", "What's the 52-week envelope challenge?",        # 17z
                      "Can I start the 52-week challenge late?"],                                                    # 17zc
        "more": ["/1p-savings-challenge/", "/100-day-savings-challenge/", "/savings-challenges/", "/money/", "/habit-tracker/"],
    },
    ONE_P_PAGE: {
        "title": "1p Savings Challenge Chart 2027: Monthly Totals & Calculator",
        "h1": "The 1p savings challenge for 2027: calculator and free printable chart",
        "description": "A free 1p savings challenge calculator and printable chart for 2027. Save 1p on 1 January, "
                       "£3.65 on 31 December, and you'll have £667.95. No sign-up.",
        "buttons": [("1p", "Download the UK chart (A4, £)"),
                    ("1p", "Download the US penny challenge chart (US Letter, $)")],
        "in_short": "In short: the 1p savings challenge means saving 1p on 1 January, 2p on 2 January and so on, up to "
                    "£3.65 on 31 December. Over the 365 days of 2027 you'll save £667.95, and December alone comes "
                    "to £108.50. A calculator and a free printable chart are below.",
        "h2": ["1p challenge calculator", "What's on the chart",                                          # 17zb
               "How it adds up", "1p challenge monthly totals", "1p challenge weekly amounts",                     # 17zf
               "A bigger daily step: 2p, 5p or 10p",                                                       # 17zg
               "The catch, and three ways round it", "Want it to add up for you?",
               "Questions and answers", "More on savings challenges"],
        "questions": ["How much does the 1p challenge save in a year?", "How much is December in the 1p challenge?",
                      "Can I do the 1p challenge monthly?", "Can I start the 1p challenge late?"],               # 17zc
        "more": ["/52-week-savings-challenge/", "/100-day-savings-challenge/", "/savings-challenges/", "/money/",
                 "/habit-tracker/"],
    },
    HUNDRED_PAGE: {                                                                                        # 17zb
        "title": "100 Savings Challenge: Free Printable 1 to 100 Chart",
        "h1": "The 100 savings challenge, with a free printable 1 to 100 chart",
        "description": "A free printable 100 savings challenge chart. Save 1p to £1 once each for £50.50, or £1 to £100 "
                       "for £5,050. One page, no sign-up.",
        "buttons": [("100", "Download the UK chart (A4, £)"), ("100", "Download the US chart (US Letter, $)")],
        "in_short": "In short: save 1p to £1 once each and you'll have £50.50. Save £1 to £100 once each and you'll have "
                    "£5,050. A free printable chart is below.",
        "h2": ["How to do it", "What should each number be worth?", "The catch", "Want it to add up for you?",
               "Questions and answers", "More on savings challenges"],
        "questions": ["How much does the 100 savings challenge save?", "Does it have to be 100 days?",
                      "How is it different from the 100 envelope challenge?"],
        "more": ["/1p-savings-challenge/", "/52-week-savings-challenge/", "/savings-challenges/", "/habit-tracker/"],
    },
}
NOTE = "No sign-up. Free for your own household. To share it, please link to this page."
TRACKER = "https://brewandpaper.etsy.com/listing/4611107664"
PACK_UK = "https://brewandpaper.etsy.com/listing/4621380457"
PACK_US = "https://brewandpaper.etsy.com/listing/4628514083"


def pdf_objects(pdf: bytes) -> dict[int, bytes]:
    """Each object's dictionary, by number (reportlab writes one object per `n 0 obj`)."""
    return {int(n): body for n, body in re.findall(rb"\n(\d+) 0 obj\n(.*?)\nendobj", pdf, re.S)}


def content_stream(pdf: bytes) -> str:
    """The page's drawing, uncompressed."""
    m = re.search(rb"/Contents (\d+) 0 R", pdf)
    body = pdf_objects(pdf)[int(m.group(1))]
    data = body[body.index(b"stream") + 6:body.rindex(b"endstream")].strip(b"\r\n")
    if b"/ASCII85Decode" in body:
        import base64
        data = base64.a85decode(data.strip().removesuffix(b"~>"))
    return (zlib.decompress(data) if b"/FlateDecode" in body else data).decode("latin-1")


def widgets(pdf: bytes) -> list[bytes]:
    return [b for b in pdf_objects(pdf).values() if b"/Subtype /Widget" in b]


def rect(widget: bytes) -> tuple[float, ...]:
    return tuple(float(n) for n in re.search(rb"/Rect \[ ?([\d. ]+)\]", widget).group(1).split())


def sentence_count(text: str) -> int:
    return len(re.findall(r"[.!?](?:\s|$)", text))


class TheArithmetic(unittest.TestCase):
    """17q and 17r: worked out here by hand, against the one module the PDFs and the pages both use."""

    def test_the_52_week_chart(self):
        self.assertEqual([cw.amount(w) for w in range(1, 53)], list(range(1, 53)))
        running = 0
        for week in range(1, 53):
            running += week
            self.assertEqual(cw.total(week), running, week)
        self.assertEqual([cw.total(w) for w in (13, 26, 39, 52)], [91, 351, 780, 1378])
        self.assertEqual(sum(cw.amount(w) for w in (49, 50, 51, 52)), 202)
        self.assertEqual(cw.total(52) - cw.total(26), 1027)           # the page: "the other £1,027"
        self.assertEqual(cw.money("£", 1378), "£1,378")

    def test_the_reverse_chart(self):
        self.assertEqual([cw.amount(w, reverse=True) for w in range(1, 53)], list(range(52, 0, -1)))
        running = 0
        for week in range(1, 53):
            running += 53 - week
            self.assertEqual(cw.total(week, reverse=True), running, week)
        self.assertEqual(cw.total(4, reverse=True), 202)                                   # the first four weeks
        self.assertEqual(sum(cw.amount(w, reverse=True) for w in (49, 50, 51, 52)), 10)    # the last four
        self.assertEqual(cw.total(52, reverse=True), 1378)

    def test_the_1p_chart(self):
        self.assertEqual(cw.DAYS, 365)
        days = [d for m in range(1, 13) for d in cw.month_days(m)]
        self.assertEqual(days, list(range(1, 366)), "every day of 2027 once, in order")
        self.assertEqual([len(cw.month_days(m)) for m in range(1, 13)], [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
        self.assertEqual([cw.pennies_total(cw.month_days(m)) for m in range(1, 13)], MONTH_TOTALS)
        self.assertEqual(sum(range(1, 366)), 66795)
        self.assertEqual(cw.pounds("£", sum(MONTH_TOTALS)), "£667.95")
        self.assertEqual([cw.through_month(m) for m in (3, 6, 9, 12)], [4095, 16471, 37401, 66795])
        self.assertEqual(sum(MONTH_TOTALS[:4]), 7260)                                     # January to April: £72.60
        self.assertEqual(MONTH_TOTALS[-1], 10850)
        self.assertEqual(66795 - 16471, 50324)                                           # "the other £503.24"
        self.assertEqual([cw.day_amount("uk", d) for d in (1, 99, 100, 365)], ["1p", "99p", "£1.00", "£3.65"])
        self.assertEqual([cw.day_amount("us", d) for d in (1, 99, 100, 365)], ["1¢", "99¢", "$1.00", "$3.65"])
        self.assertEqual(sum(366 - d for d in cw.month_days(12)), 496)                   # December in reverse


class ThePDFs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {key: (ROOT / cw.path(*key).lstrip("/")).read_bytes() for key in FILES}

    def test_named_and_sized_as_hq_asks(self):
        self.assertEqual({(c, e): cw.CHARTS[c]["files"][e] for c in cw.CHARTS for e in cw.EDITIONS}, FILES)
        for key, pdf in self.files.items():
            self.assertTrue(pdf.startswith(b"%PDF-"), key)
            self.assertLess(len(pdf), 300 * 1024, key)

    def test_made_from_the_words_and_tools_as_they_are_now(self):
        for (chart, edition), pdf in self.files.items():
            keywords = re.search(rb"/Keywords \((.*?)\)", pdf).group(1).decode()
            self.assertEqual(keywords, f"{chart} savings challenge {cw.fingerprint(chart, edition)}",
                             f"{chart} {edition}: make the charts again with tools/make_chart.py")

    def test_one_page_on_its_paper_with_its_title_and_language(self):
        for (chart, edition), pdf in self.files.items():
            key = (chart, edition)
            self.assertEqual(len(re.findall(rb"/Type /Page\b", pdf)), 1, key)
            box = [float(n) for n in re.search(rb"/MediaBox \[ ?([\d. ]+)\]", pdf).group(1).split()]
            width, height = PAPERS[cw.EDITIONS[edition]["paper"]]
            self.assertAlmostEqual(box[2], width, places=2, msg=key)
            self.assertAlmostEqual(box[3], height, places=2, msg=key)
            self.assertIn(f"/Title ({TITLES[key]})".encode(), pdf, key)
            self.assertIn(f"/Lang ({cw.EDITIONS[edition]['lang']})".encode(), pdf, key)
            self.assertIn(b"/DisplayDocTitle true", pdf, key)

    def test_the_fonts_are_embedded(self):
        """Every font the page draws with is in the file (a subset of it). The fields' typed text and tick use the
        viewer's own Helvetica and ZapfDingbats, as the product repo's fillable PDFs do: they're in every PDF viewer."""
        for key, pdf in self.files.items():
            objects = pdf_objects(pdf)
            fonts_ref = re.search(rb"/Resources <<\s*/Font (\d+) 0 R", pdf)
            names = re.findall(rb"/(F\d+(?:\+\d+)?) (\d+) 0 R", objects[int(fonts_ref.group(1))])
            self.assertGreaterEqual(len(names), 4, key)
            for _, n in names:
                font = objects[int(n)]
                descendant = re.search(rb"/DescendantFonts \[ ?(\d+) 0 R", font)
                if descendant:
                    font = objects[int(descendant.group(1))]
                descriptor = objects[int(re.search(rb"/FontDescriptor (\d+) 0 R", font).group(1))]
                self.assertIn(b"/FontFile2", descriptor, key)
            used = {run_font for run_font, _ in pdf_text_runs(pdf)}
            self.assertEqual(used, {"Fraunces-9ptBlack", "AtkinsonHyperlegible-Regular", "AtkinsonHyperlegible-Bold",
                                    "Arimo-Regular", "Arimo-Bold"}, key)

    def test_the_write_ins_and_every_tick_box_are_working_fields_in_the_charts_order(self):
        for (chart, edition), pdf in self.files.items():
            key = (chart, edition)
            self.assertIn(b"/AcroForm", pdf, key)
            found = widgets(pdf)
            names = [re.search(rb"/T \((.*?)\)", w).group(1).decode() for w in found]
            ticks = {"1p": [f"day_{d:03d}" for d in range(1, 366)],
                     "100": [f"number_{n:03d}" for n in range(1, 101)]}.get(chart, [f"week_{w:02d}" for w in range(1, 53)])
            lines = ["name", "saving_for", "each_number_is_worth"] if chart == "100" else ["saving_for", "started_on"]
            self.assertEqual(names, lines + ticks,
                             f"{key}: in the chart's order, so Tab goes through them in that order")
            least = 4 * MM if chart == "1p" else 5 * MM
            for w in found:
                kind = b"/FT /Tx" if b"/FT /Tx" in w else b"/FT /Btn"
                self.assertIn(kind, w, key)
                self.assertIn(b"/AP", w, f"{key}: each field draws itself")
                self.assertNotIn(b"/Ff 1", w, f"{key}: not read-only")
                x0, y0, x1, y1 = rect(w)
                if kind == b"/FT /Btn":
                    self.assertGreaterEqual(min(x1 - x0, y1 - y0), least - 0.01, f"{key}: big enough for a pen")
            self.assertEqual(sum(b"/FT /Btn" in w for w in found), len(ticks), key)
            self.assertEqual(sum(b"/FT /Tx" in w for w in found), len(lines), key)
            self.assertNotIn(b"/Tabs", pdf, f"{key}: stored order is the chart's order")

    def test_nothing_within_10_mm_of_the_edge_so_it_prints_whole_at_100_percent(self):
        for (chart, edition), pdf in self.files.items():
            width, height = PAPERS[cw.EDITIONS[edition]["paper"]]
            drawing = content_stream(pdf)
            points = [(float(x), float(y)) for x, y in re.findall(r"([\d.]+) ([\d.]+) (?:m|l|Tm)\b", drawing)]
            for x, y, w, h in re.findall(r"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re\b", drawing):
                points += [(float(x), float(y)), (float(x) + float(w), float(y) + float(h))]
            for w in widgets(pdf):
                x0, y0, x1, y1 = rect(w)
                points += [(x0, y0), (x1, y1)]
            self.assertGreater(len(points), 300, chart)
            for x, y in points:
                self.assertTrue(EDGE <= x <= width - EDGE and EDGE <= y <= height - EDGE - 20,
                                f"{chart} {edition}: {x}, {y}")

    def test_no_links_scripts_or_pictures(self):
        for key, pdf in self.files.items():
            for word in (b"/URI", b"/JavaScript", b"/Link", b"/Subtype /Image", b"/Launch"):
                self.assertNotIn(word, pdf, f"{key}: {word}")

    def text(self, key) -> str:
        """The page's words in drawing order. The text reader shows an escaped character (£, ¢, ©) as \\x00, so £ and
        ¢ are \\x00 here and $ is itself."""
        return "".join(t for _, t in pdf_text_runs(self.files[key]))

    def test_the_52_week_charts_words_and_every_row(self):
        for chart in ("52-week", "52-week-reverse"):
            reverse = chart == "52-week-reverse"
            for edition in cw.EDITIONS:
                s = "\x00" if edition == "uk" else "$"
                key = (chart, edition)
                text = self.text(key)
                for part in (TITLES[key], "Saving for:", "Started on:", "WeekSaveTotalDone", cw.FOOTER, cw.GUIDANCE):
                    self.assertIn(part, text, key)
                if reverse:
                    self.assertIn(f"Save {s}52 in week 1, {s}51 in week 2, and so on down to {s}1. By week 52 you'll "
                                  f"have {s}1,378.", text, key)
                    self.assertIn("Paid monthly? Add up that month's weeks and move it on payday.", text, key)
                    self.assertNotIn("Prefer it to get easier?", text, key)
                else:
                    self.assertIn(f"Save {s}1 in week 1, {s}2 in week 2, and so on. By week 52 you'll have {s}1,378.",
                                  text, key)
                    self.assertIn(f"Prefer it to get easier? Start at {s}52 and work down.", text, key)
                running, rows = 0, []
                for w in range(1, 53):
                    save = 53 - w if reverse else w
                    running += save
                    rows.append(f"{w}{s}{save}{s}{running:,}")
                for column in (rows[:26], rows[26:]):
                    self.assertIn("WeekSaveTotalDone" + "".join(column), text, key)
                self.assertTrue(text.endswith(rows[-1]), key)
                self.assertTrue(rows[-1].endswith("1,378"), key)

    def test_the_100_charts_words_and_every_number(self):
        """17zb: A4 in UK English, US Letter in US English; the sums in its last line worked out here."""
        for edition, s, small, words, never in (("uk", "\x00", "p", "tick or colour its box.", ("color ", "check off")),
                                                ("us", "$", "\x00", "check off or color its box.", ("colour", "tick"))):
            text = self.text(("100", edition))
            self.assertIn(f"Save each number once, in any order, and {words}", text)
            for part in ("Name:", "Saving for:", "Each number is worth:", cw.FOOTER, cw.GUIDANCE):
                self.assertIn(part, text, edition)
            total = sum(range(1, 101))
            self.assertIn(f"At 1{small} a number it adds up to {s}{total / 100:.2f}; at 10{small}, {s}{total * 10 // 100}; "
                          f"at 50{small}, {s}{total * 50 // 100:,}; at {s}1, {s}{total:,}.", text)
            self.assertTrue(text.endswith("".join(str(n) for n in range(1, 101))), edition)
            for word in never:
                self.assertNotIn(word, text, edition)

    def test_the_1p_charts_words_amounts_and_month_totals(self):
        for edition in cw.EDITIONS:
            key = ("1p", edition)
            text = self.text(key)
            s = "\x00" if edition == "uk" else "$"
            for part in (TITLES[key], "Saving for:", "Started on:", "DayJanFebMarAprMayJunJulAugSepOctNovDec",
                         cw.FOOTER, cw.GUIDANCE):
                self.assertIn(part, text, key)
            if edition == "uk":
                self.assertIn("Save 1p on 1 January, 2p on 2 January, and so on. By 31 December you'll have "
                              "\x00667.95.", text)
            else:
                self.assertIn("Save 1\x00 on January 1, 2\x00 on January 2, and so on. By December 31 you'll have "
                              "$667.95.", text)
            self.assertIn(f"Prefer it to get easier? Start at {s}3.65 and work down. Paid monthly? Move each month's "
                          f"total on payday.", text, key)
            grid = text.split("DayJanFebMarAprMayJunJulAugSepOctNovDec", 1)[1]
            unit = "p" if edition == "uk" else "\x00"
            want = "".join(str(n) for n in range(1, 32))         # the day numbers, down the left
            for m in range(1, 13):
                want += "".join(f"{d}{unit}" if d < 100 else f"{s}{d // 100}.{d % 100:02d}" for d in cw.month_days(m))
            want += "Total" + "".join(f"{s}{t // 100}.{t % 100:02d}" for t in MONTH_TOTALS)
            self.assertEqual(grid, want, key)
            self.assertTrue(grid.endswith(f"{s}108.50"), key)


class ThePages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {name: (cls.out / name).read_text(encoding="utf-8") for name in PAGES_HQ}
        cls.page = {name: Page(raw) for name, raw in cls.raw.items()}
        cls.main = {name: Page(re.search(r'<article class="guide chart.*?</article>', raw, re.S).group(0)).visible
                    for name, raw in cls.raw.items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_hqs_title_h1_and_description(self):
        for name, hq in PAGES_HQ.items():
            self.assertEqual(re.search(r"<title>(.*?)</title>", self.raw[name]).group(1).replace("&amp;", "&"), hq["title"], name)
            self.assertEqual(self.page[name].headings["h1"], [hq["h1"]], name)
            self.assertEqual(self.page[name].meta("description"), hq["description"], name)
            self.assertEqual(self.page[name].link("canonical"),
                             "https://brewandpaper.co.uk/" + name.removesuffix("index.html"), name)
            self.assertEqual(re.findall(r'<meta name="robots" content="([^"]*)">', self.raw[name]),
                             ["max-image-preview:large"], name)                                     # 17zk

    def test_in_short_straight_under_the_h1_then_the_download_buttons(self):
        """17r: two or three sentences with the figures in them, straight under the h1; then when it was reviewed and
        the buttons (17q)."""
        for name, hq in PAGES_HQ.items():
            m = re.search(r'</h1>\n<p class="answer in-short">(.*?)</p>\n<p class="byline">.*?</p>\n'
                          r'<p class="downloads">(.*?)</p>\n<p class="download-note">(.*?)</p>', self.raw[name], re.S)
            self.assertTrue(m, name)
            self.assertEqual(Page(m.group(1)).visible, hq["in_short"], name)
            self.assertTrue(2 <= sentence_count(hq["in_short"].removeprefix("In short: ")) <= 3, name)
            links = re.findall(r'<a class="button[^"]*" href="([^"]+)" type="application/pdf">([^<]+)</a>', m.group(2))
            self.assertEqual([(href, Page(words).visible) for href, words in links],
                             [(cw.path(chart, ed), words) for (chart, words), ed in zip(hq["buttons"], cw.EDITIONS)],
                             name)
            self.assertNotIn("download=", m.group(2), "the PDFs open in the browser's tab, not as a download")
            self.assertNotIn("target=", m.group(2))
            for href, _ in links:
                self.assertTrue((self.out / href.lstrip("/")).is_file(), href)
            self.assertEqual(Page(m.group(3)).visible, NOTE, name)
        self.assertIn("£1,378", PAGES_HQ[CHART_PAGE]["in_short"])
        for figure in ("£667.95", "£108.50"):
            self.assertIn(figure, PAGES_HQ[ONE_P_PAGE]["in_short"])

    def test_the_sections_and_questions_in_hqs_order(self):
        for name, hq in PAGES_HQ.items():
            raw = self.raw[name]
            self.assertEqual(self.page[name].headings["h2"], hq["h2"], name)
            self.assertEqual(self.page[name].headings["h3"], ["Savings Challenge Tracker", *hq["questions"]], name)
            sums = 'id="what-should-each' if name == HUNDRED_PAGE else 'id="how-it-adds-up"'
            order = [raw.index(p) for p in ('class="downloads"', sums, 'id="the-catch',
                                            'id="help"', 'id="questions"', 'id="more-on-savings-challenges"',
                                            'class="guidance"')]
            self.assertEqual(order, sorted(order), name)
            self.assertIn(f'<p class="guidance">{build.GUIDANCE}</p>', raw)
            self.assertIn('<p class="ai-line">We use AI tools to help draft and build our files and this website, and '
                          'Dom checks everything by hand. <a href="/about/#ai">How we work</a></p>', raw,
                          "the template's AI line, as it is")

    def answers(self, name: str) -> dict[str, str]:
        faq = re.search(r'<section class="faq" id="questions">(.*?)</section>', self.raw[name], re.S).group(1)
        return {Page(q).visible: Page(a).visible for q, a in re.findall(r"<h3>(.*?)</h3>\n<p>(.*?)</p>", faq)}

    def test_each_question_is_answered_with_its_number_and_marked_up_as_the_guides_are(self):
        want = {CHART_PAGE: {"How much do you save with the 52-week challenge?": ["£1,378"],
                             "How much is the yearly savings challenge?": ["£1,378", "£667.95", "365 days"],       # 17zf
                             "Can I do it as a Friday savings challenge?": ["1 January 2027", "24 December", "£1,378"],  # 17zg
                             "What's the reverse 52-week challenge?": ["£52", "£1,378", "£10"],
                             "Can I do it if I'm paid monthly?": ["£15", "£210"],
                             "What's the 52-week envelope challenge?": ["£52", "£1,378"],                  # 17z
                             "Can I start the 52-week challenge late?": ["52 weeks", "£10"]},                    # 17zc
                ONE_P_PAGE: {"How much does the 1p challenge save in a year?": ["£667.95", "£3.65"],
                             "How much is December in the 1p challenge?": ["£108.50", "£4.96"],
                             "Can I do the 1p challenge monthly?": ["£4.96", "£108.50"],
                             "Can I start the 1p challenge late?": ["365 days", "20 January", "£2.10"]},          # 17zc
                HUNDRED_PAGE: {"How much does the 100 savings challenge save?": ["£50.50", "£505", "£2,525", "£5,050"],    # 17zb
                               "Does it have to be 100 days?": ["100 days"],
                               "How is it different from the 100 envelope challenge?": ["100 envelopes"]}}
        for name, questions in want.items():
            answers = self.answers(name)
            self.assertEqual(list(answers), list(questions), name)
            for q, figures in questions.items():
                self.assertLessEqual(sentence_count(answers[q]), 5 if "envelope" in q else 3 if name == HUNDRED_PAGE
                                     or "late" in q or "paid monthly" in q or "Friday" in q else 2, q)     # 17z, 17zc, 17zf, 17zg: HQ's words
                for figure in figures:
                    self.assertIn(figure, answers[q], q)
            graph = [i for _, b in self.page[name].jsonld for i in json.loads(b)["@graph"]]
            faq = next(i for i in graph if i["@type"] == "FAQPage")
            self.assertEqual([(q["name"], q["acceptedAnswer"]["text"]) for q in faq["mainEntity"]],
                             list(answers.items()), f"{name}: the markup matches the page word for word")

    def test_the_arithmetic_on_the_52_week_page(self):
        raw, main = self.raw[CHART_PAGE], self.main[CHART_PAGE]
        rows = re.findall(r'<tr><th scope="row">(\d+)</th><td>£([\d,]+)</td></tr>', raw)
        self.assertEqual(rows, [("13", "91"), ("26", "351"), ("39", "780"), ("52", "1,378")])
        for line in ("By the halfway point you've saved £351",
                     "The second half of the year saves the other £1,027.",
                     "The last four weeks come to £202 (£49, £50, £51 and £52)",
                     "Start at £52 and work down by £1 a week. You still save £1,378",
                     "the last four weeks of the year ask for just £10."):
            self.assertIn(line, main)

    def test_the_reverse_charts_links_under_way_one(self):
        raw = self.raw[CHART_PAGE]
        first = re.search(r'<ul class="bullets">\n<li>(.*?)</li>', raw[raw.index('id="the-catch-and-'):], re.S).group(1)
        self.assertTrue(first.startswith("Do it in reverse."), first)
        links = re.findall(r'<a class="chart-link" href="([^"]+)" type="application/pdf">([^<]+)</a>', first)
        self.assertEqual(links, [(cw.path("52-week-reverse", "uk"), "Download the reverse chart (UK, A4, £)"),
                                 (cw.path("52-week-reverse", "us"), "Download the reverse chart (US Letter, $)")])
        for href, _ in links:
            self.assertTrue((self.out / href.lstrip("/")).is_file(), href)

    def test_the_arithmetic_on_the_1p_page(self):
        raw, main = self.raw[ONE_P_PAGE], self.main[ONE_P_PAGE]
        adds_up = raw[raw.index('id="how-it-adds-up"'):raw.index('id="1p-challenge-monthly-totals"')]
        self.assertEqual(re.findall(r'<tr><th scope="row">(\w+)</th><td>(£[\d,.]+)</td></tr>', adds_up),
                         [("March", "£40.95"), ("June", "£164.71"), ("September", "£374.01"), ("December", "£667.95")])
        catch = raw[raw.index('id="the-catch-and-'):raw.index('id="help"')]
        self.assertNotIn("<table", catch, "17zf: the month totals have a section of their own")
        monthly = raw[raw.index('id="1p-challenge-monthly-totals"'):raw.index('id="1p-challenge-weekly-amounts"')]
        months = re.findall(r'<tr><th scope="row">(\w+)</th><td>(£[\d,.]+)</td><td>£[\d,.]+</td></tr>', monthly)
        self.assertEqual(months, [(cw.MONTHS[m], f"£{t // 100}.{t % 100:02d}") for m, t in enumerate(MONTH_TOTALS)])
        for line in ("December costs £108.50, more than January to April put together (£72.60)",
                     "By the end of June you've saved £164.71",
                     "The second half of the year saves the other £503.24.",
                     "You still save £667.95, and December costs just £4.96.",
                     "Tick any box you can afford that day, in any order, until they're all ticked."):
            self.assertIn(line, main)
        self.assertEqual(len(re.findall(r"<li>", catch)), 3, "three ways round it")

    def test_four_hundred_to_six_hundred_words(self):
        """17q; 17zb: to read, that is, without the calculator to use or (17zf) the tables to look things up in."""
        for name in PAGES_HQ:
            words = len(Page(re.sub(r'<section class="(?:calculator|weekly|monthly|steps)".*?</section>', "", re.search(
                r'<article class="guide chart.*?</article>', self.raw[name], re.S).group(0), flags=re.S)).visible.split())
            self.assertTrue(400 <= words <= 600, f"{name}: {words}")

    def test_the_tracker_with_its_from_price_and_the_pack_both_editions_share_and_save(self):
        for name, raw in self.raw.items():
            help_box = re.search(r'<section class="help" id="help">.*?</section>', raw, re.S).group(0)
            self.assertIn('<p class="from"><strong>From £3.49</strong> <span class="from-note">UK prices, as shown on '
                          'Etsy.</span></p>', help_box, name)
            self.assertIn(f'<a class="button" href="{TRACKER}" rel="noopener" aria-label="See it on Etsy: Savings '
                          f'Challenge Tracker">See it on Etsy</a>', help_box, name)
            pack = re.findall(r'<p class="pack-line">(.*?)</p>', help_box)
            self.assertEqual([re.findall(r'href="([^"]+)"', p) for p in pack],
                             [] if name == HUNDRED_PAGE else [[PACK_UK, PACK_US]], name)       # 17zb: one card, no pack
            for href in re.findall(r'href="(https://[^"]*etsy[^"]*)"', raw):
                if href != "https://brewandpaper.etsy.com?coupon=BREWJAN50":       # 17zl: the January Sale's strip
                    self.assertRegex(href, r"^https://brewandpaper\.etsy\.com(/listing/\d+)?$", "Share & Save links only")
        # 17r: the tracker colours its Penny a day squares in order as the total grows, not day by day, and says so
        self.assertIn("It fills in by your total rather than by date", self.main[ONE_P_PAGE])

    def test_more_on_savings_challenges(self):
        for name, hq in PAGES_HQ.items():
            more = re.search(r'<section class="related" id="more-on-savings-challenges">(.*?)</section>',
                             self.raw[name], re.S).group(1)
            self.assertEqual(re.findall(r'<li><a href="([^"]+)"', more), hq["more"], name)
        self.assertIn('<p class="more-line"><a href="/1p-savings-challenge/">Prefer pennies? Try the 1p challenge.</a>'
                      '</p>', self.raw[CHART_PAGE])

    def test_nothing_to_sign_up_for_and_none_of_the_words_hq_rules_out(self):
        for name, raw in self.raw.items():
            # 17zb: the calculator is a form that sends nothing, held to its own tests (test_savings_17zb.py)
            raw = re.sub(r'<section class="calculator".*?</section>', "", raw, flags=re.S).replace(
                '<script src="/assets/savings-calculator.js" defer></script>', "")
            self.assertNotIn("<form", raw, name)
            self.assertNotIn("<input", raw, name)
            # 17z: "£1 in the first" envelope is arithmetic, not a claim
            lower = self.page[name].visible.lower().replace("put £1 in the first, £2", "")
            for word in ("subscribe", "newsletter", "your email", "sign up for", "countdown", "offer ends", " was £",
                         "cookie banner", *CLAIMS):
                self.assertNotIn(word, lower, f"{name}: {word}")
            self.assertNotIn("<script src", raw.replace('<script type="application/ld+json">', "").replace(
                f'<script src="{build.SALE_JS}" defer></script>', ""), name)                      # 17zl

    def test_each_share_picture_is_a_render_of_its_uk_chart(self):
        for name, picture in ((CHART_PAGE, "og-52-week-savings-challenge.png"),
                              (ONE_P_PAGE, "og-1p-savings-challenge.png"),
                              (HUNDRED_PAGE, "og-100-savings-challenge.png")):
            self.assertEqual(self.page[name].meta("og:image"), f"https://brewandpaper.co.uk/assets/{picture}")
            self.assertEqual(build.image_size(self.out / "assets" / picture), (1200, 630))
            self.assertTrue(self.page[name].meta("og:image:alt"), name)


class TheLinksToThem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, name: str) -> str:
        return (self.out / name).read_text(encoding="utf-8")

    def test_from_the_home_pages_money_section(self):
        money = re.search(r'<section class="family" id="money">(.*?)</section>', self.read("index.html"), re.S).group(1)
        self.assertIn('<a href="/52-week-savings-challenge/">our 52-week savings chart for 2027</a>', money)

    def test_from_the_money_guide(self):
        raw = self.read("money/index.html")
        self.assertIn('<a href="/52-week-savings-challenge/">Print our free chart</a>', raw)
        self.assertIn('<a href="/1p-savings-challenge/">Try the 1p challenge</a>', raw)

    def test_near_the_top_of_the_savings_guide(self):
        """17zb: "Free savings charts to print", with its pictures, in place of 17q and 17r's line of two links."""
        raw = self.read(SAVINGS_PAGE)
        self.assertNotIn('class="top-line"', raw)
        at = raw.index('<section class="free-charts"')
        self.assertLess(at, raw.index('<nav class="toc"'), "before the guide's contents")
        self.assertLess(raw.index('<p class="answer">'), at)

    def test_in_the_sitemap(self):
        sitemap = self.read("sitemap.xml")
        for path in ("/52-week-savings-challenge/", "/1p-savings-challenge/", "/100-day-savings-challenge/"):
            self.assertIn(f"<loc>https://brewandpaper.co.uk{path}</loc>", sitemap)
        self.assertEqual(sitemap.count("<loc>"), 20)      # 17zj: the habit chart; 17s: the Making Tax Digital guide; 17v: two more; 17zb: the 100
        # chart; 17ze: the page for professionals

    def test_the_built_site_serves_every_pdf(self):
        for key in FILES:
            built = self.out / cw.path(*key).lstrip("/")
            self.assertEqual(built.read_bytes(), (ROOT / cw.path(*key).lstrip("/")).read_bytes(), key)


if __name__ == "__main__":
    unittest.main()
