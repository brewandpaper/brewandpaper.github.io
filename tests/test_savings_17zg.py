"""Tests for prompt 17zg: the savings guide's two tables and its monthly challenge, the 1p page's bigger daily steps, the
52-week page's Fridays, the home page's New Year line and the Later-Life Move Planner's card. Standard library only:

    python -m unittest discover -s tests -v

- `Sums` works out every figure HQ gave, a day, a week or a month at a time, without build.py or tools/chart_words.py.
- `Pages` reads what the build makes and holds it to those figures and to HQ's words.
- `InTheBrowser` looks at the four changed pages in a headless browser, on two phones and a desktop.
"""

import html
import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import CHART_PAGE, ONE_P_PAGE, PAGES, SAVINGS_PAGE, build_into  # noqa: E402

GLANCE, MONTHLY, GOALS = ("2027-savings-challenges-at-a-glance", "a-monthly-savings-challenge",
                          "saving-1-000-5-000-or-10-000-in-a-year")
STEPS = "a-bigger-daily-step-2p-5p-or-10p"
AT_A_GLANCE = [("1p a day (daily)", "1p more each day", "£3.65", "£667.95"),                                    # HQ's
               ("52-week, in 50p steps (weekly)", "50p more each week", "£26", "£689"),
               ("52-week, in £1 steps (weekly)", "£1 more each week", "£52", "£1,378"),
               ("£2,027 in 2027 (monthly)", "£169 a month, and £168 in December", "£169", "£2,027"),
               ("1 to 100, at 1p a number", "Each number from 1 to 100, once", "£1", "£50.50"),
               ("1 to 100, or 100 envelopes, at £1 a number", "Each number from 1 to 100, once", "£100", "£5,050")]
IN_A_YEAR = [("£1,000", "£19.24", "£83.34"), ("£2,027", "£38.99", "£168.92"), ("£5,000", "£96.16", "£416.67"),
             ("£10,000", "£192.31", "£833.34")]
BIGGER = [("1p a day", "1p", "£3.65", "£667.95"), ("2p a day", "2p", "£7.30", "£1,335.90"),
          ("5p a day", "5p", "£18.25", "£3,339.75"), ("10p a day", "10p", "£36.50", "£6,679.50")]
NEW_YEAR = ('<strong>Starting a savings challenge for 2027?</strong> Print a free chart: <a href="/1p-savings-challenge/">1p '
            'a day</a>, <a href="/52-week-savings-challenge/">52-week</a> or <a href="/100-day-savings-challenge/">1 to '
            '100</a>. No sign-up. Building a habit instead? Print a <a href="/habit-tracker/">free monthly habit tracker</a>.')   # 17zj


def pence(shown: str) -> int:
    """£1,335.90, £26 or 10p, in pennies."""
    if shown.endswith("p"):
        return int(shown[:-1])
    pounds, _, pennies = shown.removeprefix("£").replace(",", "").partition(".")
    return int(pounds) * 100 + int(pennies or 0)


