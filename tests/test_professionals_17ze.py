"""Tests for the page for professionals (prompt 17ze): it exists and is linked and listed, its four cards go to the right
listings at the prices in content/prices.json, its covers are the two made-up examples, and its own words make no claim.
Standard library only:

    python -m unittest tests/test_professionals_17ze.py -v
"""

import hashlib
import html
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_site import CELEBRANT, EW_PAGE, FUNERAL_PAGE, PAGES, PRO_PAGE, ROOT, Page, build_into  # noqa: E402
import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402

ADDRESS = "/for-professionals/"
LINE = ('Help people put their affairs in order for a living? See our <a href="/for-professionals/">editions for '
        'professionals</a>.')
SHOP = "https://brewandpaper.etsy.com"
EDITIONS = [  # name, price, listing: HQ's table, in its order
    ("Your name and logo, up to 25 households", "iahf-ew-own-name-25", "4637793292"),
    ("Your name and logo, up to 100 households", "iahf-ew-own-name-100", "4637796627"),
    ("Professional licence, up to 25 households", "iahf-ew-professional", "4619199848"),
    ("Later-Life Move Planner, professional licence, up to 25 households", "later-life-move-planner-professional",
     "4626957431")]
CARD = re.compile(r'<article class="edition card-\w+">\n<h3>(.*?)</h3>\n<p>(.*?)</p>\n<p class="edition-price">(.*?)</p>\n'
                  r'<p class="edition-action"><a class="button" href="([^"]+)" rel="noopener" aria-label="([^"]+)">'
                  r'See it on Etsy</a></p>\n</article>')
# the only practices the page may show, both made up. A public repo is no place for a list of real ones, so what's held is
# that the pictures are these files and the words are the content file's
MADE_UP = {"wide-logo": "Example Will Writers", "name-only": "Your Practice Name"}
COVER_FILES = {
    "name-only-2x.webp": "977f59efe000a8e3",
    "name-only-3x.webp": "279db07db219cf5b",
    "name-only.webp": "506c130ff67e3afd",
    "wide-logo-2x.webp": "471181509291ee19",
    "wide-logo-3x.webp": "c0f733dd70e8cd9a",
    "wide-logo.webp": "301c03dd8fedebfd",
}


