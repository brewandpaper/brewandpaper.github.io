"""Tests for the debt calculator on /debt-snowball-vs-avalanche/ (prompt 17j). Standard library only:

    python -m unittest discover -s tests -v

- `Sums` runs the calculator's own tests under Node's test runner (tests/js/debt-calculator.test.js), and checks its
  sums a second way: the same months and pennies from a separate working in Python, for the guide's worked example
  and 300 random sets of debts. Skipped, and says so, where there's no Node.
- `Markup` reads what the build makes: HQ's words, where the calculator sits, and that the form sends nothing.
- `InTheBrowser` uses it in a headless Chrome or Edge (tests/browser.py): the guide's example, the warnings, adding
  debts up to eight, the keyboard, a 360 px phone, the page without JavaScript, and nothing fetched, stored or sent.
"""

import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import (CHART_PAGE, DEBT_PAGE, MTD_PAGE, ON_SALE, ONE_P_PAGE, PAGES, VIDEO_PAGES, Page,  # noqa: E402
                       build_into)  # noqa: E402

SCRIPT = ROOT / "assets" / "debt-calculator.js"
NODE_TESTS = ROOT / "tests" / "js" / "debt-calculator.test.js"
PATH = "/debt-snowball-vs-avalanche/"
# HQ's words (17j), as written
HEADING = "Try it with your own debts"
INTRO = ("Add up to eight debts and any extra you can pay each month. It works in your browser and doesn't save or send "
         "anything.")
FIELDS = ["Name (optional)", "Balance (£)", "Interest rate (APR %)", "Minimum payment (£ a month)"]
NOTE = ("An estimate only. It uses UK rules for APR (a yearly rate with compounding included), and assumes your payments "
        "stay the same and there's no new borrowing. Your lender's own figures will differ a little. Guidance only, not "
        "financial advice.")
# 17w: HQ's two lines near the calculator, as written: which rate to type, above the form, and one for US readers, under
# the note
RATE_LINE = "If your statement shows a simple rate and an effective (or compound) rate, use the effective one, or the APR."
US_LINE = "In the US, an APR is the monthly rate times 12, so US figures come out a little higher than these."
NO_SCRIPT = "Turn on JavaScript to use the calculator."
RESULT = "{method}: debt-free in {months}, with about {interest} in interest. Order: {names}."
WARNINGS = ["The minimum payment on {name} doesn't cover its interest, so it would never clear. Check the amount.",
            "This would take more than 50 years. Try paying a little more each month."]
# 17k: which method clears a first debt sooner, or both in the same month
FIRST_DEBT = ["The snowball clears your first debt in {snowball}, against {avalanche}.",
              "Both clear your first debt in {snowball}.",
              "The avalanche clears your first debt in {avalanche}, against {snowball}."]
# the guide's worked example, as someone would type it, and what the calculator says for it
EXAMPLE = [("Store card", "500", "19.9", "20"), ("Card A", "2000", "29.9", "60"), ("Card B", "3500", "24.9", "90")]
EXTRA = "130"
EXAMPLE_LINES = [
    "Snowball (smallest balance first): debt-free in 26 months, with about £1,669 in interest. Order: Store card, "
    "Card A, Card B.",
    "Avalanche (highest rate first): debt-free in 26 months, with about £1,614 in interest. Order: Card A, Card B, "
    "Store card.",
    "The avalanche saves about £55 in interest. The snowball clears your first debt in 4 months, against 13 months."]


def monthly_rate(apr: float) -> float:
    """17w: a month's rate by UK rules for APR, which include compounding: (1 + APR)^(1/12) - 1."""
    return (1 + apr / 100) ** (1 / 12) - 1


