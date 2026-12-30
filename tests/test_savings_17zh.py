"""Tests for prompt 17zh: the chart pages' one line to the Savings Challenge Tracker, the savings guide's small challenges,
the printed checklists' addresses and five new questions. Standard library only:

    python -m unittest discover -s tests -v

- `Sums` works out HQ's figures from the calendar, without build.py or tools/chart_words.py.
- `Pages` reads what the build makes, and builds copies with another price and with the line taken out.
- 17zj made the line a small strip, with a picture of the tracker and a button: `strip`, and test_habit_17zj.py.
- `InTheBrowser` looks at the changed pages in a headless browser, on two phones and a desktop.

The question on share certificates links Equiniti's document where it is now: HQ's first address had gone.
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
from test_site import (CHART_PAGE, DEBT_PAGE, EW_PAGE, HABIT_PAGE, HUNDRED_PAGE, LINKS_17ZH, ONE_P_PAGE, PAGES,  # noqa: E402
                       SAVINGS_PAGE, Page, build_into)
from tools import checklist_words  # noqa: E402

MOVING_PAGE = "moving-in-later-life/index.html"
REGISTER_PAGE = "what-exists-register/index.html"
TRACKER = "https://brewandpaper.etsy.com/listing/4611107664"
CHARTS = {ONE_P_PAGE: "1p-savings-challenge", CHART_PAGE: "52-week-savings-challenge", HUNDRED_PAGE: "100-day-savings-challenge"}
SMALL = [("Fiver Friday:", "move £5 to savings every Friday. 2027 has 53 Fridays, so it comes to £265."),
         ("£1 a day until Christmas:", "start on 1 January, stop on Christmas Eve, and you'll have £358."),
         ("No-spend days:", "pick a day or two a week when you only buy essentials, and move what you'd have spent."),
         ("Sealed pot:", "drop your change into a pot you can't open, and don't count it until the date you've picked.")]
# page: [(the question before it, or None for first; the question; its paragraphs)]
QUESTIONS = {
    DEBT_PAGE: [
        ("A debt collector has written about a debt I don't recognise. Where can I get free help?",
         "A debt collector says they'll visit my home. Where can I get free help?",
         ["Call National Debtline or talk to StepChange. Both are free. In England and Wales, a debt collector can ask you to "
          "pay, but has no right to come in or take anything, and you don't have to speak to them.",
          "A bailiff, also called an enforcement agent, is different and has more powers. If the letter says either of those, "
          "or mentions a court, get advice straight away."]),
        ("A debt collector says they'll visit my home. Where can I get free help?", "What's a payment a day challenge?",
         ["You pay a little extra off a debt every day, on top of your minimum payments. £1 a day comes to £365 in a year. "
          "First check that your lender takes small extra payments and doesn't charge for them, and never miss a minimum "
          "payment to do it."])],
    MOVING_PAGE: [
        ("When should we start planning a move?", "What costs should we check before a parent buys a retirement flat?",
         ["Ask for these in writing before anyone pays a deposit: how much the service charge is, what it covers and whether "
          "it can go up; any ground rent (leases first granted on or after 1 April 2023 have none); any fee to pay when the "
          "flat is sold or let, often called an event fee or exit fee; and what has to be paid while the flat stands empty. "
          "The Leasehold Advisory Service explains each one. Ask a solicitor to go through the lease before your parent "
          "signs."])],
    REGISTER_PAGE: [
        ("Do I need a list like this if I've made a will?", "Should I write down where my share certificates are?",
         ["Yes. Write down the company, roughly how many shares, where the paper certificate is, and the name of the registrar "
          "on it. If a certificate is lost, the registrar usually asks for a letter of indemnity and may charge a fee, which "
          "takes your family time after a death. Don't write down the full shareholder reference number."])],
    EW_PAGE: [
        (None, "What should my parents sort out while they're still well?",
         ["Three things are much harder later: a will, lasting powers of attorney, which can only be made while someone still "
          "has mental capacity, and a list of what exists and where it's kept. Then talk about where they'd like to live, and "
          "what they'd want at the end. One sitting at a time is plenty."])],
}


def line(price: str) -> str:
    """17zj: the same words, in a strip with the tracker's card picture, small, and a button."""
    return ('<div class="next-step strip">\n<img src="/assets/img/cards/savings-challenge-tracker.webp" alt="Three of the '
            'tracker&#x27;s savings challenges, partly filled in: 52-week, 100 envelopes and penny a day." width="280" '
            'height="210" loading="lazy" decoding="async">\n'
            '<p><strong>Want it added up for you?</strong> Our Savings Challenge Tracker is a spreadsheet for Excel and Google '
            f'Sheets. Log what you save, and the squares colour themselves in. {price} on Etsy.</p>\n'
            f'<p class="strip-action"><a class="button button-small" href="{TRACKER}" rel="noopener" '
            'aria-label="See it on Etsy: Savings Challenge Tracker">See it on Etsy</a></p>\n</div>\n')


