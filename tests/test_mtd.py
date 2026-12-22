"""Tests for the Making Tax Digital guide and its checker (prompt 17s) and the notices and safeguards (prompt 17t).
Standard library only:

    python -m unittest discover -s tests -v

- `Logic` runs the checker's own tests under Node (tests/js/mtd-checker.test.js). Skipped, and says so, without Node.
- `Markup` reads what the build makes: HQ's words, where they sit, the print line, the notices on the three pages, and
  that the checker's form can send nothing.
- `Guards` is 17t's: phrases that must never appear, no picture named after HMRC or the Crown, every guide's "Last
  reviewed" and every source's checked date, and a warning (not a failure) once the MTD page is 92 days unreviewed.
- `Printable` checks the free year at a glance (tools/make_mtd_glance.py): one A4 page, HQ's words, made from them.
- `InTheBrowser` uses the checker in a headless Chrome or Edge (tests/browser.py) as someone would: HQ's cases, the
  exemption lines, the keyboard, a 360 px phone, no JavaScript, nothing fetched, stored or sent, and both print views.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import (DEBT_PAGE, GUIDES, MONEY_FOUND_PAGE, MTD_PAGE, PAGES, PENSION_TAX_PAGE, PENSIONS_PAGE,  # noqa: E402
                       Page, build_into)
from tools import glance_words as gw  # noqa: E402

SCRIPT = ROOT / "assets" / "mtd-checker.js"
NODE_TESTS = ROOT / "tests" / "js" / "mtd-checker.test.js"
PATH = "/making-tax-digital/"
CONTENT = ROOT / "content" / "guides" / "making-tax-digital.json"
# HQ's words, as written (17s, with 17t's changes)
NOTICE = ("A quick check, not an official decision. Only HMRC can decide whether you need to use Making Tax Digital or "
          "whether you're exempt.")
NOTE = ("A quick check, not an official decision. It doesn't cover living outside the UK, partnerships, trusts, "
        "averaging relief or foster care income. Before you act, or decide not to, check GOV.UK or ask HMRC or an "
        "accountant. Guidance only, not tax advice. Facts checked against GOV.UK on {reviewed}.")
EXECUTOR = ("GOV.UK says personal representatives are automatically exempt in that role. Any outstanding tax returns "
            "still need to be sent.")
DIGITAL_END = "HMRC decides each case individually."
LOOKS = "From what you've entered, it looks as though"
RESULTS = {
    "2026": LOOKS + " you've needed to use Making Tax Digital for Income Tax since 6 April 2026, because your 2024 to "
                    "2025 income was over £50,000.",
    "2027": LOOKS + " you'll need to use Making Tax Digital for Income Tax from 6 April 2027, because your 2025 to 2026 "
                    "income was over £30,000.",
    "unknown": "To work out your start date, we need your figures for 2024 to 2025.",
}
NO_SCRIPT = "Turn on JavaScript to use the checker, or read the dates above."
UNREADABLE = "We couldn't read one of the amounts. Please type it in pounds, for example 12000 or £12,000."   # 17u
PRINT_LINE = "Print this guide, or download our free one-page year at a glance."
ABOUT = ("About this guide and checker", [
    "This guide and checker give general information about Making Tax Digital for Income Tax, based on HMRC's guidance "
    "on GOV.UK as it stood on the date this page was last reviewed. They aren't tax, legal or financial advice, and "
    "they don't take account of your own circumstances.",
    "The checker works only from the figures you type in and doesn't cover every situation. Only HMRC can decide "
    "whether you need to use Making Tax Digital or whether you're exempt.",
    "Rules, thresholds and dates can change. Before you act, or decide not to, check GOV.UK, or speak to HMRC, an "
    "accountant or a tax adviser.",
    "Brew & Paper isn't connected to HMRC or the government, and isn't endorsed by them.",
    "We take care to keep this page accurate and up to date, but we can't accept responsibility for decisions made only "
    "on the strength of it. Nothing here limits any liability that can't be limited by law.",
    "Spotted something out of date? Message us through our Etsy shop and we'll check it against GOV.UK and put it "
    "right."])
PENSIONS_ABOUT = ("About this guide", [
    "This guide gives general information about how pensions will count towards inheritance tax from April 2027, based "
    "on the government's published guidance as it stood on the date this page was last reviewed. It isn't tax, legal "
    "or financial advice, and it doesn't take account of your own circumstances.",
    "The details may still change before April 2027. For your own situation, speak to a regulated financial adviser or "
    "a solicitor.",
    "Brew & Paper isn't connected to HMRC or the government, and isn't endorsed by them.",
    "We take care to keep this page accurate and up to date, but we can't accept responsibility for decisions made only "
    "on the strength of it. Nothing here limits any liability that can't be limited by law.",
    "Spotted something out of date? Message us through our Etsy shop and we'll check it and put it right."])
# 17v: the two new guides' notices, in 17t's pattern
MONEY_FOUND_ABOUT = ("About this guide", [
    "This guide gives general information about keeping track of your money and what families can do after a death. It "
    "isn't legal or financial advice.",
    "The services named here are run by others. Brew & Paper isn't connected to them.",
    "We take care to keep this page accurate and up to date, but we can't accept responsibility for decisions made only "
    "on the strength of it. Nothing here limits any liability that can't be limited by law.",
    "Spotted something out of date? Message us through our Etsy shop and we'll check it and put it right."])
PENSION_TAX_ABOUT = ("About this guide", [
    "This guide gives general information about income tax on the State Pension, based on government guidance as it "
    "stood on the date this page was last reviewed. It isn't tax or financial advice, and it doesn't take account of "
    "your own circumstances.",
    "The Pension Tax Allowance and the new savings rates still have to pass through Parliament, and the figures can "
    "change. Scottish income tax rates are different, so if you live in Scotland, check how this applies to you. Before "
    "you act, check GOV.UK, or speak to HMRC or an accountant.",
    "Brew & Paper isn't connected to HMRC or the government, and isn't endorsed by them.",
    "We take care to keep this page accurate and up to date, but we can't accept responsibility for decisions made only "
    "on the strength of it. Nothing here limits any liability that can't be limited by law.",
    "Spotted something out of date? Message us through our Etsy shop and we'll check it against GOV.UK and put it "
    "right."])
# 17t's 92-day warning: the MTD guide, and (17v) the State Pension tax guide
WATCHED = {"/making-tax-digital/": CONTENT, "/state-pension-tax-2027/": ROOT / "content" / "guides" / "state-pension-tax-2027.json"}
DEBT_LINES = ["We take care to keep this calculator accurate, but we can't accept responsibility for decisions made only "
              "on the strength of it. Nothing here limits any liability that can't be limited by law.",
              "For free, impartial help with debt, MoneyHelper is backed by the government: "
              "https://www.moneyhelper.org.uk"]
ETSY = "https://brewandpaper.etsy.com"
# 17t: never anywhere, in any case
BANNED = ("HMRC approved", "HMRC-approved", "HMRC recognised", "HMRC recognized", "HMRC-recognised", "MTD compliant",
          "MTD-compliant", "endorsed by HMRC")
STALE_DAYS = 92
# HQ's cases: (answer, the three years' two amounts, the result's key)
CASES = [
    ("yes", [("£27,000", "25 000"), ("", ""), ("", "")], "2026"),         # HMRC's example: £52,000
    ("yes", [("30000", ""), ("", "30000.01"), ("", "")], "2027"),         # a penny over
    ("yes", [("", ""), ("10000", "12000"), ("", "")], "unknown"),         # the oldest year is needed first
]


def node() -> str | None:
    return shutil.which("node")


def long_date(iso: str) -> str:
    return build.long_date(iso)


def stale(reviewed: str, today: date, days: int = STALE_DAYS, path: str = PATH) -> str | None:
    """17t: a warning, not a failure, once a page's reviewed date is more than `days` old."""
    age = (today - date.fromisoformat(reviewed)).days
    return f"{path} was last reviewed {age} days ago: check it against GOV.UK" if age > days else None