def pay_off(debts: list[tuple], extra: float, method: str, pennies: bool = True):
    """A second working of one method, in whole pennies, written from HQ's description rather than from the script:
    each month, interest on every balance (balance x the month's rate, to the penny), every minimum, then the extra and
    the freed-up minimums on one debt at a time in the method's order, never more than a balance. Returns (months or
    None past 600, interest in pennies, the month the first debt clears). With `pennies` off, the interest isn't
    rounded, as in HQ's own figures."""
    def pence(x):
        return int(x * 100 + 0.5)

    owed = [pence(b) for _, b, _, _ in debts]
    rates = [r for _, _, r, _ in debts]
    minimums = [pence(m) for _, _, _, m in debts]
    key = (lambda i: (owed[i], i)) if method == "snowball" else (lambda i: (-rates[i], i))
    plan = sorted(range(len(debts)), key=key)
    budget = pence(extra) + sum(minimums)
    interest, month, first = 0, 0, None
    while any(o > (0 if pennies else 1e-6) for o in owed):
        if month == 600:
            return None, interest, first
        month += 1
        for i, o in enumerate(owed):
            added = (int(o * monthly_rate(rates[i]) + 0.5) if pennies else o * monthly_rate(rates[i])) if o > 0 else 0
            owed[i] += added
            interest += added
        left = budget
        for i in range(len(owed)):
            paid = min(owed[i], minimums[i])
            owed[i] -= paid
            left -= paid
        for i in plan:
            paid = min(owed[i], left)
            owed[i] -= paid
            left -= paid
        if first is None and any(o <= (0 if pennies else 1e-6) for o in owed):
            first = month
    return month, interest, first


def node() -> str | None:
    return shutil.which("node")