def lines_on_paper(g: dict) -> list[str]:
    """Every line of a guide's lists and routine as its checklist prints it: links as their words."""
    lines = [i for s in g["sections"] if s.get("list") for i in checklist_words.paper_list(s)]
    r = g["ritual"]
    return [build.LINK.sub(r"\1", i) for i in [*lines, r["intro"], *r["steps"], r["after"]]]


def leads_nowhere(text: str) -> bool:
    """A sentence that sends the reader somewhere ("See ...", "find each one with ...") and gives no address."""
    return any(re.match(r"See\b", s) or re.search(r"\bfind each one\b", s) for s in re.split(r"(?<=[.?!])\s+", text)
               if not re.search(r"\b[\w-]+\.(?:co\.)?(?:uk|com|org)/[\w-]", s) and not re.search(r"\bgov\.uk/[\w-]", s))


class Sums(unittest.TestCase):
    def test_fridays_christmas_eve_and_a_pound_a_day(self):
        year = [date(2027, 1, 1) + timedelta(days=n) for n in range(365)]
        self.assertEqual((year[0], year[-1]), (date(2027, 1, 1), date(2027, 12, 31)))
        fridays = sum(day.strftime("%A") == "Friday" for day in year)
        self.assertEqual((fridays, 5 * fridays), (53, 265))
        self.assertEqual(sum(day <= date(2027, 12, 24) for day in year), 358)
        self.assertEqual(sum(1 for _ in year), 365)


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.site = build.Site(ROOT)
        cls.price = json.loads((ROOT / "content/prices.json").read_text(encoding="utf-8"))["products"]["savings-challenge-tracker"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def built_with(self, change) -> dict:
        """The three chart pages from a copy of the site, after `change` has edited the copy's content."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "docs", "tests", "__pycache__"))
            change(root / "content")
            out = build.build(Path(tmp) / "out", root)
            return {p: (out / p).read_text(encoding="utf-8") for p in CHARTS}

    def section(self, name: str, ident: str) -> str:
        raw = self.raw[name]
        return raw[raw.index(f'id="{ident}"'):].split("</section>")[0]

    def test_the_line_is_once_on_each_chart_page_where_hq_put_it(self):
        want = line(self.price)
        for name, raw in self.raw.items():
            self.assertEqual(raw.count('class="next-step strip"'), 1 if name in CHARTS else 0, name)
            self.assertEqual(raw.count('class="next-step"'), 1 if name == HABIT_PAGE else 0, name)         # 17zj
        for name in (ONE_P_PAGE, CHART_PAGE):
            self.assertIn('so print your plan to keep it.</p>\n</form>\n</section>\n' + want
                          + '<h2 id="what-s-on-the-chart">', self.raw[name], name)
        self.assertRegex(self.raw[HUNDRED_PAGE], r'<p class="download-note">[^\n]+</p>\n' + re.escape(want)
                         + r'<p class="chart-picture">[^\n]+</p>\n<p>The chart is')                   # 17zk: its picture between

    def test_its_price_is_only_in_prices_json(self):
        for key in CHARTS.values():
            words = json.loads((ROOT / f"content/pages/{key}.json").read_text(encoding="utf-8"))["next_step"]
            self.assertIn("{price} on Etsy.", words)
            self.assertNotIn("£", words)

        def dearer(content: Path):
            path = content / "prices.json"
            prices = json.loads(path.read_text(encoding="utf-8"))
            prices["products"]["savings-challenge-tracker"] = "£7.77"
            path.write_text(json.dumps(prices, ensure_ascii=False), encoding="utf-8")
        for name, raw in self.built_with(dearer).items():
            self.assertEqual(raw.count(line("£7.77")), 1, name)
            self.assertNotIn(f"{self.price} on Etsy", raw, name)

    def test_without_the_key_the_line_goes_and_nothing_else_changes(self):
        def without(content: Path):
            for key in CHARTS.values():
                path = content / "pages" / f"{key}.json"
                page = json.loads(path.read_text(encoding="utf-8"))
                del page["next_step"]
                path.write_text(json.dumps(page, ensure_ascii=False), encoding="utf-8")
        for name, raw in self.built_with(without).items():
            self.assertEqual(raw, self.raw[name].replace(line(self.price), ""), name)

    def test_the_guides_line_under_its_table(self):
        self.assertTrue(self.section(SAVINGS_PAGE, "2027-savings-challenges-at-a-glance").endswith(
            f'</table>\n<p>Prefer a spreadsheet to a chart? Our <a href="{TRACKER}" rel="noopener">Savings Challenge Tracker</a> '
            'has six challenges in one file, and colours them in as you log what you save.</p>\n'))

    def test_the_small_challenges_in_hqs_words(self):
        box = self.section(SAVINGS_PAGE, "small-challenges-to-join-in-january")
        self.assertIn("<p>You don&#x27;t need a chart for these.</p>\n<ul", box)
        self.assertEqual([tuple(map(html.unescape, m)) for m in re.findall(r"<li><strong>([^<]+)</strong> ([^<]+)</li>", box)],
                         SMALL)

    def test_each_question_is_where_hq_put_it_and_the_same_in_the_faq_data(self):
        for name, questions in QUESTIONS.items():
            page = Page(self.raw[name])
            graph = [i for _, block in page.jsonld for i in json.loads(block)["@graph"]]
            marked = [[q["name"], q["acceptedAnswer"]["text"]] for i in graph if i["@type"] == "FAQPage"
                      for q in i["mainEntity"]]
            self.assertEqual(marked, page.faq, name)
            asked = [q for q, _ in page.faq]
            for before, q, paras in questions:
                self.assertEqual(asked[0 if before is None else asked.index(before) + 1], q, name)
                self.assertIn([q, " ".join(paras)], marked)
                self.assertEqual([n for n, raw in self.raw.items() if f"{build.esc(q)}</h3>" in raw], [name], q)
        self.assertEqual([q for q, _ in Page(self.raw[DEBT_PAGE]).faq][-2:],
                         ["What's a payment a day challenge?", "Does this work outside the UK?"])

    def test_every_new_link_is_a_source_checked_that_day(self):
        for name, links in LINKS_17ZH.items():
            for words, url in links:
                self.assertIn(f'<a href="{url}" rel="noopener">{words}</a>', self.section(name, "questions"), name)
                self.assertRegex(self.section(name, "sources"), re.escape(f'<li><a href="{url}" rel="noopener">')
                                 + r"[^<]+</a>, checked 28 December 2026</li>")

    def test_no_checklist_sends_the_reader_somewhere_without_an_address(self):
        for g in self.site.guides:
            if self.site.has_checklist(g):
                self.assertEqual([i for i in lines_on_paper(g) if leads_nowhere(i)], [], g["path"])
        for guide, bad in (("/savings-challenges/", "See every month's total."), ("/moving-in-later-life/", "council finder)")):
            g = next(g for g in self.site.guides if g["path"] == guide)
            before = [build.LINK.sub(r"\1", i) for s in g["sections"] for i in s.get("list", [])]
            self.assertEqual([i.endswith(bad) for i in before if leads_nowhere(i)], [True], "the test would have caught it")
            self.assertIn(bad.rstrip(".)"), html.unescape(Page(self.raw[guide.strip("/") + "/index.html"]).visible))
        self.assertIn("Every month's total is at brewandpaper.co.uk/52-week-savings-challenge.", " ".join(
            lines_on_paper(next(g for g in self.site.guides if g["path"] == "/savings-challenges/"))))

    def test_words_on_paper_that_arent_in_the_list_stop_the_build(self):
        with self.assertRaises(ValueError):
            checklist_words.paper_list({"h2": "A", "list": ["One."], "on_paper": {"Two": "2"}})

    def test_the_savings_checklist_is_still_one_page(self):
        pdf = (self.out / "assets/checklists/brew-and-paper_savings-challenges_checklist.pdf").read_bytes()
        self.assertEqual(len(re.findall(rb"/Type /Page\b(?!s)", pdf)), 1)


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

    def test_nothing_scrolls_sideways_and_no_word_is_cut_or_split(self):
        for name in (*CHARTS, SAVINGS_PAGE, DEBT_PAGE, MOVING_PAGE, REGISTER_PAGE, EW_PAGE):
            path = "/" + name.removesuffix("index.html")
            for width in (320, 390, 1280):
                self.browser.open(path, width=width, height=800, phone=width < 520)
                wide, out, split = self.browser.js(r"""(() => {
                    const range = document.createRange(), out = [], split = [];
                    for (const e of document.querySelectorAll('.next-step, .faq h3, .faq p, .bullets li, .glance th, .glance td, .glance p')) {
                        if (!e.checkVisibility()) continue;
                        range.selectNodeContents(e);
                        if (range.getBoundingClientRect().right > innerWidth) out.push(e.textContent);
                        const walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
                        for (let n; (n = walk.nextNode());) for (const m of n.data.matchAll(/[\p{L}\p{N}£.,']+/gu)) {
                            range.setStart(n, m.index); range.setEnd(n, m.index + m[0].length);
                            if (new Set([...range.getClientRects()].map(r => Math.round(r.top))).size > 1) split.push(m[0]);
                        }
                    }
                    return [document.documentElement.scrollWidth, out, split]; })()""")
                self.assertLessEqual(wide, width, f"{path} at {width}")
                self.assertEqual((out, split), ([], []), f"{path} at {width}")

    def test_the_strip_isnt_printed_with_the_plan(self):
        for name in (ONE_P_PAGE, CHART_PAGE):
            self.browser.open("/" + name.removesuffix("index.html"), width=1280)
            self.browser.js("window.print = () => {}; document.querySelector('.plan-go button').click()")
            self.browser.ws.call("Emulation.setEmulatedMedia", media="print")
            shown = self.browser.js("""[document.querySelector('.plan-print').getClientRects().length > 0,
                document.querySelector('.next-step').getClientRects().length > 0,
                document.querySelector('.plan-print').textContent.includes('Etsy')]""")
            self.browser.ws.call("Emulation.setEmulatedMedia", media="")
            self.assertEqual(shown, [True, False, False], name)


if __name__ == "__main__":
    unittest.main()
