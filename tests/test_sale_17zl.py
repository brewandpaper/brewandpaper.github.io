"""Tests for prompt 17zl: the January Sale's strip, and the Paycheck Budget's card. Standard library only:

    python -m unittest discover -s tests -v

`Strip` and `Card` read what the build makes. `InTheBrowser` measures the strip at 360, 768 and 1,280 px, sets the
page's clock to each side of the sale's end, and goes through the page with the Tab key alone.

On 1 February 2027 the strip comes out: delete content/sale.json and this file, and build. (`Card` can move to another
test file, or go: tests/test_site.py and tests/test_design.py hold the card too.)
"""

import html
import json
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
from test_site import ON_SALE, PAGES, PRO_PAGE, US_PAGE, Page, build_into  # noqa: E402

LINE = "January Sale. Half price on Etsy with the code BREWJAN50, until 31 January 2027."
SMALL = ("Type it in at the Etsy checkout. It doesn't work on professional licences or on editions with your own name and "
         "logo.")
SMALL_PHONE = "Type it in at checkout. Not on professional or own-name licences."          # 17zm: under 600 px
LLMS = ("January Sale: the code BREWJAN50 gives half price on Etsy until 31 January 2027. It doesn't apply to "
        "professional licences or own-name editions.")
LINK = "https://brewandpaper.etsy.com?coupon=BREWJAN50"
MOVING_PAGE = "moving-in-later-life/index.html"                 # 17zm: a guide for families, so it has the strip
NOT_ON = (PRO_PAGE,)                                            # HQ: the page for professionals
STRIP = re.compile(r'<aside class="sale".*?</aside>\n', re.S)
SELLS = ('<article class="card ', 'class="next-step strip"', '<p class="from">', '<p class="edition-price">')
# honest pricing (HQ): nowhere on the site. "Save £1" is what a savings challenge is, so that one is looked for only where
# we talk about our files: the strip and the cards
NEVER = re.compile(r"\bwas\s+[£$€]|\busually\s+[£$€]|\blast chance\b|(?<!no )(?<!any )(?<!a )\bhurry\b|\bcount\s?down\b|\blimited time\b|"
                   r"\bdon['’]t miss\b|\bending soon\b|\bwhile (?:stocks|it) lasts?\b|\bonly \d+ (?:left|days)\b|\bact now\b", re.I)
SAVE = re.compile(r"\bsav(?:e|ing)\s+(?:[£$€]|\d+\s?%)|\d\s?%\s+off", re.I)


def words(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split()).replace(" ,", ",")


class Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class Strip(Built):
    def test_on_every_page_that_sells_something_but_the_one_for_professionals(self):
        with_strip = [p for p in PAGES if 'class="sale"' in self.raw[p]]
        self.assertEqual(with_strip, list(ON_SALE))
        self.assertEqual(len(with_strip), 17)
        self.assertIn(MOVING_PAGE, with_strip)
        self.assertNotIn(PRO_PAGE, with_strip)
        selling = [p for p in PAGES if any(mark in self.raw[p] for mark in SELLS)]
        self.assertEqual(sorted(selling), sorted([*with_strip, *NOT_ON]))
        for name in ("index.html", "1p-savings-challenge/index.html", "52-week-savings-challenge/index.html",
                     "100-day-savings-challenge/index.html", "habit-tracker/index.html"):
            self.assertIn(name, with_strip, "the home page and the free charts' pages")
        for name in PAGES:
            if name not in with_strip:
                self.assertNotIn("BREWJAN50", self.raw[name], name)
                self.assertNotIn(build.SALE_JS, self.raw[name], name)

    def test_its_words_and_one_link_straight_under_the_header(self):
        for name in ON_SALE:
            raw = self.raw[name]
            strips = STRIP.findall(raw)
            self.assertEqual(len(strips), 1, name)
            self.assertIn("</header>\n" + strips[0] + '<main id="main">', raw, name)
            line, small, phone = re.findall(r"<p[^>]*>(.*?)</p>", strips[0], re.S)
            self.assertEqual(words(line), LINE + " See the shop", name)
            self.assertEqual(re.findall(r"<strong>(.*?)</strong>", line), ["January Sale.", "BREWJAN50"], name)
            # 17a: the US guide is in US spelling, so its one word is "licenses" there
            self.assertEqual(words(small), SMALL.replace("licences", "licenses") if name == US_PAGE else SMALL, name)
            self.assertEqual(words(phone), SMALL_PHONE.replace("licences", "licenses") if name == US_PAGE else SMALL_PHONE,
                             name)
            self.assertIn('<span class="nobr">own-name</span>', phone, name)
            self.assertEqual(re.findall(r'<a href="([^"]+)" rel="noopener">([^<]+)</a>', strips[0]),
                             [(LINK, "See the shop")], name)
            self.assertEqual(strips[0].count("<a "), 1, name)
            self.assertEqual(raw.count("BREWJAN50"), 2, f"{name}: in the words and the link, and nowhere else")
        self.assertEqual(len({s.replace("licenses", "licences") for p in ON_SALE for s in STRIP.findall(self.raw[p])}), 1,
                         "the same on each page")

    def test_a_screen_reader_reads_it_as_ordinary_text(self):
        for name in ON_SALE:
            strip = STRIP.search(self.raw[name]).group(0)
            self.assertNotRegex(strip, r"aria-hidden|aria-live|role=|hidden|tabindex|<button|<dialog|<img", name)

    def test_the_product_buttons_have_no_code(self):
        for name in PAGES:
            self.assertNotIn("coupon", STRIP.sub("", self.raw[name]), name)

    def test_honest_pricing(self):
        """No crossed-out price, no "was", no "save £", no countdown, no hurry; and the strip shows its end date and no
        price of its own, so every price on the site stays the one Etsy shows."""
        css = (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
        self.assertNotIn("line-through", css)
        for name in PAGES:
            raw = self.raw[name]
            self.assertNotRegex(raw, r"<(s|del|strike)[ >]|line-through", name)
            self.assertIsNone(NEVER.search(Page(raw).visible), name)
            for card in re.findall(r'<article class="card .*?</article>|<div class="next-step strip">.*?</div>', raw, re.S):
                self.assertIsNone(SAVE.search(words(card)), name)
        for name in ON_SALE:
            strip = words(STRIP.search(self.raw[name]).group(0))
            self.assertIn("until 31 January 2027", strip, name)
            self.assertNotRegex(strip, r"[£$€%]", name)
            self.assertIsNone(SAVE.search(strip), name)
        for phrase in ("was £9.98", "Hurry", "last chance", "count down"):
            self.assertRegex(phrase, NEVER, "the check itself works")
        self.assertRegex("Save £5", SAVE)

    def test_the_end_date_in_the_words_is_the_one_the_script_reads(self):
        sale = json.loads((ROOT / "content" / "sale.json").read_text(encoding="utf-8"))
        self.assertEqual(sale["until"], "2027-01-31")
        for name in ON_SALE:
            self.assertIn('data-until="2027-01-31"', self.raw[name], name)
            self.assertIn(f'<script src="{build.SALE_JS}" defer></script>', self.raw[name], name)

    def test_the_script_saves_sends_and_fetches_nothing(self):
        script = (ROOT / "assets" / "sale.js").read_text(encoding="utf-8")
        for word in ("cookie", "localStorage", "sessionStorage", "indexedDB", "fetch(", "XMLHttpRequest", "sendBeacon",
                     "http", "import", "eval", "setInterval", "setTimeout"):
            self.assertNotIn(word, script)
        self.assertLess(len(script.encode()), 1200)

    def test_the_line_in_llms_txt(self):
        llms = (self.out / "llms.txt").read_text(encoding="utf-8")
        self.assertIn(f"Every file is on our Etsy shop: https://brewandpaper.etsy.com\n\n{LLMS}\n\n", llms)
        self.assertEqual(llms.count("BREWJAN50"), 1)

    def test_each_page_it_is_on_is_dated_in_the_sitemap(self):
        """The strip changed the page, not the facts on it, so a guide's "Last reviewed" is left as it was."""
        sitemap = (self.out / "sitemap.xml").read_text(encoding="utf-8")
        dates = dict(re.findall(r"<loc>https://brewandpaper\.co\.uk(/[^<]*)</loc><lastmod>([^<]+)</lastmod>", sitemap))
        for name in ON_SALE:
            self.assertGreaterEqual(dates["/" + name.removesuffix("index.html")], "2027-01-01", name)           # 17zm
        self.assertEqual(dates["/for-professionals/"], "2026-12-29", "a page without it keeps its own date")

    def test_taking_the_file_out_takes_it_all_out(self):
        """What 1 February does: with no content/sale.json there's no strip, script, code or llms.txt line."""
        site = build.Site(ROOT)
        site.sale = None
        for page in (site.home(), site.chart_page("1p-savings-challenge"), site.llms(), site.sitemap()):
            for word in ("BREWJAN50", "January Sale", build.SALE_JS, 'class="sale"'):
                self.assertNotIn(word, page)


class Card(Built):
    def test_the_paycheck_budget_as_hq_gave_it(self):
        site = build.Site(ROOT)
        keys = list(site.products)
        self.assertEqual(keys[keys.index("money-kit") + 1], "paycheck-budget", "straight after the Money Kit")
        p = site.products["paycheck-budget"]
        self.assertEqual((p["family"], p["kicker"], p["colour"], p["guide"]),
                         ("money", "Paycheck budget · spreadsheet", "slate", ""))
        self.assertEqual(p["outcome"], "See which bills each paycheck covers and what's left, then give what's left a job.")
        self.assertEqual(p["format"], "Spreadsheet for Excel and Google Sheets · US wording, in dollars")
        self.assertEqual(site.prices["products"]["paycheck-budget"], "£4.99")
        card = next(c for c in re.findall(r'<article class="card .*?</article>', self.raw["index.html"], re.S)
                    if "<h3>Paycheck Budget</h3>" in c)
        self.assertEqual(re.findall(r'href="([^"]+)"', card), ["https://brewandpaper.etsy.com/listing/4651886662"])
        self.assertIn(">See it on Etsy</a>", card)
        self.assertNotRegex(words(card), r"(?i)\bUK\b|pay ?cheque|\bwages?\b", "its own US words, and not a UK product")


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the strip wasn't measured")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def open(self, path: str, width: int, **more) -> None:
        self.browser.open(path, width=width, height=800, phone=width < 520, scale=2 if width < 520 else 1, **more)

    def test_one_line_on_a_computer_and_no_more_than_three_on_a_phone(self):
        for path in ("/", "/1p-savings-challenge/", "/us/emergency-binder/", "/moving-in-later-life/"):
            for width, most in ((360, 3), (768, 1), (1280, 1)):
                self.open(path, width)
                found = self.browser.js("""(() => {
                    const s = document.querySelector('.sale'), h = document.querySelector('.site-header');
                    const shown = [...s.querySelectorAll('p')].filter(p => getComputedStyle(p).display !== 'none');
                    const lines = p => Math.round(p.getBoundingClientRect().height / parseFloat(getComputedStyle(p).lineHeight));
                    return {lines: shown.map(lines), small: shown.slice(1).map(p => p.textContent), position: getComputedStyle(s).position,
                            under: Math.abs(s.getBoundingClientRect().top - h.getBoundingClientRect().bottom),
                            sizes: shown.map(p => parseFloat(getComputedStyle(p).fontSize)),
                            over: document.documentElement.scrollWidth - innerWidth,
                            moving: s.getAnimations({subtree: true}).length}; })()""")
                where = f"{path} at {width} px"
                self.assertLessEqual(found["lines"][0], most, where)
                self.assertLessEqual(found["lines"][1], {360: 2, 768: 2, 1280: 1}[width], where)
                # 17zm: one small line shows, and so is read out: the shorter one on a phone, the long one from 600 px
                small = SMALL_PHONE if width < 600 else SMALL
                self.assertEqual(found["small"], [small.replace("licences", "licenses") if path.startswith("/us/") else small],
                                 where)
                self.assertEqual(found["position"], "static", f"{where}: it doesn't follow the reader")
                self.assertLess(found["under"], 1, where)
                self.assertGreaterEqual(min(found["sizes"]), 14, where)
                self.assertLessEqual(found["over"], 0, where)
                self.assertEqual(found["moving"], 0, where)

    def test_it_shows_until_the_end_of_31_january_and_never_after(self):
        """The page's clock is set before anything on it runs. Two of the three pages have a script of their own too."""
        cases = (("2026-12-31T12:00:00Z", True), ("2027-01-31T00:00:00Z", True), ("2027-01-31T23:59:59Z", True),
                 ("2027-02-01T00:00:00Z", False), ("2027-02-01T09:00:00Z", False), ("2027-07-01T12:00:00Z", False))
        for when, shown in cases:
            ident = self.browser.ws.call("Page.addScriptToEvaluateOnNewDocument",
                                         source=f"Date.now = () => Date.parse('{when}');")["identifier"]
            try:
                for path in ("/", "/1p-savings-challenge/", "/debt-snowball-vs-avalanche/"):
                    self.open(path, 360)
                    where = f"{path} on {when}"
                    self.assertEqual(self.browser.js("document.querySelectorAll('.sale').length"), int(shown), where)
                    self.assertEqual("BREWJAN50" in self.browser.js("document.body.innerText"), shown, where)
                    self.assertEqual(self.browser.js("document.querySelector('.site-header').nextElementSibling.tagName"),
                                     "ASIDE" if shown else "MAIN", f"{where}: no gap is left")
            finally:
                self.browser.ws.call("Page.removeScriptToEvaluateOnNewDocument", identifier=ident)

    def test_it_stores_nothing(self):
        self.open("/", 360)
        self.assertEqual(self.browser.js("[document.cookie, localStorage.length, sessionStorage.length]"), ["", 0, 0])

    def test_it_isnt_printed(self):
        self.open("/1p-savings-challenge/", 768, print_media=True)
        self.assertEqual(self.browser.js("getComputedStyle(document.querySelector('.sale')).display"), "none")

    def test_with_the_keyboard_alone(self):
        """Tab from the top: the skip link, the header's five, then "See the shop", each with an outline you can see; and
        the new card's button is reached too."""
        for width in (360, 768, 1280):
            self.open("/", width)
            seen = []
            for _ in range(60):
                for kind in ("keyDown", "keyUp"):
                    self.browser.ws.call("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab",
                                         windowsVirtualKeyCode=9)
                seen.append(self.browser.js("""(() => { const e = document.activeElement, s = getComputedStyle(e);
                    return [e.getAttribute('aria-label') || e.textContent.trim(), e.getAttribute('href'),
                            s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2]; })()"""))
                if seen[-1][0] == "See it on Etsy: Paycheck Budget":
                    break
            self.assertEqual(seen[6], ["See the shop", LINK, True], width)
            self.assertEqual(seen[-1], ["See it on Etsy: Paycheck Budget",
                                        "https://brewandpaper.etsy.com/listing/4651886662", True], width)


if __name__ == "__main__":
    unittest.main()
