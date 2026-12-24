"""Tests for prompt 17zf: the 52-week page's three new tables, the 1p page's monthly totals in a section of their own, the
two money bundles, and the Simple Budget, which isn't one page. Standard library only:

    python -m unittest discover -s tests -v

- `Pages` reads what the build makes. Each table is worked out here from tools/chart_words.py, and its first, last and
  total rows are checked against the figures HQ gave.
- `InTheBrowser` looks at both savings pages in a headless browser, on a phone and wider.
"""

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import CHART_PAGE, ONE_P_PAGE, PAGES, build_into  # noqa: E402
from tools import chart_words as cw  # noqa: E402

ONE_P, WEEKS = "/1p-savings-challenge/", "/52-week-savings-challenge/"
BY_WEEK, BY_MONTH, BY_STEP = ("the-52-week-challenge-week-by-week", "monthly-totals-if-you-re-paid-monthly",
                              "want-a-bigger-or-smaller-total")
PENNY_MONTHS, PENNY_WEEKS = "1p-challenge-monthly-totals", "1p-challenge-weekly-amounts"
CATCH = "the-catch-and-three-ways-round-it"
TITLES = {CHART_PAGE: "52-Week Savings Challenge 2027: Free Money Saving Chart",
          ONE_P_PAGE: "1p Savings Challenge Chart 2027: Monthly Totals &amp; Calculator"}
