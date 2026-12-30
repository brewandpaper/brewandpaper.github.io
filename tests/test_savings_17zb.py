"""Tests for prompt 17zb: the savings challenge calculators on the 1p and 52-week pages, the 1p challenge's weekly
table, the 100 savings challenge page and the savings guide's "Free savings charts to print". Standard library only:

    python -m unittest discover -s tests -v

- `Sums` runs the calculator's own tests under Node, then works every plan out a second way, with Python's calendar and
  none of the calculator's code, in three time zones. Skipped, and says so, where there's no Node.
- `Pages` reads what the build makes. `InTheBrowser` uses the calculators in a headless browser, with the clock set.
"""

import base64
import json
import os
import re
import shutil
import subprocess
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
from test_site import CHART_PAGE, HUNDRED_PAGE, ONE_P_PAGE, PAGES, SAVINGS_PAGE, Page, build_into  # noqa: E402

SCRIPT = ROOT / "assets" / "savings-calculator.js"
NODE_TESTS = ROOT / "tests" / "js" / "savings-calculator.test.js"
MONTHS = ("January February March April May June July August September October November December").split()
STARTS = ["2027-01-01", "2027-01-15", "2028-02-29", "2027-12-31", "2026-12-31", "2028-01-01", "2027-03-27",
          "2027-10-30", "2028-12-31"]                      # HQ's four, then either side of the clocks and leap years
ZONES = ("Europe/London", "America/Los_Angeles", "Pacific/Auckland")
CASES = ([("1p", start, 1, down) for start in STARTS for down in (False, True)]
         + [("52-week", start, step, down) for start in STARTS for step in (50, 100, 200, 500) for down in (False, True)])
ONE_P, WEEKS = "/1p-savings-challenge/", "/52-week-savings-challenge/"


def pounds(pennies: int, pence: bool = True) -> str:
    if pennies < 100:
        return f"{pennies}p"
    return f"£{pennies / 100:,.2f}" if pence else f"£{pennies // 100:,}"


def expected(kind: str, start: str, step: int, down: bool) -> dict:
    """The whole plan, from Python's calendar: one date at a time, adding up as it goes."""
    first, count, gap = date.fromisoformat(start), *((365, 1) if kind == "1p" else (52, 7))
    amounts = [step * n for n in range(1, count + 1)]
    if down:
        amounts.reverse()
    days, day, total = [], first, 0
    for amount in amounts:
        total += amount
        days.append([day.isoformat(), amount, total])
        day += timedelta(days=gap)
    months: dict[str, int] = {}
    for iso, amount, _ in days:
        when = date.fromisoformat(iso)
        name = f"{MONTHS[when.month - 1]} {when.year}"
        months[name] = months.get(name, 0) + amount
    weeks = days
    if kind == "1p":
        weeks = [[days[at][0], sum(a for _, a, _ in days[at:at + 7]), days[min(at + 6, 364)][2]] for at in range(0, 365, 7)]
    return {"finish": (day - timedelta(days=1)).isoformat(), "total": total, "days": days,
            "months": [[k, v] for k, v in months.items()], "weeks": weeks}