class Logic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not node():
            raise unittest.SkipTest("no Node on this computer, so the checker's own tests weren't run")

    def test_the_checkers_own_tests_pass_under_node(self):
        run = subprocess.run([node(), "--test", str(NODE_TESTS)], capture_output=True, text=True, encoding="utf-8",
                             cwd=ROOT, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertRegex(run.stdout, r"\bfail 0\b")
        self.assertRegex(run.stdout, r"\bpass ([7-9]|\d\d+)\b", "17s: seven cases or more")


class Markup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.page = Page(cls.raw[MTD_PAGE])
        cls.guide = json.loads(CONTENT.read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str, start: str) -> str:
        raw = self.raw[name]
        at = raw.index(start)
        return raw[at:raw.index("</section>", at)]

    def test_hqs_checker_words_are_on_the_page(self):
        text = self.page.visible
        reviewed = long_date(self.guide["reviewed"])
        self.assertEqual(reviewed, "13 December 2026")
        for words in (NOTICE, NOTE.format(reviewed=reviewed), EXECUTOR, NO_SCRIPT, "Print my result",
                      "Could you be exempt?", "What to do next", "Check where you stand"):
            self.assertIn(words, text, words)
        boxes = self.guide["sections"][1]["checker"]["exempt"]["boxes"]
        self.assertEqual(boxes[0]["line"], EXECUTOR)
        self.assertTrue(boxes[3]["line"].endswith(" " + DIGITAL_END), boxes[3]["line"])
        script = SCRIPT.read_text(encoding="utf-8")
        for key in ("2026", "2027", "2028"):        # 17t: every start date's result begins so
            found = re.search(rf'"{key}": "(.*?)" \+', script)
            self.assertTrue(found and found.group(1).startswith(LOOKS), key)

    def test_the_line_above_check_and_the_note_under_the_results(self):
        form = self.section(MTD_PAGE, '<section class="checker"')
        notice = form.index('<p class="checker-notice">')
        self.assertLess(notice, form.index('<p class="calc-go checker-go"'), "the notice is above the Check button")
        self.assertLess(form.index('class="calc-results checker-results"'), form.index('class="calc-note checker-note"'),
                        "the note is under the results")
        self.assertIn('aria-live="polite"', form)

    def test_the_form_is_hidden_until_its_script_runs_and_can_send_nothing(self):
        form = self.section(MTD_PAGE, '<section class="checker"')
        self.assertIn('<form class="calc checker-form" id="mtd-checker" novalidate hidden>', form)   # 17u: novalidate
        self.assertNotIn("pattern=", form, "17u: the script checks the amounts, never the browser")
        self.assertNotRegex(form, r'<form[^>]*\baction=', "nowhere to send it")
        for tag in re.findall(r"<input\b[^>]*>", form):
            if 'type="text"' in tag:
                self.assertNotIn(" name=", tag, "a typed amount has no name, so it can't be sent")
                self.assertIn('inputmode="decimal"', tag)
                self.assertIn('autocomplete="off"', tag)
                self.assertRegex(tag, r'id="(mtd-\d-[a-z_]+)"')
                self.assertIn(f'<label for="{re.search(r"id=\"([^\"]+)\"", tag).group(1)}">', form, "labelled")
        self.assertEqual(form.count('type="text"'), 6, "two boxes for each of three years")
        self.assertEqual(form.count('type="checkbox"'), 4)
        self.assertEqual(form.count('type="radio"'), 2)
        self.assertIn("form-action 'none'", self.raw[MTD_PAGE])

    def test_the_script_saves_and_sends_nothing(self):
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", SCRIPT.read_text(encoding="utf-8"), flags=re.S)
        for word in ("fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "localStorage",
                     "sessionStorage", "indexedDB", "cookie", "import(", "importScripts", "http", "innerHTML",
                     "eval(", "Function(", "postMessage", "navigator"):
            self.assertNotIn(word, code, word)
        self.assertLess(len(SCRIPT.read_bytes()), 16_000, "a small script")

    def test_the_print_line_and_no_product_block(self):
        raw = self.raw[MTD_PAGE]
        link = f'<a href="{gw.PATH}">free one-page year at a glance</a>'
        self.assertEqual(raw.count(f'<p class="print-line">Print this guide, or download our {link}.</p>'), 2,
                         "under the byline and in the routine's box")
        self.assertIn(PRINT_LINE, re.sub(r" ([.,])", r"\1", self.page.visible))
        for absent in ("Short of time?", "How Brew & Paper can help", "Print the free checklist"):
            self.assertNotIn(absent, self.page.visible, absent)
        self.assertNotIn("help", self.guide)

    def test_the_guide_is_listed_everywhere_the_others_are(self):
        url = "https://brewandpaper.co.uk" + PATH
        self.assertIn(f"<loc>{url}</loc>", (self.out / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertIn(f"]({url})", (self.out / "llms.txt").read_text(encoding="utf-8"))
        self.assertIn(f'href="{PATH}"', self.raw["index.html"], "on the home page's list of guides")
        related = self.section(MTD_PAGE, '<section class="related"')
        self.assertEqual(re.findall(r'href="(/[^"]*)"', related), ["/money/", "/first-budget/"])
        self.assertEqual(self.guide["published"], "2026-12-13")
        self.assertEqual(self.guide["reviewed"], "2026-12-13")

    def test_the_sources_include_ready_steady_file(self):
        sources = self.section(MTD_PAGE, '<section class="sources"')
        self.assertIn("https://www.gov.uk/government/publications/edition-3-ready-steady-file/edition-3-ready-steady-file",
                      sources)
        self.assertEqual(sources.count("<li>"), 8)
        for href in re.findall(r'href="([^"]+)"', sources):
            self.assertTrue(href.startswith("https://www.gov.uk/"), href)

    def test_about_this_guide_sits_directly_above_the_guidance_line(self):
        for name, (heading, paras) in ((MTD_PAGE, ABOUT), (PENSIONS_PAGE, PENSIONS_ABOUT),
                                       (MONEY_FOUND_PAGE, MONEY_FOUND_ABOUT), (PENSION_TAX_PAGE, PENSION_TAX_ABOUT)):
            raw = self.raw[name]
            notice = re.search(r'<section class="notice" id="about-this-guide">\n<h2 class="notice-heading">(.*?)</h2>\n'
                               r'(.*?)</section>\n<p class="guidance">', raw, re.S)
            self.assertTrue(notice, f"{name}: directly above the guidance line")
            self.assertEqual(notice.group(1), heading, name)
            said = [Page(p).visible.strip() for p in re.findall(r"<p>(.*?)</p>", notice.group(2), re.S)]
            self.assertEqual(said, paras, name)
            self.assertIn(f'<a href="{ETSY}" rel="noopener">our Etsy shop</a>', notice.group(2), name)
            self.assertEqual(raw.count('id="about-this-guide"'), 1, name)
        for name in GUIDES:
            if name not in (MTD_PAGE, PENSIONS_PAGE, MONEY_FOUND_PAGE, PENSION_TAX_PAGE):
                self.assertNotIn('class="notice"', self.raw[name], f"{name}: only the pages 17t and 17v name")
            self.assertIn(f'<p class="guidance">{build.GUIDANCE}</p>', self.raw[name], name)
        self.assertEqual(build.GUIDANCE, "This is general guidance, not financial, legal, tax or medical advice.")

    def test_the_debt_calculators_note_has_its_two_new_lines(self):
        form = self.section(DEBT_PAGE, '<section class="calculator"')
        notes = [Page(n).visible.strip() for n in re.findall(r'<p class="calc-note">(.*?)</p>', form, re.S)]
        self.assertEqual(notes[2:], DEBT_LINES, "17w: after the note and its US line")
        self.assertIn('<a href="https://www.moneyhelper.org.uk" rel="noopener">MoneyHelper is backed by the government: '
                      'https://www.moneyhelper.org.uk</a>', form, "17z: the link says where it goes")


class Guards(unittest.TestCase):
    """17t: what must never be said or shown, and the dates that must always be."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def texts(self):
        """Every text file the site serves, and the content and templates it's built from."""
        for folder in (self.out, ROOT / "content", ROOT / "templates"):
            for path in folder.rglob("*"):
                if path.is_file() and path.suffix in (".html", ".json", ".txt", ".xml", ".js", ".css", ".md", ".svg"):
                    yield path, path.read_text(encoding="utf-8")

    def test_no_banned_phrase_anywhere(self):
        """17t: the built pages and what they're built from; 17u: and the printable's full text, with no exception."""
        found = []
        for path, text in self.texts():
            low = text.lower()
            found += [f"{path.name}: {phrase}" for phrase in BANNED if phrase.lower() in low]
        self.assertEqual(found, [])
        printable = " ".join(str(v) for v in gw.words().values()).lower()
        self.assertEqual([p for p in BANNED if p.lower() in printable], [])
        for tool in gw.TOOLS:                         # the words and the tool that draws them
            low = tool.read_text(encoding="utf-8").lower()
            self.assertEqual([p for p in BANNED if p.lower() in low], [], tool.name)

    def test_no_picture_named_after_hmrc_or_the_crown(self):
        for folder in (self.out, ROOT / "assets"):
            for path in folder.rglob("*"):
                self.assertNotRegex(path.name.lower(), r"hmrc|crown", path)

    def test_the_notices_print_with_the_guide(self):
        css = (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
        hidden = " ".join(re.findall(r"@media print \{(.*?)\n\}", css, re.S))
        for selector in (".notice", ".checker-notice", ".checker-note", ".guidance"):
            self.assertNotRegex(hidden, rf"(?<![\w-]){re.escape(selector)}(?![\w-])[^{{}}]*\{{\s*display: none",
                                f"{selector} is printed")

    def test_every_guide_shows_last_reviewed_and_every_source_a_checked_date(self):
        missing = []
        for name in GUIDES:
            raw = (self.out / name).read_text(encoding="utf-8")
            if "Last reviewed:" not in Page(raw).visible:
                missing.append(f"{name}: Last reviewed")
            sources = raw[raw.index('<section class="sources"'):]
            sources = sources[:sources.index("</section>")]
            for item in re.findall(r"<li>(.*?)</li>", sources, re.S):
                if not re.search(r", checked (\d{1,2} [A-Z][a-z]+ \d{4}|[A-Z][a-z]+ \d{1,2}, \d{4})", Page(item).visible):
                    missing.append(f"{name}: {Page(item).visible[:60]}")
        self.assertEqual(missing, [])

    def test_a_stale_mtd_page_warns_but_never_fails(self):
        reviewed = json.loads(CONTENT.read_text(encoding="utf-8"))["reviewed"]
        self.assertIsNone(stale("2026-12-13", date(2027, 3, 15)), "92 days is still fresh")
        self.assertIn("93 days ago", stale("2026-12-13", date(2027, 3, 16)))
        self.assertEqual(reviewed, json.loads(CONTENT.read_text(encoding="utf-8"))["reviewed"])
        for path, content in WATCHED.items():         # 17v: and the State Pension tax guide
            message = stale(json.loads(content.read_text(encoding="utf-8"))["reviewed"], date.today(), path=path)
            if message:
                warnings.warn(message, stacklevel=1)
                print(f"\nWARNING (17t): {message}", file=sys.stderr)


class Printable(unittest.TestCase):
    """The free year at a glance: one A4 page, HQ's words, the table at 11 pt or larger, made from the words as they
    are now, fillable, with no links and nothing that runs."""

    def setUp(self):
        self.pdf = (ROOT / gw.PATH.lstrip("/")).read_bytes()

    def test_hqs_words(self):
        self.assertEqual(gw.TITLE, "Making Tax Digital: your first year at a glance")
        self.assertEqual(gw.INTRO, "For sole traders and landlords joining on 6 April 2027 (2027 to 2028 tax year)")
        self.assertEqual(gw.HEADINGS, ("Quarter", "Covers", "Send your update by", "Sent on"))
        self.assertEqual(gw.ROWS, (("1", "6 April to 5 July 2027", "7 August 2027"),
                                   ("2", "6 July to 5 October 2027", "7 November 2027"),
                                   ("3", "6 October 2027 to 5 January 2028", "7 February 2028"),
                                   ("4", "6 January to 5 April 2028", "7 May 2028")))
        self.assertEqual(gw.TICK, "Tax return for 2027 to 2028 sent, and any tax paid, by 31 January 2029")
        self.assertEqual(gw.GENTLER[0], "Your first year is gentler")
        guide = json.loads(CONTENT.read_text(encoding="utf-8"))
        self.assertEqual(list(gw.CATCH_UP[1]), guide["ritual"]["steps"], "the guide's four routine steps")
        self.assertEqual(gw.FOOTER, "Guidance only, not tax advice. Not connected to HMRC or endorsed by it. Check the "
                                    "latest on GOV.UK. · brewandpaper.co.uk")      # 17u

    def test_one_a4_page_made_from_these_words(self):
        self.assertTrue(self.pdf.startswith(b"%PDF-"))
        self.assertEqual(re.findall(rb"/MediaBox \[ ([\d. ]+) \]", self.pdf), [b"0 0 595.2756 841.8898"])
        self.assertEqual(len(re.findall(rb"/Type /Page\b(?!s)", self.pdf)), 1)
        self.assertEqual(re.findall(rb"/Keywords \(making tax digital ([0-9a-f]{16})\)", self.pdf),
                         [gw.fingerprint().encode()], "python tools/make_mtd_glance.py --brand <brand>")
        self.assertLess(len(self.pdf), 120_000)

    def test_the_table_is_11_pt_or_larger(self):
        tool = (ROOT / "tools" / "make_mtd_glance.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(int(re.search(r"^TABLE_SIZE, ROW_H = (\d+)", tool, re.M).group(1)), 11)

    def test_fillable_with_no_links_and_nothing_that_runs(self):
        self.assertEqual(len(re.findall(rb"/FT /Tx", self.pdf)), 4, "a Sent on line for each quarter")
        self.assertEqual(len(re.findall(rb"/FT /Btn", self.pdf)), 1, "the tax return's tick box")
        self.assertNotRegex(self.pdf, rb"/URI|/(JavaScript|JS|OpenAction|Launch|SubmitForm|ImportData)\b")
        self.assertNotRegex(self.pdf, rb"/Tabs\b", "stored order is reading order")

    def test_the_site_serves_it(self):
        out = Path(tempfile.mkdtemp())
        try:
            built = build_into(out) / gw.PATH.lstrip("/")
            self.assertEqual(built.read_bytes(), self.pdf)
        finally:
            shutil.rmtree(out, ignore_errors=True)


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the checker wasn't used")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)
        cls.reviewed = long_date(json.loads(CONTENT.read_text(encoding="utf-8"))["reviewed"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def wait(self, ms: int = 100) -> None:
        self.browser.js(f"new Promise(r => setTimeout(r, {ms})).then(() => true)")

    def answer(self, value: str) -> None:
        self.browser.js(f"document.querySelector('input[name=mtd-income][value={value}]').click()")

    def fill(self, years: list[tuple]) -> None:
        self.browser.js(f"""(() => {{
            const years = {json.dumps(years)};
            document.querySelectorAll('.checker-year').forEach((f, n) => f.querySelectorAll('input')
                .forEach((i, k) => {{ i.value = years[n][k]; }}));
            return true; }})()""")

    def check(self) -> list[str]:
        self.browser.js("document.querySelector('.checker-go button').click()")
        return self.browser.js("[...document.querySelectorAll('.checker-results p')].map(p => p.textContent)")

    def shown(self, selector: str) -> bool:
        return self.browser.js(f"document.querySelector({selector!r}).getClientRects().length > 0")

    def test_hqs_cases_by_hand_and_nothing_is_fetched_stored_or_sent(self):
        self.browser.open(PATH, width=1280)
        self.assertTrue(self.shown("#mtd-checker"), "the script shows the form")
        self.assertFalse(self.shown(".checker-years"), "the years wait for Yes")
        before = self.browser.fetched()
        for answer, years, key in CASES:
            self.answer(answer)
            self.fill(years)
            self.assertEqual(self.check(), [RESULTS[key]], key)
            self.assertEqual(self.shown(".checker-after"), key != "unknown", f"{key}: What to do next")
            self.assertTrue(self.shown(".checker-print-action button"), key)
        self.assertEqual(self.browser.js("document.querySelector('.checker-results').getAttribute('aria-live')"),
                         "polite")
        self.wait(300)
        self.assertEqual(self.browser.fetched(), before, "checking asks the site for nothing")
        self.assertEqual(self.browser.js("[document.cookie, localStorage.length, sessionStorage.length]"), ["", 0, 0])
        self.assertTrue(self.browser.js("location.href").endswith(PATH), "and the page stays where it is")

    def test_no_hides_the_years_and_says_so(self):
        self.browser.open(PATH, width=1280)
        self.answer("no")
        said = self.browser.js("[...document.querySelectorAll('.checker-results p')].map(p => p.textContent)")
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith("Making Tax Digital for Income Tax doesn't apply to you."), said)
        self.assertFalse(self.shown(".checker-years"))
        self.assertFalse(self.shown(".checker-go"))
        self.assertFalse(self.shown(".checker-after"), "nothing to do next")

    def test_each_exemption_box_shows_its_own_line(self):
        self.browser.open(PATH, width=1280)
        self.answer("yes")
        self.fill(CASES[0][1])
        self.check()
        lines = self.browser.js("[...document.querySelectorAll('.checker-exempt-line')].map(l => l.hidden)")
        self.assertEqual(lines, [True] * 4)
        self.browser.js("document.querySelectorAll('.checker-exempt input')[0].click()")
        self.assertEqual(self.browser.js("[...document.querySelectorAll('.checker-exempt-line')].map(l => l.hidden)"),
                         [False, True, True, True])
        self.assertEqual(self.browser.js("document.getElementById('mtd-exempt-1').textContent"), EXECUTOR)
        self.browser.js("document.querySelectorAll('.checker-exempt input')[0].click()")
        self.assertTrue(self.browser.js("document.getElementById('mtd-exempt-1').hidden"), "and hides it again")

    def test_an_amount_it_cant_read_gets_hqs_line_the_focus_and_aria_invalid(self):
        """17u: "12k" or "about 20,000" says so in the live region, with the focus on that box, marked invalid, and
        never the browser's own message (the form is novalidate, the boxes have no pattern)."""
        self.browser.open(PATH, width=1280)
        self.assertTrue(self.browser.js("document.getElementById('mtd-checker').noValidate"))
        self.assertEqual(self.browser.js("[...document.querySelectorAll('.checker-year input')].map(i => "
                                         "[i.inputMode, i.pattern, i.checkValidity()])"), [["decimal", "", True]] * 6)
        self.answer("yes")
        for bad, box in (("12k", "mtd-1-self_employment"), ("about 20,000", "mtd-2-property")):
            years = [("10000", "5000"), ("", ""), ("", "")]
            n, k = int(box[4]) - 1, 0 if box.endswith("employment") else 1
            years[n] = tuple(bad if i == k else years[n][i] for i in range(2))
            self.fill(years)
            self.assertEqual(self.check(), [UNREADABLE], bad)
            self.assertEqual(self.browser.js("document.activeElement.id"), box, f"{bad}: the focus is on the box")
            self.assertEqual(self.browser.js(f"document.getElementById('{box}').getAttribute('aria-invalid')"), "true")
            self.assertEqual(self.browser.js("document.querySelectorAll('[aria-invalid]').length"), 1)
            self.assertFalse(self.shown(".checker-after"))
        self.fill([("£12,000", "£40,000"), ("", ""), ("", "")])
        self.assertEqual(self.check(), [RESULTS["2026"]], "£12,000 still works")
        self.assertEqual(self.browser.js("document.querySelectorAll('[aria-invalid]').length"), 0, "and the mark goes")
        self.fill([("", ""), ("£12,000", ""), ("", "")])
        self.assertEqual(self.check(), [RESULTS["unknown"]], "a blank box still counts as unknown")

    def test_it_works_from_the_keyboard(self):
        self.browser.open(PATH, width=1280)
        self.browser.js("document.querySelector('input[name=mtd-income][value=yes]').focus()")
        self.key(" ", "Space", 32)
        self.wait()
        self.assertTrue(self.shown(".checker-years"), "Space picks Yes")
        self.fill(CASES[0][1])
        self.browser.js("document.getElementById('mtd-1-property').focus()")
        self.key("Enter", "Enter", 13, "\r")
        self.wait()
        self.assertEqual(self.browser.js("[...document.querySelectorAll('.checker-results p')].map(p => p.textContent)"),
                         [RESULTS["2026"]], "Enter in a box checks")
        order = self.browser.js("""[...document.querySelectorAll('#mtd-checker input, #mtd-checker button')]
            .filter(e => e.getClientRects().length).map(e => [e.tabIndex, e.disabled])""")
        self.assertTrue(order and all(t == [0, False] for t in order), order)

    def key(self, key: str, code: str, number: int, text: str | None = None) -> None:
        for kind in ("keyDown", "keyUp"):
            extra = {"text": text or key} if kind == "keyDown" else {}
            self.browser.ws.call("Input.dispatchKeyEvent", type=kind, key=key, code=code, windowsVirtualKeyCode=number,
                                 nativeVirtualKeyCode=number, **extra)

    def test_a_360_px_phone(self):
        self.browser.open(PATH, width=360, height=780, scale=2, phone=True)
        self.answer("yes")
        self.fill(CASES[0][1])
        self.assertEqual(self.check(), [RESULTS["2026"]])
        found = self.browser.js("""(() => {
            const form = document.getElementById('mtd-checker');
            const box = e => e.getBoundingClientRect();
            const targets = [...form.querySelectorAll('input[type=text], button, label.checker-choice, .checker-boxes label')]
                .filter(e => e.getClientRects().length);
            return [document.documentElement.scrollWidth, Math.ceil(box(form).right),
                    Math.min(...targets.map(e => box(e).height)), targets.length]; })()""")
        width, right, shortest, count = found
        self.assertEqual(width, 360, "nothing scrolls sideways")
        self.assertLessEqual(right, 360 - 16)
        self.assertGreaterEqual(shortest, 44, "every box, button and choice is 44 px tall or more")
        self.assertGreaterEqual(count, 6 + 2 + 2 + 4)

    def test_without_javascript_it_says_to_turn_it_on(self):
        self.browser.ws.call("Emulation.setScriptExecutionDisabled", value=True)
        try:
            self.browser.open(PATH, width=1280)
            shown = self.browser.js("""[getComputedStyle(document.querySelector('.calc-no-script')).display,
                document.querySelector('.calc-no-script').textContent,
                document.getElementById('mtd-checker').getClientRects().length]""")
        finally:
            self.browser.ws.call("Emulation.setScriptExecutionDisabled", value=False)
        self.assertEqual(shown, ["block", NO_SCRIPT, 0])

    def test_the_guide_prints_with_its_notices_and_without_the_form(self):
        self.browser.open(PATH, width=794, height=1123, print_media=True)
        try:
            for selector in (".checker-notice", ".checker-note", "#about-this-guide", ".guidance"):
                self.assertTrue(self.shown(selector), f"{selector} prints")
            for selector in (".checker-question", ".checker-years", ".print-line"):
                self.assertFalse(self.shown(selector), f"{selector} stays on the screen")
        finally:
            self.browser.ws.call("Emulation.setEmulatedMedia", media="")

    def test_print_my_result_prints_the_result_its_notes_the_date_and_the_address(self):
        self.browser.open(PATH, width=1280)
        self.browser.js("window.print = () => { window.__printed = true; }")
        self.answer("yes")
        self.fill(CASES[0][1])
        self.check()
        self.browser.js("document.querySelectorAll('.checker-exempt input')[3].click()")
        self.browser.js("document.querySelector('.checker-print-action button').click()")
        self.assertTrue(self.browser.js("window.__printed === true"))
        sheet = self.browser.js("[...document.querySelectorAll('#checker-print p')].map(p => p.textContent)")
        origin = self.browser.js("location.origin + location.pathname")
        today = self.browser.js("""(() => { const d = new Date(); return d.getDate() + ' ' + ['January', 'February',
            'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November',
            'December'][d.getMonth()] + ' ' + d.getFullYear(); })()""")
        self.assertEqual(sheet[1], f"{today} · {origin}", "the date and the address")
        for words in (RESULTS["2026"], NOTICE, NOTE.format(reviewed=self.reviewed), ABOUT[0], ABOUT[1][3],
                      "Self-employment income, before expenses (£): £27,000"):
            self.assertIn(words, sheet, words)
        self.assertTrue(any(line.endswith(DIGITAL_END) for line in sheet), "the ticked exemption's line")
        self.browser.ws.call("Emulation.setEmulatedMedia", media="print")
        try:
            self.assertTrue(self.shown("#checker-print"))
            for selector in ("h1", ".site-header", "#mtd-checker", ".answer", ".site-footer"):
                self.assertFalse(self.shown(selector), f"{selector}: only the result prints")
        finally:
            self.browser.ws.call("Emulation.setEmulatedMedia", media="")
        self.browser.js("window.dispatchEvent(new Event('afterprint'))")
        self.assertFalse(self.browser.js("document.body.classList.contains('printing-checker')"))

    def test_the_pages_policy_blocks_nothing_it_needs(self):
        watch = self.browser.ws.call("Page.addScriptToEvaluateOnNewDocument", source=(
            "window.__blocked = []; document.addEventListener('securitypolicyviolation', "
            "e => window.__blocked.push(e.violatedDirective + ' ' + e.blockedURI));"))
        try:
            self.browser.open(PATH, width=1280)
            self.browser.read_to_the_bottom()
            self.answer("yes")
            self.fill(CASES[0][1])
            self.assertEqual(self.check(), [RESULTS["2026"]])
            self.assertEqual(self.browser.js("window.__blocked"), [])
        finally:
            self.browser.ws.call("Page.removeScriptToEvaluateOnNewDocument", identifier=watch["identifier"])


if __name__ == "__main__":
    unittest.main()