class Professionals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.pages = {p: Page(text) for p, text in cls.raw.items()}
        raw = cls.raw[PRO_PAGE]
        cls.main = raw[raw.index('<main id="main">'):raw.index("</main>")]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_page_is_built_listed_and_in_every_menu_and_footer(self):
        self.assertIn(PRO_PAGE, PAGES)
        self.assertIn(f"<loc>https://brewandpaper.co.uk{ADDRESS}</loc>", (self.out / "sitemap.xml").read_text("utf-8"))
        self.assertIn(f"(https://brewandpaper.co.uk{ADDRESS})", (self.out / "llms.txt").read_text("utf-8"))
        for name, raw in self.raw.items():
            header, footer = raw[:raw.index('<main id="main">')], raw[raw.index('<footer class="site-footer">'):]
            self.assertRegex(header, r'Guides</a>\n<a href="/for-professionals/"[^>]*>For professionals</a>\n<a [^>]*>About<',
                             name)
            self.assertIn('<a href="/for-professionals/">For professionals</a>', footer, name)
        page = self.pages[PRO_PAGE]
        self.assertIn("<title>End of life planner for your clients | Brew &amp; Paper</title>", self.raw[PRO_PAGE])
        self.assertEqual(page.headings["h1"], ["A calm file to give your clients, with your name on the cover"])
        self.assertEqual(page.headings["h2"], ["Which one suits you?", "How your own edition is made",
                                               "What your clients get", "Questions and answers"])

    def test_the_four_cards_have_their_listings_and_the_prices_in_prices_json(self):
        prices = json.loads((ROOT / "content" / "prices.json").read_text(encoding="utf-8"))
        cards = CARD.findall(self.main)
        self.assertEqual(self.main.count("<article class=\"edition"), 4)
        self.assertEqual([(Page(name).visible, price, link, label) for name, _, price, link, label in cards],
                         [(name, prices["products"][key], f"{SHOP}/listing/{listing}", f"See it on Etsy: {name}")
                          for name, key, listing in EDITIONS])
        self.assertEqual([prices["products"][key] for _, key, _ in EDITIONS], ["£49.99", "£99.98", "£29.99", "£19.99"])
        self.assertEqual(self.main.count("UK prices, as shown on Etsy."), 1)
        content = (ROOT / "content" / "pages" / "for-professionals.json").read_text(encoding="utf-8")
        self.assertNotIn("£", content, "a price is changed in prices.json and nowhere else")

    def test_the_covers_are_the_two_made_up_examples(self):
        self.assertIn("<figcaption>Two example covers. The practices are made up.</figcaption>", self.main)
        self.assertLess(self.main.index('class="answer"'), self.main.index('class="covers"'))
        self.assertLess(self.main.index('class="covers"'), self.main.index("Which one suits you?"))
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        for source in ("example-1_wide-logo", "example-4_name-only"):
            self.assertIn(f"cobranded/listing/bp_cobranded_{source}_cover_300dpi.png", tool)
        shown = [a for tag, a in Page(self.main).tags if tag == "img"]
        self.assertEqual([a["src"] for a in shown], [f"/assets/img/covers/{name}.webp" for name in MADE_UP])
        for a, practice in zip(shown, MADE_UP.values()):
            self.assertIn(practice, a["alt"])
        folder = self.out / "assets" / "img" / "covers"
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         sorted(f"{name}{k}.webp" for name in MADE_UP for k in ("", "-2x", "-3x")), "and no other cover")
        for name in MADE_UP:
            for k, suffix in ((1, ""), (2, "-2x"), (3, "-3x")):
                self.assertEqual(build.image_size(folder / f"{name}{suffix}.webp"), (264 * k, 373 * k))
        made = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in folder.iterdir()}
        self.assertEqual(made, COVER_FILES, "a changed cover: check it's still a made-up practice, then update COVER_FILES")

    def test_the_pages_own_words_make_no_claim(self):
        words = Page(self.main).visible.lower() + " " + " ".join(
            [self.pages[PRO_PAGE].meta("description"), *(a.get("alt", "") for _, a in Page(self.main).tags)]).lower()
        for phrase in (r"\bfree\b", r"\bthe first\b", r"\bthe only\b"):
            self.assertNotRegex(words, phrase)

    def test_the_quote_is_the_guides_word_for_word(self):
        figure = re.compile(r'<h3 class="quote-heading">.*?</figure>', re.S)
        self.assertEqual(figure.findall(self.main), figure.findall(self.raw[EW_PAGE]))
        for part in CELEBRANT:
            self.assertIn(part, Page(self.main).visible)

    def test_the_questions_are_in_the_structured_data(self):
        graph = json.loads(self.pages[PRO_PAGE].jsonld[0][1])["@graph"]
        faq = next(i for i in graph if i["@type"] == "FAQPage")
        marked = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq["mainEntity"]]
        self.assertEqual(marked, [tuple(q) for q in self.pages[PRO_PAGE].faq])
        self.assertEqual(len(marked), 7)

    def test_the_pages_that_lead_to_it(self):
        home = self.raw["index.html"]
        first = home[home.index('id="if-anything-happens">'):home.index('id="money">')]
        self.assertTrue(first.rstrip().split("</div>\n</section>")[0].endswith(f'<p class="professionals-line">{LINE}</p>\n'),
                        "the last thing in the section")
        for name in (EW_PAGE, FUNERAL_PAGE):
            self.assertIn(f'</article>\n</div>\n<p class="professionals-line">{LINE}</p>\n</section>', self.raw[name], name)
        for name, raw in self.raw.items():
            self.assertEqual(raw.count(LINE), 1 if name in ("index.html", EW_PAGE, FUNERAL_PAGE) else 0, name)
        answer = dict(self.pages["moving-in-later-life/index.html"].faq)["Is there a version for professionals?"]
        self.assertTrue(answer.endswith("See our editions for professionals."), answer)

    def test_the_menu_on_a_phone(self):
        """The three links share a line at 320, 360 and 390 px in the text size the menu has everywhere (16 px), nothing is
        cut off, and the Shop button is under them; from 520 px the four are on one line."""
        if not find_browser():
            self.skipTest("no Chrome, Chromium or Edge on this computer, so the menu wasn't measured")
        js = """[...document.querySelectorAll('.site-nav a')].map(e => { const r = e.getBoundingClientRect();
                return [Math.round(r.top), r.right, parseFloat(getComputedStyle(e).fontSize)]; })"""
        with Browser(self.out) as browser:
            for width in (320, 360, 390, 520):
                browser.open(ADDRESS, width=width, height=844, scale=2, phone=width < 520)
                links = browser.js(js)
                self.assertEqual(len({top for top, _, _ in links[:3]}), 1, f"{width} px: the links on one line")
                self.assertEqual(links[3][0] > links[0][0], width < 520, f"{width} px: the button")
                self.assertLessEqual(max(right for _, right, _ in links), width - 16, f"{width} px: nothing cut off")
                self.assertEqual({size for _, _, size in links}, {16}, f"{width} px: the text isn't shrunk")
                tops = browser.js("[...document.querySelectorAll('.cover-pair img')].map(i => i.getBoundingClientRect().top)")
                self.assertEqual(len(set(tops)), 1, f"{width} px: the covers side by side")


if __name__ == "__main__":
    unittest.main()