HQ_MONTHS = [15, 30, 46, 80, 82, 98, 145, 134, 150, 210, 186, 202]            # January to December, in pounds
BUNDLES = {"money-bundle-uk": "https://brewandpaper.etsy.com/listing/4647221700",
           "money-bundle-us-global": "https://brewandpaper.etsy.com/listing/4647232103"}


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str, ident: str) -> str:
        raw = self.raw[name]
        at = raw.index(f'id="{ident}"')
        return raw[at:raw.index("</section>", at)]

    def table(self, name: str, ident: str) -> tuple[list[str], list[tuple[str, ...]]]:
        """A section's one table: its column headings, then its rows."""
        box = self.section(name, ident)
        self.assertEqual(box.count("<table"), 1, ident)
        self.assertIn(f'aria-labelledby="{ident}-heading"', box)
        rows = [tuple(re.findall(r"<t[hd][^>]*>([^<]*)</t[hd]>", r)) for r in re.findall(r"<tr>(.*?)</tr>", box, re.S)]
        return list(rows[0]), rows[1:]

    def test_the_52_weeks(self):
        head, rows = self.table(CHART_PAGE, BY_WEEK)
        self.assertEqual(head, ["Week", "Starts (2027)", "Save", "Running total"])
        want = []
        for week in range(1, cw.WEEKS + 1):
            first = cw.day_date(7 * week - 6)
            want.append((str(week), f"{first.day} {cw.MONTHS[first.month - 1][:3]}", f"£{cw.amount(week)}",
                         f"£{cw.total(week):,}"))
        self.assertEqual(rows, want)
        self.assertEqual(rows[0], ("1", "1 Jan", "£1", "£1"))                          # HQ's
        self.assertEqual(rows[-1], ("52", "24 Dec", "£52", "£1,378"))
        self.assertIn("<p>Week 1 starts on Friday 1 January 2027, so every date below is a Friday. Starting another day? "   # 17zg
                      "Use the calculator above.</p>",
                      self.section(CHART_PAGE, BY_WEEK))

    def test_the_52_week_challenge_by_month(self):
        head, rows = self.table(CHART_PAGE, BY_MONTH)
        self.assertEqual(head, ["Month", "Weeks", "Move on payday", "Running total"])
        want, total = [], 0
        for month, name in enumerate(cw.MONTHS, 1):
            weeks = [w for w in range(1, cw.WEEKS + 1) if cw.day_date(7 * w - 6).month == month]
            total += sum(map(cw.amount, weeks))
            want.append((name, f"{weeks[0]} to {weeks[-1]}", f"£{sum(map(cw.amount, weeks))}", f"£{total:,}"))
        self.assertEqual(rows, want)
        self.assertEqual([int(r[2][1:]) for r in rows], HQ_MONTHS)
        self.assertEqual(rows[0], ("January", "1 to 5", "£15", "£15"))
        self.assertEqual((rows[-1], sum(HQ_MONTHS)), (("December", "49 to 52", "£202", "£1,378"), 1378))
        # the answer's own figures are the table's: the smallest month and the biggest
        self.assertEqual((min(HQ_MONTHS), max(HQ_MONTHS), rows[9][0]), (15, 210, "October"))
        self.assertIn("<p>Yes. Add up the weeks that start in each month and move that amount on payday: £15 in January, "
                      "rising to £210 in October. The monthly table is above.</p>", self.raw[CHART_PAGE])

    def test_the_four_steps(self):
        head, rows = self.table(CHART_PAGE, BY_STEP)
        self.assertEqual(head, ["More each week", "Last week", "You&#x27;ll save"])
        steps = [50, 100, 200, 500]
        self.assertEqual(rows, [(cw.short("£", s), cw.short("£", s * cw.WEEKS), cw.short("£", s * cw.total(cw.WEEKS)))
                                for s in steps])
        self.assertEqual(rows, [("50p", "£26", "£689"), ("£1", "£52", "£1,378"), ("£2", "£104", "£2,756"),       # HQ's
                                ("£5", "£260", "£6,890")])
        offered = re.search(r'<select id="plan-step".*?</select>', self.raw[CHART_PAGE], re.S).group(0)
        self.assertEqual(re.findall(r'<option value="(\d+)"[^>]*>([^<]+)<', offered),
                         [(str(s), r[0]) for s, r in zip(steps, rows)], "the calculator's own steps")

    def test_the_1p_challenges_monthly_totals(self):
        head, rows = self.table(ONE_P_PAGE, PENNY_MONTHS)
        self.assertEqual(head, ["Month", "Move on payday", "Running total"])
        self.assertEqual(rows, [(name, cw.pounds("£", sum(cw.month_days(m))), cw.pounds("£", cw.through_month(m)))
                                for m, name in enumerate(cw.MONTHS, 1)])
        self.assertEqual((rows[0], rows[-1]), (("January", "£4.96", "£4.96"), ("December", "£108.50", "£667.95")))
        self.assertIn("<p>Skip the daily saving and move each month&#x27;s total on payday.</p>",
                      self.section(ONE_P_PAGE, PENNY_MONTHS))
        raw = self.raw[ONE_P_PAGE]
        order = [raw.index(f'id="{ident}"') for ident in (PENNY_MONTHS, PENNY_WEEKS, CATCH)]
        self.assertEqual(order, sorted(order), "the catch comes after both tables")
        self.assertIn(f'<a href="#{PENNY_MONTHS}">', self.section(ONE_P_PAGE, CATCH))

    def test_the_long_tables_rows_are_in_the_page_and_its_heading_is_outside(self):
        box = self.section(CHART_PAGE, BY_WEEK)
        self.assertIn('<details class="long-table">', box, "closed, until it's opened or there's room")
        self.assertLess(box.index("</h2>"), box.index("<details"))
        self.assertEqual(box[box.index("<details"):].count('<th scope="row">'), 52)

    def test_the_yearly_question_links_to_the_1p_page(self):
        self.assertIn('£1 more each week. <a href="/1p-savings-challenge/">The 1p version saves £667.95 over 365 days.</a>',
                      self.raw[CHART_PAGE])

    def test_the_two_titles_and_every_title_different(self):
        titles = {name: re.search(r"<title>(.*?)</title>", raw).group(1) for name, raw in self.raw.items()}
        for name, title in TITLES.items():
            self.assertEqual(titles[name], title)
            self.assertLessEqual(len(title.replace("&amp;", "&")), 60)
        self.assertEqual(len(set(titles.values())), len(titles))

    def test_the_bundles_are_linked_in_words_only(self):
        site = build.Site(ROOT)
        for key, address in BUNDLES.items():
            self.assertEqual(site.etsy(key), address, "the Share & Save form")
        uk, other = BUNDLES.values()
        home, money = self.raw["index.html"], self.raw["money/index.html"]
        self.assertIn(f'<tr><th scope="row">The Money Kit and both trackers together, for less than buying them one by one</th>'
                      f'<td><a href="{uk}" rel="noopener">Money bundle</a> (spreadsheets), or the <a href="{other}" '
                      f'rel="noopener">US and Global edition</a></td></tr>\n</tbody>', home, "the last row")
        line = (f'Want more than one? The <a href="{uk}" rel="noopener">money bundle</a> has the Money Kit, the Savings '
                f'Challenge Tracker and the Debt Payoff Tracker, for less than buying them one by one. There&#x27;s a '
                f'<a href="{other}" rel="noopener">US and Global edition</a> too.</p>')
        help_box = money[money.index('id="help"'):money.index("</section>", money.index('id="help"'))]
        self.assertIn(line, help_box)
        self.assertGreater(help_box.index(line), help_box.rindex("</article>"), "after the products")
        for name, raw in self.raw.items():
            for card in re.findall(r'<article class="card.*?</article>', raw, re.S):
                for address in BUNDLES.values():
                    self.assertNotIn(address, card, f"{name}: no card")

    def test_the_simple_budget_isnt_called_one_page(self):
        """It has four tabs, one of them This month. Read in every paragraph, card, table row and list item of every
        page, and every line of llms.txt."""
        texts = {**self.raw, "llms.txt": (self.out / "llms.txt").read_text(encoding="utf-8")}
        found = 0
        for name, text in texts.items():
            for card in re.findall(r'<article class="card.*?</article>', text, re.S):
                if "Simple Budget" in card:
                    self.assertNotRegex(card, r"(?i)\bone[- ]page\b", name)
            for part in re.split(r"</(?:p|li|tr|h\d|script)>|\n", text):
                if "Simple Budget" in part:
                    found += 1
                    self.assertNotRegex(part, r"(?i)\bone[- ]page\b", name)
        self.assertGreater(found, 5)
        self.assertIn("Our Simple Budget is a small spreadsheet to get you started, with the whole month on one tab. When "
                      "you want more detail, our Money Kit has room to grow.", self.raw["first-budget/index.html"])


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the savings pages weren't looked at")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def open(self, path: str, width: int) -> None:
        phone = width < 520
        self.browser.open(path, width=width, height=780 if phone else 900, scale=2 if phone else 1, phone=phone)

    def test_nothing_scrolls_sideways_and_every_row_is_one_line(self):
        for path in (WEEKS, ONE_P):
            for width in (320, 390, 1280):
                self.open(path, width)
                self.browser.js("document.querySelectorAll('details').forEach(d => { d.open = true; })")
                wide, right, edge, broken = self.browser.js("""(() => {
                    const cells = [...document.querySelectorAll('.adds-up th, .adds-up td')], words = document.createRange();
                    const box = c => { words.selectNodeContents(c); return words.getBoundingClientRect(); };
                    const lines = c => { words.selectNodeContents(c);
                        return new Set([...words.getClientRects()].map(r => Math.round(r.top / 8))).size; };
                    return [document.documentElement.scrollWidth, Math.max(...cells.map(c => c.getBoundingClientRect().right)),
                            document.querySelector('article.chart').getBoundingClientRect().right,
                            cells.filter(c => (c.closest('tbody') && lines(c) > 1)
                                || box(c).right > c.getBoundingClientRect().right + 0.5).map(c => c.textContent)]; })()""")
                self.assertLessEqual(wide, width, f"{path} at {width}")
                self.assertLessEqual(right, edge + 0.5, f"{path} at {width}")
                self.assertEqual(broken, [], f"{path} at {width}")

    def test_the_chart_buttons_are_on_a_phones_first_two_screens(self):
        for path in (WEEKS, ONE_P):
            for width in (320, 390):
                self.open(path, width)
                bottom, tall = self.browser.js(
                    "[document.querySelector('.downloads').getBoundingClientRect().bottom, innerHeight]")
                self.assertLess(bottom, 2 * tall, f"{path} at {width}")

    def test_the_52_weeks_are_closed_on_a_phone_and_open_wider(self):
        look = """[Math.round(document.querySelector('.long-table summary').getBoundingClientRect().height),
            document.querySelector('.long-table tbody tr:last-child').checkVisibility({contentVisibilityAuto: true})]"""
        self.open(WEEKS, 390)
        tall, shown = self.browser.js(look)
        self.assertGreaterEqual(tall, 44, "big enough to tap")
        self.assertFalse(shown)
        self.browser.js("document.querySelector('.long-table summary').click()")
        self.assertTrue(self.browser.js(look)[1])
        self.open(WEEKS, 1280)
        self.assertEqual(self.browser.js(look), [0, True], "no words to press, and the table in full")


if __name__ == "__main__":
    unittest.main()