class Sums(unittest.TestCase):
    def test_every_total_and_every_most_at_once(self):
        year = (date(2027, 12, 31) - date(2027, 1, 1)).days + 1
        self.assertEqual(year, 365)
        months = [169] * 11 + [168]
        paid = {0: range(1, year + 1), 1: [50 * w for w in range(1, 53)], 2: [100 * w for w in range(1, 53)],
                3: [100 * m for m in months], 4: range(1, 101), 5: [100 * n for n in range(1, 101)]}
        for n, amounts in paid.items():
            self.assertEqual((pence(AT_A_GLANCE[n][2]), pence(AT_A_GLANCE[n][3])), (max(amounts), sum(amounts)),
                             AT_A_GLANCE[n][0])
        for (name, first, last, total), step in zip(BIGGER, (1, 2, 5, 10)):
            amounts = [step * day for day in range(1, year + 1)]
            self.assertEqual([pence(first), pence(last), pence(total)], [amounts[0], amounts[-1], sum(amounts)], name)

    def test_a_years_amounts_get_there_and_a_penny_less_doesnt(self):
        for goal, week, month in IN_A_YEAR:
            for amount, times in ((week, 52), (month, 12)):
                self.assertGreaterEqual(pence(amount) * times, pence(goal), f"{goal}: {amount}")
                self.assertLess((pence(amount) - 1) * times, pence(goal), f"{goal}: {amount}")

    def test_the_52_week_challenge_by_the_month(self):
        months = {}
        for week in range(1, 53):
            month = (date(2027, 1, 1) + timedelta(weeks=week - 1)).month
            months[month] = months.get(month, 0) + week
        self.assertEqual((months[1], months[10], min(months.values()), max(months.values()), sum(months.values())),
                         (15, 210, 15, 210, 1378))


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
        """A section's one table, in words: its column headings, then its rows, each with a proper row heading."""
        box = self.section(name, ident)
        self.assertEqual(box.count("<table"), 1, ident)
        self.assertIn(f'aria-labelledby="{ident}-heading"', box)
        self.assertIn(f'<h2 id="{ident}-heading">', box)
        rows = re.findall(r"<tr>(.*?)</tr>", box, re.S)
        for row in rows[1:]:
            self.assertRegex(row, r'^<th scope="row">')
            self.assertEqual(row.count("<th"), 1)
        self.assertNotIn("<td", rows[0])
        words = [tuple(html.unescape(re.sub(r"<[^>]+>", "", c)) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r))
                 for r in rows]
        return list(words[0]), words[1:]

    def test_the_challenges_at_a_glance(self):
        head, rows = self.table(SAVINGS_PAGE, GLANCE)
        self.assertEqual(head, ["Challenge", "How it works", "Most at once", "Total"])                 # 17zh
        self.assertEqual(rows, AT_A_GLANCE)
        self.assertEqual(re.findall(r'<a href="([^"]+)">([^<]+)</a>', self.section(SAVINGS_PAGE, GLANCE)),
                         [("/1p-savings-challenge/", "1p a day"), ("/52-week-savings-challenge/", "52-week"),
                          ("/52-week-savings-challenge/", "52-week"), ("/100-day-savings-challenge/", "1 to 100"),
                          ("/100-day-savings-challenge/", "1 to 100, or 100 envelopes")])            # 17zh: its line's link
                                                                                                     # has a rel, so not here

    def test_what_a_years_total_takes(self):
        head, rows = self.table(SAVINGS_PAGE, GOALS)
        self.assertEqual((head, rows), (["To save", "A week", "A month"], IN_A_YEAR))
        box = self.section(SAVINGS_PAGE, GOALS)
        first, last = box.index("<p>If you have a total in mind, this is what it takes."), box.index(
            "<p>These are big amounts for most budgets.")
        self.assertTrue(first < box.index("<table") < last, "a line above the table and a line under it")

    def test_bigger_daily_steps_and_only_the_1p_chart_and_calculator(self):
        head, rows = self.table(ONE_P_PAGE, STEPS)
        self.assertEqual((head, rows), (["Step", "Day 1", "Day 365", "You'll save"], BIGGER))
        raw = self.raw[ONE_P_PAGE]
        order = [raw.index(f'id="{i}"') for i in ("1p-challenge-weekly-amounts", STEPS, "the-catch-and-three-ways-round-it")]
        self.assertEqual(order, sorted(order))
        self.assertNotIn('id="plan-step"', raw, "the calculator has no steps to choose")

    def test_the_guides_sections_in_order(self):
        raw = self.raw[SAVINGS_PAGE]
        order = [raw.index(f'id="{i}"') for i in (
            "free-savings-charts-to-print", "watch-it-in-two-minutes", GLANCE, "the-three-challenges-side-by-side",
            "the-catch-with-the-52-week-challenge", MONTHLY, "small-challenges-to-join-in-january", "making-the-100-envelope-challenge-fit", "which-one-to-pick",
            GOALS, "where-to-keep-the-money")]
        self.assertEqual(order, sorted(order))
        monthly = self.section(SAVINGS_PAGE, MONTHLY)
        self.assertIn("<p>Paid monthly? Here are two that need one transfer a month.</p>", monthly)
        self.assertEqual(monthly.count("<li>"), 2)
        self.assertIn("£169 from January to November, then £168 in December. That&#x27;s £2,027 in 2027.", monthly)
        self.assertIn("from £15 in January to £210 in October. It still saves £1,378. <a href=\"/52-week-savings-challenge/"
                      "#monthly-totals-if-you-re-paid-monthly\">See every month&#x27;s total</a>.", monthly)

    def test_the_two_new_questions_where_hq_put_them(self):
        asked = {name: re.findall(r"<h3[^>]*>(.*?)</h3>", self.section(name, "questions"))
                 for name in (SAVINGS_PAGE, CHART_PAGE)}
        self.assertEqual(asked[SAVINGS_PAGE][0], "Is there a daily savings challenge?")
        self.assertEqual(asked[CHART_PAGE][1:3], ["How much is the yearly savings challenge?",
                                                  "Can I do it as a Friday savings challenge?"])
        self.assertIn(f'<a href="/1p-savings-challenge/#{STEPS}">Bigger daily steps are on the 1p page</a>.',
                      self.raw[SAVINGS_PAGE])

    def test_every_date_in_the_52_week_table_is_a_friday(self):
        self.assertEqual(date(2027, 1, 1).strftime("%A"), "Friday")
        shown = [r[1] for r in self.table(CHART_PAGE, "the-52-week-challenge-week-by-week")[1]]
        self.assertEqual((len(shown), shown[0], shown[-1]), (52, "1 Jan", "24 Dec"))
        months = [m[:3] for m in build.MONTHS]
        for text in shown:
            day, month = text.split()
            self.assertEqual(date(2027, months.index(month) + 1, int(day)).weekday(), 4, text)

    def test_titles_and_descriptions(self):
        titles = {}
        for name, raw in self.raw.items():
            title = html.unescape(re.search(r"<title>(.*?)</title>", raw).group(1))
            description = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', raw).group(1))
            self.assertLessEqual(len(title), 60, name)
            self.assertLessEqual(len(description), 155, name)
            self.assertNotIn(title, titles, f"{name} and {titles.get(title)}")
            titles[title] = name
        self.assertEqual(titles["2027 Savings Challenges UK: Weekly, Monthly & 1p a Day"], SAVINGS_PAGE)
        self.assertIn("2027 savings challenges side by side: 1p a day, 52-week, monthly and 100 envelopes, with what each one "
                      "saves. Free charts to print, no sign-up.", self.raw[SAVINGS_PAGE])

    def test_the_new_year_line_and_the_home_page_without_it(self):
        home = self.raw["index.html"]
        line = f'<div class="new-year">\n<p class="wrap">{NEW_YEAR}</p>\n</div>\n'
        self.assertEqual(home.count(line), 1)
        self.assertTrue(home.index('<div class="facts">') < home.index(line) < home.index('<section class="story"'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "docs", "tests", "__pycache__"))
            path = root / "content" / "pages" / "home.json"
            words = json.loads(path.read_text(encoding="utf-8"))
            del words["new_year"]
            path.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
            without = (build.build(Path(tmp) / "out", root) / "index.html").read_text(encoding="utf-8")
        self.assertEqual(without, home.replace(line, ""), "the line goes and nothing else changes")

    def test_every_link_to_a_place_lands_on_a_heading(self):
        """Its #place is a heading, or a part of the page with a heading in it. The skip link goes to the whole page."""
        found = 0
        for name, raw in self.raw.items():
            for href in set(re.findall(r'<a [^>]*?href="((?:/[^"#]*)?#[^"]+)"', raw)):
                path, _, place = href.partition("#")
                target = raw if not path else self.raw[path.lstrip("/") + ("index.html" if path.endswith("/") else "")]
                tag = re.search(rf'<(\w+)[^>]*\bid="{re.escape(place)}"[^>]*>', target)
                self.assertIsNotNone(tag, f"{name}: {href}")
                if not re.fullmatch(r"h[1-6]", tag.group(1)):
                    rest = target[tag.end():]
                    self.assertRegex(rest.split(f"</{tag.group(1)}>")[0], r"<h[1-6]\b", f"{name}: {href}")
                found += 1
        self.assertGreater(found, 50)

    def test_the_planners_card_is_made_from_version_1_1(self):
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        pages = re.search(r'"later-life-move-planner": \((.*?)\),\n', tool, re.S).group(1)
        self.assertEqual(re.findall(r'"([^"]+)"', pages), [f"later-life-move/v1.1/pages/later-life-move_v1.1_{p}.png" for p in
                                                           ("open-this-first", "cover", "example_room-by-room")])


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the changed pages weren't looked at")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def test_nothing_scrolls_sideways_and_no_word_or_figure_is_cut(self):
        for path in ("/savings-challenges/", "/1p-savings-challenge/", "/52-week-savings-challenge/", "/"):
            for width in (320, 390, 1280):
                phone = width < 520
                self.browser.open(path, width=width, height=780 if phone else 900, scale=2 if phone else 1, phone=phone)
                wide, tables, over, split = self.browser.js(r"""(() => {
                    const cells = [...document.querySelectorAll('.adds-up th, .adds-up td')].filter(c => c.checkVisibility());
                    const range = document.createRange(), box = c => { range.selectNodeContents(c); return range.getBoundingClientRect(); };
                    const split = [];
                    for (const c of cells) {                    // a word on two lines
                        const walk = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
                        for (let n; (n = walk.nextNode());) for (const m of n.data.matchAll(/\S+/g)) {
                            range.setStart(n, m.index); range.setEnd(n, m.index + m[0].length);
                            if (new Set([...range.getClientRects()].map(r => Math.round(r.top))).size > 1) split.push(m[0]);
                        }
                    }
                    const words = document.querySelector('article.guide');
                    return [document.documentElement.scrollWidth,
                            words ? Math.max(...[...document.querySelectorAll('.adds-up')].map(t => t.getBoundingClientRect().right))
                                    - words.getBoundingClientRect().right : 0,
                            cells.filter(c => box(c).right > c.getBoundingClientRect().right + 0.5).map(c => c.textContent), split]; })()""")
                where = f"{path} at {width}"
                self.assertLessEqual(wide, width, where)
                self.assertLessEqual(tables, 0.5, where)
                self.assertEqual((over, split), ([], []), where)

    def test_the_new_year_line_is_slim_and_its_links_are_whole(self):
        for width, lines in ((320, 5), (390, 4), (1280, 2)):       # 17zj: its fourth link; were 3, 3 and 1
            self.browser.open("/", width=width, height=780, phone=width < 520)
            tall, line, pieces = self.browser.js("""(() => { const p = document.querySelector('.new-year p');
                return [p.getBoundingClientRect().height, parseFloat(getComputedStyle(p).lineHeight),
                        [...p.querySelectorAll('a')].map(a => a.getClientRects().length)]; })()""")
            self.assertLessEqual(round(tall / line), lines, width)
            self.assertEqual(pieces, [1, 1, 1, 1], width)


if __name__ == "__main__":
    unittest.main()