class Sums(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not node():
            raise unittest.SkipTest("no Node on this computer, so the calculator's sums weren't run")

    def test_the_calculators_own_tests_pass_under_node(self):
        run = subprocess.run([node(), "--test", str(NODE_TESTS)], capture_output=True, text=True, encoding="utf-8",
                             cwd=ROOT, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertRegex(run.stdout, r"\bfail 0\b")
        self.assertRegex(run.stdout, r"\bpass ([1-9]\d*)\b")

    def test_the_sums_agree_with_a_second_working(self):
        """The script and pay_off() above, written separately, agree to the month and the penny: on the guide's
        example (whose months and pounds are the guide's own) and on 300 random sets of up to eight debts."""
        rng = random.Random(17)
        cases = [([("Store card", 500, 19.9, 20), ("Card A", 2000, 29.9, 60), ("Card B", 3500, 24.9, 90)], 130)]
        for _ in range(300):
            debts = []
            for i in range(rng.randint(1, 8)):
                balance = round(rng.uniform(20, 9000), 2)
                rate = round(rng.uniform(0, 40), 1)
                debts.append((f"D{i}", balance, rate, round(balance * monthly_rate(rate) + rng.uniform(1, 150), 2)))
            cases.append((debts, round(rng.uniform(0, 300), 2)))
        program = (f"const c = require({json.dumps(str(SCRIPT))});"
                   "const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                   "console.log(JSON.stringify(cases.map(([ds, extra]) => ['snowball', 'avalanche'].map(m => {"
                   "  const r = c.payOff(ds.map(([name, balance, apr, minimum]) => ({name, balance, apr, minimum})),"
                   "                     extra, m); return [r.months, r.interest, r.first]; }))));")
        run = subprocess.run([node(), "-e", program], input=json.dumps(cases), capture_output=True, text=True,
                             encoding="utf-8", timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr)
        got = json.loads(run.stdout)
        for (debts, extra), (snowball, avalanche) in zip(cases, got):
            self.assertEqual(snowball, list(pay_off(debts, extra, "snowball")), (debts, extra))
            self.assertEqual(avalanche, list(pay_off(debts, extra, "avalanche")), (debts, extra))
        snowball, avalanche = got[0]
        self.assertEqual((snowball[0], round(snowball[1] / 100), snowball[2]), (26, 1669, 4), "the guide's snowball")
        self.assertEqual((avalanche[0], round(avalanche[1] / 100), avalanche[2]), (26, 1614, 13), "and its avalanche")

    def test_hqs_known_answers(self):
        """17w (HQ): £3,500 at 24.9% is £65.45 of interest in a month, not £72.63; and the guide's three debts with
        £300 a month are debt-free in 26 months both ways, with £1,668.54 and £1,613.92 of interest before any rounding
        to the penny, the first debt clearing in month 4 and month 13. The calculator's own pennies are within £1."""
        self.assertEqual(int(350000 * monthly_rate(24.9) + 0.5), 6545)
        self.assertEqual(int(350000 * 24.9 / 1200 + 0.5), 7263, "the old method, APR divided by 12")
        example = [("Store card", 500, 19.9, 20), ("Card A", 2000, 29.9, 60), ("Card B", 3500, 24.9, 90)]
        for method, hq, first in (("snowball", 166854, 4), ("avalanche", 161392, 13)):
            months, interest, cleared = pay_off(example, 130, method, pennies=False)
            self.assertEqual((months, round(interest), cleared), (26, hq, first), method)
            months, interest, cleared = pay_off(example, 130, method)
            self.assertEqual((months, cleared), (26, first), method)
            self.assertLessEqual(abs(interest - hq), 100, method)
        program = (f"const c = require({json.dumps(str(SCRIPT))});"
                   "console.log(JSON.stringify([c.monthsInterest(350000, 24.9), c.monthsInterest(350000, 0)]));")
        run = subprocess.run([node(), "-e", program], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(json.loads(run.stdout), [6545, 0], run.stderr)


class Markup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.page = Page(cls.raw[DEBT_PAGE])
        cls.site = build.Site(ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def form(self) -> str:
        raw = self.raw[DEBT_PAGE]
        return raw[raw.index('<section class="calculator"'):raw.index("</section>", raw.index('class="calculator"'))]

    def test_hqs_words_are_on_the_page_and_in_the_script(self):
        form = self.form()
        text = Page(form).visible
        self.assertIn(f"<h2>{HEADING}</h2>", form)
        self.assertIn(INTRO, text)
        self.assertEqual(re.findall(r"<legend>([^<]+)</legend>", form), ["Debt 1", "Debt 2", "Debt 3"])
        labels = re.findall(r'<label for="debt-(\d)-\w+">([^<]+)</label>', form)
        self.assertEqual([build.html.unescape(words).replace(" ", " ") for _, words in labels], FIELDS * 3)
        self.assertEqual(form.count("(APR&nbsp;%)"), 3, "APR % stays on one line")
        self.assertEqual(re.findall(r"<button [^>]*>([^<]+)</button>", form), ["Add another debt", "Compare"])
        self.assertIn('<label for="debt-extra">Extra each month (£)</label>', form)
        self.assertIn(NOTE, text)
        notes = [Page(n).visible.strip() for n in re.findall(r'<p class="calc-note">(.*?)</p>', form, re.S)]
        self.assertEqual(notes[:2], [NOTE, US_LINE], "the US line is right under the note")
        before = self.raw[DEBT_PAGE][self.raw[DEBT_PAGE].index(f"<h2>{HEADING}</h2>"):
                                     self.raw[DEBT_PAGE].index('<form class="calc"')]
        self.assertIn(f"<p>{build.esc(RATE_LINE)}</p>", before, "which rate to type is above the form")
        self.assertIn(f'<noscript><p class="calc-no-script">{NO_SCRIPT}</p></noscript>', form)
        script = SCRIPT.read_text(encoding="utf-8")
        for words in [RESULT, *WARNINGS, "Snowball (smallest balance first)", "Avalanche (highest rate first)",
                      "The avalanche saves about {saved} in interest.", "Both cost about the same in interest.",
                      *FIRST_DEBT]:
            self.assertIn(json.dumps(words, ensure_ascii=False), script, words)

    def test_it_sits_below_the_worked_example_and_above_the_routine(self):
        h2 = self.page.headings["h2"]
        self.assertEqual(h2.index(HEADING), h2.index("A worked example") + 1)
        self.assertLess(h2.index(HEADING), h2.index("The routine: a monthly statement check"))
        self.assertIn(f'<li><a href="#try-it-with-your-own-debts">{HEADING}</a></li>', self.raw[DEBT_PAGE],
                      "it's listed under On this page")

    def test_the_form_is_hidden_until_its_script_runs_and_can_send_nothing(self):
        form = self.form()
        self.assertIn('<form class="calc" id="debt-calculator" data-most="8" hidden>', form)
        self.assertNotRegex(form, r"<form[^>]*\b(action|method)=", "nowhere to send it")
        for m in re.finditer(r"<input ([^>]*)>", form):
            attrs = m.group(1)
            self.assertNotIn("name=", attrs, "a field with no name is never sent")
            self.assertIn('autocomplete="off"', attrs)
            ident = re.search(r'id="([^"]+)"', attrs).group(1)
            self.assertEqual(form.count(f'<label for="{ident}">'), 1, f"{ident} has its label")
        self.assertEqual(len(re.findall(r"<input ", form)), 3 * 4 + 1)
        self.assertEqual(len(re.findall(r'type="number"', form)), 3 * 3 + 1)
        self.assertIn('<div class="calc-results" aria-live="polite"></div>', form, "a polite live region")
        self.assertLess(form.index("calc-results"), form.index("calc-note"), "the note is under the results")
        head = self.raw[DEBT_PAGE][:self.raw[DEBT_PAGE].index("</head>")]
        # 17x: the debt page has a walkthrough video, so its policy lets in YouTube's frame, and nothing wider
        self.assertIn(f'<meta http-equiv="Content-Security-Policy" content="{build.VIDEO_CSP}">', head)
        self.assertEqual(build.VIDEO_CSP, build.CALCULATOR_CSP.replace("frame-src 'none'",
                                                                       "frame-src https://www.youtube-nocookie.com"))
        # 17m: Cloudflare Web Analytics' script and its one address for connections, and nothing else new
        self.assertEqual(build.CALCULATOR_CSP, "default-src 'self'; script-src 'self' https://static.cloudflareinsights"
                                               ".com; connect-src https://cloudflareinsights.com; form-action 'none'; "
                                               "base-uri 'none'; object-src 'none'; frame-src 'none'")
        self.assertLess(head.index("Content-Security-Policy"), head.index("<link"), "the policy comes first")
        self.assertIn('<script src="/assets/debt-calculator.js" defer></script>', head)
        self.assertTrue((self.out / "assets" / "debt-calculator.js").is_file())

    def test_the_calculator_is_the_only_script_and_its_page_the_only_one_with_buttons(self):
        for name, raw in self.raw.items():
            scripts = re.findall(r"<script\b([^>]*)>", raw)
            beacon = [s for s in scripts if "static.cloudflareinsights.com" in s]       # 17m: on every page
            self.assertEqual(len(beacon), 1, name)
            ours = [s for s in scripts if "application/ld+json" not in s and s not in beacon]
            mine = {DEBT_PAGE: ' src="/assets/debt-calculator.js" defer',                 # 17s: and the checker
                    MTD_PAGE: ' src="/assets/mtd-checker.js" defer',
                    ONE_P_PAGE: ' src="/assets/savings-calculator.js" defer',             # 17zb
                    CHART_PAGE: ' src="/assets/savings-calculator.js" defer'}
            video = ' src="/assets/video.js" defer'                     # 17x: and the walkthroughs' player
            want = ([mine[name]] if name in mine else []) + ([video] if name in VIDEO_PAGES else [])
            want += [' src="/assets/sale.js" defer'] if name in ON_SALE else []                   # 17zl
            self.assertEqual(ours, want, name)
            self.assertEqual("Content-Security-Policy" in raw, bool(want), name)
            buttons = {DEBT_PAGE: 2, MTD_PAGE: 2, ONE_P_PAGE: 4, CHART_PAGE: 3}
            self.assertEqual(raw.count("<button"), buttons.get(name, 0) + (name in VIDEO_PAGES), name)
            self.assertEqual("<form" in raw, name in mine, name)
        self.assertEqual([g["path"] for g in self.site.guides if any(s.get("calculator") for s in g["sections"])],
                         [PATH])

    def test_the_script_saves_and_sends_nothing(self):
        """No storage, no cookies, no requests, nothing from anywhere else: the script only reads the form and writes
        the answers."""
        script = SCRIPT.read_text(encoding="utf-8")
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", script, flags=re.S)
        for word in ("fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "localStorage",
                     "sessionStorage", "indexedDB", "cookie", "import(", "importScripts", "http", "innerHTML",
                     "eval(", "Function(", "location", "history", "postMessage", "navigator"):
            self.assertNotIn(word, code, word)
        self.assertLess(len(script.encode("utf-8")), 16_000, "a small script")

    def test_the_debt_page_is_still_light(self):
        weight = (self.out / DEBT_PAGE).stat().st_size + (self.out / "assets" / "debt-calculator.js").stat().st_size
        self.assertLess(weight, 60_000, f"the page and its script: {weight:,} bytes")


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the calculator wasn't used")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def fill(self, rows: list[tuple], extra: str = "") -> None:
        """Type into the form as someone would: each debt's four fields, then the extra."""
        self.browser.js(f"""(() => {{
            const rows = {json.dumps(rows)};
            const sets = [...document.querySelectorAll('#debt-calculator fieldset')];
            const keys = ['name', 'balance', 'apr', 'minimum'];
            sets.forEach(f => f.querySelectorAll('input').forEach(i => {{ i.value = ''; }}));
            rows.forEach((row, n) => keys.forEach((k, j) => {{
                const input = sets[n].querySelector('[data-field="' + k + '"]');
                input.value = row[j]; input.dispatchEvent(new Event('input', {{bubbles: true}})); }}));
            document.querySelector('[data-field="extra"]').value = {json.dumps(extra)};
            return true; }})()""")

    def compare(self) -> list[str]:
        self.browser.js("document.querySelector('#debt-calculator button[type=submit]').click()")
        return self.browser.js("[...document.querySelectorAll('.calc-results p')].map(p => p.textContent)")

    def test_the_guides_worked_example_gives_the_guides_figures_and_nothing_is_fetched_stored_or_sent(self):
        self.browser.open(PATH, width=1280)
        self.assertTrue(self.browser.js("!document.getElementById('debt-calculator').hidden"), "the script shows it")
        self.assertEqual(self.browser.js("document.querySelector('.calc-no-script') === null || "
                                         "document.querySelector('.calc-no-script').getClientRects().length"), True)
        before = self.browser.fetched()
        self.fill(EXAMPLE, EXTRA)
        self.assertEqual(self.compare(), EXAMPLE_LINES)
        self.assertEqual(self.browser.js("document.querySelector('.calc-results').getAttribute('aria-live')"), "polite")
        # before looking at fonts, as the browser's own tools may ask for the stylesheet again to do that (17zb)
        self.browser.js("new Promise(r => setTimeout(r, 300)).then(() => true)")
        self.assertEqual(self.browser.fetched(), before, "comparing asks the site for nothing")
        # 17n: the answers' figures are Arimo's plain zero, the words Atkinson Hyperlegible; the boxes use the page's
        # font, so what's typed in them too
        drawn = self.browser.fonts_drawing(".calc-results p")
        self.assertEqual(drawn.get("Arimo"), sum(c.isdigit() for c in EXAMPLE_LINES[0]), drawn)
        self.assertEqual(set(drawn), {"Arimo", "Atkinson Hyperlegible"}, drawn)
        self.assertEqual(self.browser.js("getComputedStyle(document.querySelector('#debt-1-balance')).fontFamily"),
                         self.browser.js("getComputedStyle(document.body).fontFamily"))
        self.assertEqual(self.browser.js("[document.cookie, localStorage.length, sessionStorage.length]"), ["", 0, 0])
        self.assertTrue(self.browser.js("location.href").endswith(PATH), "and the page stays where it is")

    def test_an_unnamed_debt_takes_its_number_and_empty_rows_are_left_out(self):
        self.browser.open(PATH, width=1280)
        self.fill([("", "500", "19.9", "20"), ("", "", "", ""), ("", "2000", "29.9", "60")], "130")
        lines = self.compare()
        self.assertTrue(lines[0].endswith("Order: Debt 1, Debt 3."), lines[0])
        self.assertTrue(lines[1].endswith("Order: Debt 3, Debt 1."), lines[1])

    def test_the_first_debt_line_says_which_method_clears_one_sooner(self):
        """17k: three cases, each as the page shows it after Compare."""
        self.browser.open(PATH, width=1280)
        for rows, extra, want in (
                (EXAMPLE, EXTRA, "The snowball clears your first debt in 4 months, against 13 months."),
                ([("Card", "400", "29.9", "40"), ("Loan", "3000", "9.9", "90")], "60",
                 "Both clear your first debt in 5 months."),
                ([("Card", "1000", "10", "10"), ("Loan", "1100", "30", "500")], "100",
                 "The avalanche clears your first debt in 2 months, against 3 months.")):
            self.fill(rows, extra)
            last = self.compare()[-1]
            self.assertTrue(last.endswith(" " + want), last)
            others = [line for line in FIRST_DEBT if not want.startswith(line.split(" {")[0])]
            for line in others:
                self.assertNotIn(line.split(" {")[0], last)

    def test_the_two_warnings(self):
        self.browser.open(PATH, width=1280)
        self.fill([("Car loan", "5000", "24", "50"), ("Card", "800", "20", "25")], "200")
        self.assertEqual(self.compare(), [WARNINGS[0].format(name="Car loan")])
        self.fill([("Card", "1000", "12", "9.49")])          # 17w: £9.49 is a month's interest, so it never clears
        self.assertEqual(self.compare(), [WARNINGS[1]])
        self.assertEqual(self.browser.js("[...document.querySelectorAll('.calc-results p')].map(p => p.className)"),
                         ["calc-warning"])

    def test_add_another_debt_up_to_eight_each_with_its_own_labels(self):
        self.browser.open(PATH, width=1280)
        for _ in range(7):
            self.browser.js("document.querySelector('.calc-more button').click()")
        state = self.browser.js("""(() => {
            const form = document.getElementById('debt-calculator');
            const ids = [...form.querySelectorAll('input')].map(i => i.id);
            const labelled = [...form.querySelectorAll('input')].every(i => i.labels.length === 1 && i.value === '');
            return [form.querySelectorAll('fieldset').length,
                    [...form.querySelectorAll('legend')].map(l => l.textContent),
                    ids.length === new Set(ids).size, labelled,
                    form.querySelector('.calc-more').hidden, document.activeElement.id]; })()""")
        self.assertEqual(state, [8, [f"Debt {n}" for n in range(1, 9)], True, True, True, "debt-8-name"])
        rows = [(f"Card {n}", str(100 * n), "20", "20") for n in range(1, 9)]
        self.fill(rows, "50")
        self.assertTrue(self.compare()[0].endswith("Order: " + ", ".join(r[0] for r in rows) + "."))

    def test_it_works_from_the_keyboard(self):
        self.browser.open(PATH, width=1280)
        self.fill(EXAMPLE, EXTRA)
        self.browser.js("document.getElementById('debt-extra').focus()")
        for kind in ("keyDown", "keyUp"):
            self.browser.ws.call("Input.dispatchKeyEvent", type=kind, key="Enter", code="Enter",
                                 windowsVirtualKeyCode=13, nativeVirtualKeyCode=13, **({"text": "\r"} if kind == "keyDown" else {}))
        self.browser.js("new Promise(r => setTimeout(r, 100)).then(() => true)")
        self.assertEqual(self.browser.js("[...document.querySelectorAll('.calc-results p')].map(p => p.textContent)"),
                         EXAMPLE_LINES, "Enter in a field compares")
        # every field and button can be reached with Tab, in the order they're read
        order = self.browser.js("""[...document.querySelectorAll('#debt-calculator input, #debt-calculator button')]
            .map(e => [e.tabIndex, e.disabled, e.getClientRects().length > 0])""")
        self.assertTrue(all(t == [0, False, True] for t in order), order)

    def test_a_360_px_phone(self):
        self.browser.open(PATH, width=360, height=780, scale=2, phone=True)
        found = self.browser.js("""(() => {
            const form = document.getElementById('debt-calculator');
            const box = e => e.getBoundingClientRect();
            const fields = [...form.querySelectorAll('fieldset')[0].querySelectorAll('input')].map(box);
            return [document.documentElement.scrollWidth, Math.ceil(box(form).right),
                    Math.min(...[...form.querySelectorAll('input, button')].map(e => box(e).height)),
                    fields[0].top === fields[1].top && fields[2].top === fields[3].top && fields[0].top < fields[2].top,
                    Math.round(fields[0].width)]; })()""")
        width, right, shortest, two_by_two, field = found
        self.assertEqual(width, 360, "nothing scrolls sideways")
        self.assertLessEqual(right, 360 - 16)
        self.assertGreaterEqual(shortest, 44, "every field and button is 44 px tall or more")
        self.assertTrue(two_by_two, "a debt's four fields are two by two")
        self.assertGreaterEqual(field, 120)
        self.fill(EXAMPLE, EXTRA)
        self.assertEqual(self.compare(), EXAMPLE_LINES)
        self.assertEqual(self.browser.js("document.documentElement.scrollWidth"), 360, "nor do the answers")

    def test_without_javascript_it_says_to_turn_it_on(self):
        self.browser.ws.call("Emulation.setScriptExecutionDisabled", value=True)
        try:
            self.browser.open(PATH, width=1280)
            shown = self.browser.js("""[getComputedStyle(document.querySelector('.calc-no-script')).display,
                document.querySelector('.calc-no-script').textContent,
                document.getElementById('debt-calculator').getClientRects().length]""")
        finally:
            self.browser.ws.call("Emulation.setScriptExecutionDisabled", value=False)
        self.assertEqual(shown, ["block", NO_SCRIPT, 0])

    def test_the_pages_policy_blocks_nothing_it_needs(self):
        """The Content-Security-Policy lets the page load its own fonts, pictures, stylesheet and script, and its
        structured data isn't touched: no violation from the first byte to the answers."""
        watch = self.browser.ws.call("Page.addScriptToEvaluateOnNewDocument", source=(
            "window.__blocked = []; document.addEventListener('securitypolicyviolation', "
            "e => window.__blocked.push(e.violatedDirective + ' ' + e.blockedURI));"))
        try:
            self.browser.open(PATH, width=1280)
            self.browser.read_to_the_bottom()
            self.fill(EXAMPLE, EXTRA)
            self.assertEqual(self.compare(), EXAMPLE_LINES)
            self.assertEqual(self.browser.js("window.__blocked"), [])
            self.assertTrue(self.browser.js("document.fonts.check('600 1em Fraunces')"), "the fonts load")
        finally:
            self.browser.ws.call("Page.removeScriptToEvaluateOnNewDocument", identifier=watch["identifier"])


if __name__ == "__main__":
    unittest.main()