class Sums(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = shutil.which("node")
        if not cls.node:
            raise unittest.SkipTest("no Node on this computer, so the savings calculator's sums weren't run")

    def test_the_calculators_own_tests_pass_under_node(self):
        run = subprocess.run([self.node, "--test", str(NODE_TESTS)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_every_plan_worked_out_a_second_way_in_three_time_zones(self):
        """Every start, step and order: the same dates (so no day is skipped or repeated when the clocks change, and
        each has its right year), amounts, running totals, months and weeks as Python's calendar gives."""
        want = [expected(*case) for case in CASES]
        program = f"""const c = require({json.dumps(str(SCRIPT))});
            const out = {json.dumps(CASES)}.map(([kind, start, step, down]) => {{
              const p = c.makePlan(kind, {{start: c.parse(start), step, down}});
              return {{finish: c.iso(p.finish), total: p.total, days: p.items.map(i => [c.iso(i.date), i.amount, i.total]),
                       months: c.byMonth(p).map(m => [m.name, m.amount]),
                       weeks: c.byWeek(p).map(w => [c.iso(w.date), w.amount, w.total])}}; }});
            process.stdout.write(JSON.stringify(out));"""
        for zone in ZONES:
            run = subprocess.run([self.node, "-e", program], capture_output=True, text=True, encoding="utf-8",
                                 env={**os.environ, "TZ": zone})
            self.assertEqual(run.returncode, 0, run.stderr)
            for case, mine, theirs in zip(CASES, want, json.loads(run.stdout), strict=True):
                self.assertEqual(theirs, mine, f"{zone}: {case}")
        self.assertEqual({w["total"] for c, w in zip(CASES, want) if c[0] == "1p"}, {66795})
        self.assertEqual({c[2]: w["total"] for c, w in zip(CASES, want) if c[0] == "52-week"},
                         {50: 68900, 100: 137800, 200: 275600, 500: 689000})

    def test_no_day_is_skipped_or_repeated_when_the_clocks_change(self):
        days = [d for d, _, _ in expected("1p", "2027-01-01", 1, False)["days"]]
        for change in ("2027-03-28", "2027-10-31"):
            at = days.index(change)
            self.assertEqual(days.count(change), 1)
            before, after = (date.fromisoformat(days[at + n]) for n in (-1, 1))
            self.assertEqual((after - before).days, 2)


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str, start: str) -> str:
        raw = self.raw[name]
        return raw[raw.index(start):raw.index("</section>", raw.index(start))]

    def test_each_calculator_is_straight_after_the_download_buttons_with_hqs_words(self):
        for name, heading, kind, views in (
                (ONE_P_PAGE, "1p challenge calculator", "1p", ["By month", "By week", "Every day"]),
                (CHART_PAGE, "52-week challenge calculator", "52-week", ["By month", "By week"])):
            raw, box = self.raw[name], self.section(name, '<section class="calculator"')
            self.assertRegex(raw, r'<p class="download-note">[^<]*</p>\n<section class="calculator"', name)
            self.assertEqual(Page(box).headings["h2"], [heading])
            self.assertIn(f'<form class="calc plan" id="savings-calculator" data-kind="{kind}" novalidate>', box)
            self.assertIn('value="2027-01-01" min="2020-01-01" max="2099-12-31"', box)
            self.assertEqual(re.findall(r'aria-pressed="\w+">([^<]+)<', box), views, name)
            self.assertIn(">Print my plan</button>", box)
            self.assertNotIn(" name=", box, "nothing typed has a name to be sent under")
            self.assertIn('<script src="/assets/savings-calculator.js" defer></script>', raw)
            self.assertIn(build.CALCULATOR_CSP, raw)
        one = self.section(ONE_P_PAGE, '<section class="calculator"')
        self.assertIn("<p>Starting late, or want your own dates? Pick your start date.</p>", one)
        self.assertEqual(re.findall(r"<option[^>]*>([^<]+)<", one), ["1p first, going up", "£3.65 first, going down"])
        self.assertIn("The 2027 monthly and weekly tables are further down this page.", one)
        self.assertEqual(re.findall(r"<option[^>]*>([^<]+)<", self.section(CHART_PAGE, '<section class="calculator"'))[:4],
                         ["50p", "£1", "£2", "£5"])

    def test_the_script_saves_and_sends_nothing(self):
        script = SCRIPT.read_text(encoding="utf-8")
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", script, flags=re.S)
        for word in ("fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "localStorage",
                     "sessionStorage", "indexedDB", "cookie", "import(", "importScripts", "http", "innerHTML",
                     "eval(", "Function(", "location", "history", "postMessage", "navigator"):
            self.assertNotIn(word, code, word)
        self.assertLess(len(script.encode("utf-8")), 17_000, "a small script")

    def test_the_weekly_table(self):
        box = self.section(ONE_P_PAGE, '<section class="weekly"')
        self.assertEqual(Page(box).headings["h2"], ["1p challenge weekly amounts"])
        self.assertIn("<p>Week 1 is 28p, and each week costs 49p more than the last.</p>", box)
        self.assertEqual(re.findall(r'<th scope="col">([^<]+)<', box), ["Week", "Starts (2027)", "Save", "Running total"])
        rows = re.findall(r'<tr><th scope="row">([^<]+)</th><td>([^<]+)</td><td>([^<]+)</td><td>([^<]+)</td></tr>', box)
        want, total, starts = [], 0, date(2027, 1, 1)               # 17zc: each week's first day
        for week in range(1, 53):
            amount = 28 + 49 * (week - 1)               # HQ's own line, not the page's code
            total += amount
            want.append((str(week), f"{starts.day} {MONTHS[starts.month - 1][:3]}", pounds(amount), pounds(total)))
            starts += timedelta(days=7)
        want.append(("Day 365", "31 Dec", "£3.65", pounds(total + 365)))
        self.assertEqual(rows, want)
        self.assertEqual((rows[0][1], rows[1][1], rows[51][1:3], rows[52][3]), ("1 Jan", "8 Jan", ("24 Dec", "£25.27"), "£667.95"))

    def test_the_figures_for_starting_late(self):
        """17zc: what's saved by 20 January, and by week 4."""
        self.assertEqual((sum(range(1, 21)), sum(range(1, 5))), (210, 10))

    def test_the_readme_names_every_file_that_says_2027(self):
        """17zc: so none is missed when the pages move to 2028. The chart pages, their code and the pages that link."""
        note = (ROOT / "README.md").read_text(encoding="utf-8").split("## Moving the savings pages to 2028")[1].split("\n## ")[0]
        places = [*(ROOT / "content/pages").glob("*.json"), *(ROOT / "content/guides").glob("*savings*.json"),
                  ROOT / "content/guides/money.json", ROOT / "tools/chart_words.py", ROOT / "tools/make_chart.py",
                  ROOT / "tools/make_chart_pictures.py"]
        for path in places:
            if "2027" in path.read_text(encoding="utf-8"):
                self.assertIn(f"`{path.relative_to(ROOT).as_posix()}`", note)

    def test_the_100_pages_table_and_figures(self):
        raw = self.raw[HUNDRED_PAGE]
        rows = re.findall(r'<tr><th scope="row">([^<]+)</th><td>([^<]+)</td><td>([^<]+)</td></tr>', raw)
        self.assertEqual(rows, [("1p", "£50.50", "£1"), ("10p", "£505", "£10"), ("50p", "£2,525", "£50"),
                                ("£1", "£5,050", "£100")])
        numbers = 100 * 101 // 2
        self.assertEqual([numbers * w for w in (1, 10, 50, 100)], [5050, 50500, 252500, 505000])
        text = Page(raw).visible
        self.assertEqual(sum(range(94, 101)), 679)
        self.assertEqual(date(2027, 1, 1) + timedelta(days=99), date(2027, 4, 10))
        self.assertEqual(round(100 * sum(range(1, 51)) / numbers), 25)
        for line in ("it's £5,050 in 100 days. That's £50.50 a day on average, and in order the last seven days alone "
                     "come to £679. It's a lot to find, so check it fits before you start.", "Start on 1 January 2027 and you'll finish on 10 April.",
                     "averages about 51p a day", "it averages £5.05 a day", "about £25 a day", "it takes 50 weeks"):
            self.assertIn(line, text)
        self.assertNotIn("/listing/4621380457", raw, "one card, the tracker's, and no pack")
        self.assertEqual(raw.count('<article class="card'), 1)

    def test_free_savings_charts_near_the_top_of_the_savings_guide(self):
        raw, box = self.raw[SAVINGS_PAGE], self.section(SAVINGS_PAGE, '<section class="free-charts"')
        self.assertEqual(Page(box).headings["h2"], ["Free savings charts to print"])
        self.assertRegex(raw, r'<p class="answer">[^\n]*</p>\n<section class="free-charts"')
        self.assertEqual(re.findall(r'<li><a href="([^"]+)"', box),
                         [ONE_P, WEEKS, "/100-day-savings-challenge/"])
        line = re.search(r"<p>(.*?)</p>", box).group(1)
        self.assertEqual((line.count("savings chart"), line.count("money saving chart")), (1, 1), "once each, in one sentence")
        self.assertEqual([len(re.findall(r"[.] |[.]$", part)) for part in line.split(" Tick it off as a habit too")], [1, 1])   # 17zj
        for src in re.findall(r'src="([^"]+)"', box):
            self.assertEqual(build.image_size(self.out / src.lstrip("/")), build.CHART_PICTURE)
            self.assertEqual(build.image_size(self.out / src.lstrip("/").replace(".webp", "-2x.webp")), (360, 510))
        self.assertEqual(len(re.findall(r'alt="[^"]{20,}"', box)), 3)

    def test_the_three_charts_link_to_each_other_and_are_listed_together(self):
        paths = {ONE_P_PAGE: ONE_P, CHART_PAGE: WEEKS, HUNDRED_PAGE: "/100-day-savings-challenge/"}
        for name in paths:
            for other, path in paths.items():
                if other != name:
                    self.assertIn(f'<li><a href="{path}">', self.raw[name], f"{name} to {other}")
        llms = (self.out / "llms.txt").read_text(encoding="utf-8")
        for path in paths.values():
            self.assertIn(f"https://brewandpaper.co.uk{path})", llms.split("## Free printables")[1].split("## Our files")[0])
            self.assertIn(f'<a href="{path}">', re.search(r'<p class="free-line">.*?</p>', self.raw["index.html"]).group(0))
        for name in (*paths, SAVINGS_PAGE):
            self.assertIn('<time datetime="2026-12-30">30 December 2026</time>', self.raw[name], name)       # 17zj


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the calculators weren't used")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)
        cls.browser.ws.call("Emulation.setTimezoneOverride", timezoneId="Europe/London")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def open(self, path: str, now: str, width: int = 1280, **kw) -> None:
        """The page, with the reader's clock at `now` (local time, such as 2027-01-20T09:00)."""
        source = ("(() => { const R = Date; const at = new R(%s).getTime(); window.__blocked = []; window.__moved = 0;"
                  "document.addEventListener('securitypolicyviolation', e => window.__blocked.push(e.blockedURI));"
                  "new PerformanceObserver(l => l.getEntries().forEach(e => { window.__moved += e.value; }))"
                  ".observe({type: 'layout-shift', buffered: true});"
                  "window.Date = class extends R { constructor(...a) { if (a.length) super(...a); else super(at); }"
                  "static now() { return at; } }; window.print = () => { window.__printed = (window.__printed || 0) + 1; };"
                  "})()" % json.dumps(now))
        watch = self.browser.ws.call("Page.addScriptToEvaluateOnNewDocument", source=source)
        self.browser.open(path, width=width, **kw)
        self.browser.ws.call("Page.removeScriptToEvaluateOnNewDocument", identifier=watch["identifier"])

    def pick(self, **fields: str) -> None:
        for key, value in fields.items():
            self.browser.js(f"""(() => {{ const e = document.getElementById('plan-{key}'); e.value = {json.dumps(value)};
                e.dispatchEvent(new Event('input', {{bubbles: true}})); }})()""")

    def view(self, name: str) -> None:
        self.browser.js(f"document.querySelector('.plan-views button[value={name}]').click()")

    def answers(self) -> list[str]:
        return self.browser.js("""[...['now', 'saved', 'finish', 'total'].map(k =>
            document.querySelector('[data-answer=' + k + ']').textContent), document.querySelector('.plan-line').textContent]""")

    def rows(self, where: str = ".plan-tables") -> list[list[str]]:
        return self.browser.js(f"""[...document.querySelectorAll('{where} tbody tr')].map(r => [...r.cells].map(c =>
            c.querySelector('time') ? c.querySelector('time').dateTime : c.textContent))""")

    def test_the_date_it_opens_on(self):
        for now, opens, today in (("2026-12-22T09:00", "2027-01-01", "Not started yet"),
                                  ("2026-12-31T23:59", "2027-01-01", "Not started yet"),
                                  ("2027-01-01T00:01", "2027-01-01", "1p"),
                                  ("2027-01-20T23:30", "2027-01-20", "1p"),
                                  ("2027-07-01T00:30", "2027-07-01", "1p")):         # summer time: still the reader's date
            self.open(ONE_P, now)
            self.assertEqual(self.browser.js("document.getElementById('plan-start').value"), opens, now)
            self.assertEqual(self.answers()[0], today, now)

    def test_joining_late_and_the_answers_change_as_you_choose(self):
        self.open(ONE_P, "2027-01-20T09:00")
        self.pick(start="2027-01-01")
        self.assertEqual(self.answers(), ["20p", "£2.10", "31 December 2027", "£667.95", "To catch up today, put in £2.10."])
        self.pick(order="down")
        self.assertEqual(self.answers()[:2], ["£3.46", "£71.10"])
        self.assertEqual(sum(range(346, 366)), 7110)
        self.pick(start="2027-01-15", order="up")
        self.assertEqual(self.answers(), ["6p", "21p", "14 January 2028", "£667.95", ""])
        self.pick(start="")
        self.assertEqual(self.answers(), ["–"] * 4 + ["Pick a start date between 2020 and 2099."])
        self.assertEqual(self.browser.js("[document.querySelectorAll('.plan-tables table').length, "
                                         "document.querySelector('.plan-go button').disabled, "
                                         "document.getElementById('plan-start').getAttribute('aria-invalid')]"), [0, True, "true"])
        self.pick(start="2028-02-29")
        self.assertEqual(self.answers(), ["Not started yet", "Nothing yet", "27 February 2029", "£667.95", ""])
        self.assertEqual(self.browser.js("window.__blocked"), [], "the policy blocks nothing it needs")
        self.assertEqual(self.browser.js("[document.cookie, localStorage.length, sessionStorage.length]"), ["", 0, 0])

    def test_the_three_views_of_the_1p_plan_show_every_date_and_amount(self):
        self.open(ONE_P, "2026-12-22T09:00")
        for start in ("2027-01-01", "2027-01-15", "2028-02-29", "2027-12-31"):
            for order in ("up", "down"):
                want = expected("1p", start, 1, order == "down")
                self.pick(start=start, order=order)
                self.view("month")
                self.assertEqual(self.rows(), [[name, pounds(n)] for name, n in want["months"]], start)
                self.view("week")
                names = [str(n) for n in range(1, 53)] + ["Day 365"]
                self.assertEqual(self.rows(), [[name, d, pounds(n), pounds(t)]
                                               for name, (d, n, t) in zip(names, want["weeks"])], start)
                self.view("day")
                self.assertEqual(self.rows(), [[d, pounds(n), ""] for d, n, _ in want["days"]], start)
                self.assertEqual(self.browser.js("[...document.querySelectorAll('.plan-tables caption')].map(c => c.textContent)"),
                                 [name for name, _ in want["months"]], "each month's heading has its year")
                self.assertEqual(self.browser.js("document.querySelectorAll('.plan-tables .plan-box').length"), 365)

    def test_the_52_week_plan_at_every_step(self):
        self.open(WEEKS, "2027-01-20T09:00")
        for step in (50, 100, 200, 500):
            for order in ("up", "down"):
                want = expected("52-week", "2027-01-15", step, order == "down")
                self.pick(start="2027-01-15", step=str(step), order=order)
                pence = step == 50
                self.assertEqual(self.answers(), [pounds(want["days"][0][1], pence) + " (week 1)", pounds(want["days"][0][1], pence),
                                                  "13 January 2028", pounds(want["total"], pence), ""])
                self.view("month")
                self.assertEqual(self.rows(), [[name, pounds(n, pence)] for name, n in want["months"]])
                self.assertEqual(self.browser.js("document.querySelector('.plan-note').textContent"),
                                 "Each week is counted in the month its first day falls in.")
                self.view("week")
                self.assertEqual(self.rows(), [[str(n), d, pounds(a, pence), pounds(t, pence)]
                                               for n, (d, a, t) in enumerate(want["days"], 1)])

    def key(self, key: str, code: int, text: str = "") -> None:
        for kind in ("keyDown", "keyUp"):
            self.browser.ws.call("Input.dispatchKeyEvent", type=kind, key=key, code=key, windowsVirtualKeyCode=code,
                                 nativeVirtualKeyCode=code, **({"text": text} if text and kind == "keyDown" else {}))

    def test_with_only_a_keyboard(self):
        """Tab goes through the calculator in reading order, the arrow keys change the order, Enter chooses a view
        and prints, and the view's button says which is on."""
        self.open(ONE_P, "2027-01-20T09:00")
        self.browser.js("document.getElementById('plan-start').focus()")
        stops = ["plan-start"]
        for _ in range(12):
            self.key("Tab", 9)
            here = self.browser.js("document.activeElement.id || document.activeElement.value || document.activeElement.textContent")
            if here != stops[-1]:
                stops.append(here)
            if here == "Print my plan":
                break
        self.assertEqual(stops, ["plan-start", "plan-order", "month", "week", "day", "Print my plan"])
        self.key("Enter", 13, "\r")
        self.assertEqual(self.browser.js("window.__printed"), 1, "Enter on the button prints")
        self.browser.js("window.dispatchEvent(new Event('afterprint'))")
        self.browser.js("document.getElementById('plan-order').focus()")
        self.key("ArrowDown", 40)
        self.assertEqual(self.answers()[0], "£3.65")
        self.browser.js("document.querySelector('.plan-views button[value=week]').focus()")
        self.key("Enter", 13, "\r")
        self.assertEqual(self.browser.js("[...document.querySelectorAll('.plan-views button')].map(b => b.getAttribute('aria-pressed'))"),
                         ["false", "true", "false"])
        self.assertEqual(self.browser.js("document.activeElement.value"), "week", "the focus stays put")

    def test_what_a_screen_reader_is_told(self):
        """From the browser's own accessibility tree: each box's name, the group of views, the answers as a live
        region, and each table's name."""
        self.open(ONE_P, "2027-01-20T09:00")
        self.browser.ws.call("Accessibility.enable")
        nodes = self.browser.ws.call("Accessibility.getFullAXTree")["nodes"]
        self.browser.ws.call("Accessibility.disable")
        said = {(n["role"]["value"], n.get("name", {}).get("value", "")) for n in nodes if not n.get("ignored") and "role" in n}
        for role, name in (("Date", "Start date"), ("combobox", "Order"), ("group", "Show my plan"), ("button", "By month"),
                           ("button", "Print my plan"), ("table", "By month"), ("columnheader", "Save"),
                           ("rowheader", "January 2027")):
            self.assertIn((role, name), said)
        self.assertEqual(self.browser.js("document.querySelector('.plan-results').getAttribute('aria-live')"), "polite")
        self.assertEqual(self.browser.js("document.getElementById('plan-start').getAttribute('aria-describedby')"), "plan-line")

    def test_a_360_px_phone(self):
        for path, views in ((ONE_P, ("month", "week", "day")), (WEEKS, ("month", "week"))):
            self.open(path, "2027-01-20T09:00", width=360, height=780, scale=2, phone=True)
            for view in views:
                self.view(view)
                wide, right, short, cut = self.browser.js("""(() => {
                    const all = [...document.querySelectorAll('#savings-calculator input, #savings-calculator select, #savings-calculator button')];
                    const cells = [...document.querySelectorAll('.plan-tables th, .plan-tables td, .plan-tables caption')];
                    return [document.documentElement.scrollWidth,
                            Math.max(...[...all, ...cells].map(e => e.getBoundingClientRect().right)),
                            Math.min(...all.map(e => e.getBoundingClientRect().height)),
                            cells.filter(e => e.scrollWidth > e.clientWidth + 1).length]; })()""")
                self.assertEqual((wide, cut), (360, 0), f"{path} {view}: nothing scrolls sideways or is cut off")
                self.assertLessEqual(right, 344.5, f"{path} {view}")
                self.assertGreaterEqual(short, 44, f"{path} {view}: everything's big enough to tap")

    def test_the_weekly_table_is_readable_on_a_360_px_phone(self):
        """17zc: four columns, each row on one line, nothing cut off, at the size of the words around it."""
        self.open(ONE_P, "2026-12-22T09:00", width=360, height=780, scale=2, phone=True)
        right, lines, size = self.browser.js("""(() => {
            const cells = [...document.querySelectorAll('.weekly tbody th, .weekly tbody td')], words = document.createRange();
            const boxes = cells.map(c => { words.selectNodeContents(c); return words.getClientRects().length; });
            return [Math.max(...[...document.querySelectorAll('.weekly th, .weekly td')].map(c => c.getBoundingClientRect().right)),
                    Math.max(...[...document.querySelectorAll('.weekly tbody tr')].map(r => r.getBoundingClientRect().height)),
                    Math.min(...cells.map(c => parseFloat(getComputedStyle(c).fontSize)))]; })()""")
        self.assertLessEqual(right, 344.5)
        self.assertLess(lines, 45, "every row is one line")
        self.assertGreaterEqual(size, 16)

    def test_nothing_moves_when_the_script_fills_it_in(self):
        """The calculator is near the top of its page, so its place is kept: no layout shift, before the start or
        after it (when the plan can touch 13 months)."""
        for path in (ONE_P, WEEKS):
            for now in ("2026-12-22T09:00", "2027-01-20T09:00"):
                for size in (dict(width=412, height=823, phone=True), dict(width=1350, height=940)):
                    self.open(path, now, **size)
                    self.browser.js("new Promise(r => setTimeout(r, 250)).then(() => true)")
                    self.assertLess(self.browser.js("window.__moved"), 0.02, f"{path} {now} {size}")

    def test_print_my_plan_prints_the_view_and_nothing_else_on_a4(self):
        for path, view, sheets in ((ONE_P, "month", 1), (ONE_P, "week", 1), (ONE_P, "day", 2), (WEEKS, "month", 1),
                                   (WEEKS, "week", 1)):
            for start in ("2027-01-01", "2028-02-29", "2027-12-31"):
                self.open(path, "2026-12-22T09:00")
                self.pick(start=start)
                self.view(view)
                screen = self.rows()
                self.browser.js("document.querySelector('.plan-go button').click()")
                self.assertEqual(self.rows(".plan-print"), screen, f"{path} {view}: what's on screen")
                self.browser.ws.call("Emulation.setDeviceMetricsOverride", width=673, height=1017, deviceScaleFactor=1, mobile=False)
                self.browser.ws.call("Emulation.setEmulatedMedia", media="print")       # A4 inside its margins
                shown, feet, over, colours, small = self.browser.js("""(() => {
                    const seen = e => e.getClientRects().length > 0;
                    const sheet = document.querySelector('.plan-print');
                    const cells = [...sheet.querySelectorAll('th, td, caption')];
                    const words = document.createRange();
                    const cut = cells.filter(c => { words.selectNodeContents(c); const r = words.getBoundingClientRect(),
                        t = c.closest('table').getBoundingClientRect(), n = c.nextElementSibling;
                        return r.right > 673 || (n && c.tagName !== 'CAPTION' && n.childNodes.length && (words.selectNodeContents(n),
                               r.right > words.getBoundingClientRect().left + 0.5)); });
                    return [[...document.body.children].filter(e => seen(e)).map(e => e.className),
                            [...sheet.querySelectorAll('.plan-sheet-foot')].map(e => e.textContent), cut.length,
                            [...new Set([...sheet.querySelectorAll('*')].map(e => getComputedStyle(e).color))],
                            Math.min(99, ...[...sheet.querySelectorAll('.plan-box')].map(e => e.getBoundingClientRect().width))]; })()""")
                self.browser.ws.call("Emulation.setEmulatedMedia", media="")
                self.assertEqual(shown, ["plan-print"], "nothing else from the page")
                self.assertEqual(feet, ["brewandpaper.co.uk"] * sheets)
                self.assertEqual(over, 0, f"{path} {view} {start}: no words run into the next or off the page")
                self.assertEqual(colours, ["rgb(0, 0, 0)"], "black on white")
                self.assertGreaterEqual(small, 15, "a box is 4 mm or more")
                pdf = base64.b64decode(self.browser.ws.call("Page.printToPDF", preferCSSPageSize=True)["data"])
                self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), sheets, f"{path} {view} {start}")
                boxes = {tuple(round(float(n)) for n in m.split()) for m in re.findall(rb"/MediaBox\s*\[([\d. ]+)\]", pdf)}
                self.assertEqual(len(boxes), 1)
                for got, a4 in zip(boxes.pop(), (0, 0, 595, 842)):
                    self.assertLessEqual(abs(got - a4), 1, "A4")
                # the browser says when it has printed, and the page is as it was
                self.assertEqual(self.browser.js("[document.querySelectorAll('.plan-print').length, document.body.className]"), [0, ""])

    def test_without_javascript_the_tables_are_there_and_the_calculator_isnt(self):
        self.browser.ws.call("Emulation.setScriptExecutionDisabled", value=True)
        try:
            self.browser.open(ONE_P, width=1280)
            shown = self.browser.js("""[document.querySelector('.calc-no-script').getClientRects().length,
                document.getElementById('savings-calculator').getClientRects().length,
                document.querySelectorAll('.weekly tbody tr').length, document.querySelectorAll('.monthly .adds-up tbody tr').length]""")
        finally:
            self.browser.ws.call("Emulation.setScriptExecutionDisabled", value=False)
        self.assertEqual(shown, [1, 0, 53, 12])


if __name__ == "__main__":
    unittest.main()
