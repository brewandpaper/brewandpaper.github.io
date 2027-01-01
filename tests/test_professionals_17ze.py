"""Tests for the page for professionals (prompt 17ze): it exists and is linked and listed, its five cards (17zi) go to the right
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
from test_site import ON_SALE, CELEBRANT, EW_PAGE, FUNERAL_PAGE, PAGES, PRO_PAGE, ROOT, Page, build_into  # noqa: E402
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
    ("Later-Life Move Planner with your name and logo, up to 25 households", "later-life-move-planner-own-name-25",
     "4650645259"),                                                                                          # 17zi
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
# the logo, the three links and the Shop button, in the page's own order: where each is drawn, and how wide its words are
BOXES = """[...document.querySelectorAll('.logo, .site-nav a')].map(e => { const r = e.getBoundingClientRect();
    return {name: e.textContent.trim() || 'logo', left: r.left, right: r.right, top: r.top, bottom: r.bottom,
            width: r.width, height: r.height, words: e.scrollWidth, size: parseFloat(getComputedStyle(e).fontSize)}; })"""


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

    def test_the_five_cards_have_their_listings_and_the_prices_in_prices_json(self):
        prices = json.loads((ROOT / "content" / "prices.json").read_text(encoding="utf-8"))
        cards = CARD.findall(self.main)
        self.assertEqual(self.main.count("<article class=\"edition"), 5)
        self.assertEqual([(Page(name).visible, price, link, label) for name, _, price, link, label in cards],
                         [(name, prices["products"][key], f"{SHOP}/listing/{listing}", f"See it on Etsy: {name}")
                          for name, key, listing in EDITIONS])
        self.assertEqual([prices["products"][key] for _, key, _ in EDITIONS], ["£49.99", "£99.98", "£29.99", "£39.98", "£19.99"])
        self.assertEqual(self.main.count("UK prices, as shown on Etsy."), 1)
        content = (ROOT / "content" / "pages" / "for-professionals.json").read_text(encoding="utf-8")
        self.assertNotIn("£", content, "a price is changed in prices.json and nowhere else")

    def test_the_planners_two_cards_and_the_first_step(self):
        """17zi: the planner's cards are its own teal and say what each edition is; the first step is for a business too."""
        self.assertEqual(re.findall(r'<article class="edition card-(\w+)">', self.main), ["brown"] * 3 + ["teal"] * 2)
        lines = [Page(line).visible for _, line, *_ in CARD.findall(self.main)]
        self.assertEqual(lines[3:], [
            "We print your business name, logo and a contact line on the cover, normally within 3 working days.",
            "The same room-by-room plan, as an instant download. Type your name on the cover yourself."])
        self.assertIn("<li>Order on Etsy and tell us your business or practice name exactly as it should appear.", self.main)

    def test_the_planner_guides_card_has_the_edition_with_a_name_and_logo(self):
        """17zi: beside the professional edition on the guide's card, and not on the home page's."""
        link = f'<a href="{SHOP}/listing/4650645259" rel="noopener" aria-label="with your name and logo: ' \
               f'Later-Life Move Planner, on Etsy">with your name and logo</a>'
        for name, raw in self.raw.items():
            self.assertEqual(raw.count(link), 1 if name == "moving-in-later-life/index.html" else 0, name)
        self.assertIn('<time datetime="2026-12-29">29 December 2026</time>', self.raw["moving-in-later-life/index.html"])
        sitemap = (self.out / "sitemap.xml").read_text("utf-8")
        moved = "2027-01-01" if ON_SALE else "2026-12-29"         # 17zm: the day the January Sale's strip went on it
        for path, day in ((ADDRESS, "2026-12-29"), ("/moving-in-later-life/", moved)):
            self.assertIn(f"<loc>https://brewandpaper.co.uk{path}</loc><lastmod>{day}</lastmod>", sitemap)

    def test_the_cards_on_a_phone_a_tablet_and_a_laptop(self):
        """17zi: five cards, one to a row at 360 px, two at 768 and 1,280: the last keeps a card's width and isn't
        stretched across its row, a row's prices line up, and no words are cut off."""
        self.need_browser()
        with Browser(self.out) as browser:
            for width, across in ((360, 1), (768, 2), (1280, 2)):
                browser.open(ADDRESS, width=width, height=900, scale=1, phone=width < 520)
                cards = browser.js("""[...document.querySelectorAll('.edition')].map(e => {
                    const r = e.getBoundingClientRect(), p = e.querySelector('.edition-price').getBoundingClientRect();
                    return {left: Math.round(r.left), top: Math.round(r.top), width: Math.round(r.width),
                            price: Math.round(p.top), fits: e.scrollWidth <= e.clientWidth}; })""")
                self.assertEqual(len(cards), 5, width)
                self.assertEqual(len({c["width"] for c in cards}), 1, f"{width} px: every card the same width")
                self.assertTrue(all(c["fits"] for c in cards), f"{width} px: nothing cut off")
                rows = [cards[i:i + across] for i in range(0, 5, across)]
                self.assertEqual(len({c["top"] for c in cards}), len(rows), f"{width} px")
                for row in rows:
                    self.assertEqual(len({c["top"] for c in row}), 1, f"{width} px: a row lines up")
                    self.assertEqual(len({c["price"] for c in row}), 1, f"{width} px: its prices line up")
                    self.assertEqual(row[0]["left"], cards[0]["left"], f"{width} px: a row starts at the left")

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
        """17ze1: at 320, 360 and 390 px the Shop button shares the logo's line, at least 8 px clear of it, and the three
        links share the line under them, in the text size the menu has everywhere (16 px): the header is 105 px tall and
        nothing is cut off. From 520 px the menu's own four are on one line, as before."""
        self.need_browser()
        with Browser(self.out) as browser:
            for width in (320, 360, 390, 519, 520):
                browser.open(ADDRESS, width=width, height=844, scale=2, phone=width < 520)
                logo, *links, button = boxes = browser.js(BOXES)
                self.assertEqual(len({b["top"] for b in links}), 1, f"{width} px: the links on one line")
                self.assertEqual({b["size"] for b in (*links, button)}, {16}, f"{width} px: the text isn't shrunk")
                self.assertGreaterEqual(min(b["height"] for b in boxes), 44, f"{width} px: tall enough to tap")
                self.assertLessEqual(max(b["right"] for b in boxes), width - 16, f"{width} px: nothing cut off")
                self.assertEqual(browser.js("document.documentElement.scrollWidth"), width)
                height = browser.js("document.querySelector('.site-header').getBoundingClientRect().height")
                if width < 520:
                    self.assertEqual(button["top"], logo["top"], f"{width} px: the button on the logo's line")
                    self.assertGreaterEqual(button["left"] - logo["right"], 8, f"{width} px: clear of the logo")
                    self.assertGreaterEqual(links[0]["top"], logo["bottom"], f"{width} px: the links underneath")
                    self.assertEqual(height, 105, f"{width} px")
                else:
                    self.assertEqual(button["top"], links[0]["top"], f"{width} px: the button beside the links")
                    self.assertEqual(height, 129, f"{width} px")
                tops = browser.js("[...document.querySelectorAll('.cover-pair img')].map(i => i.getBoundingClientRect().top)")
                self.assertEqual(len(set(tops)), 1, f"{width} px: the covers side by side")

    def test_the_menu_with_text_at_200_percent(self):
        """17ze1: twice the text size, set the browser's way (which moves the breakpoint too) and as larger text alone:
        nothing in the header overlaps or is cut off. The button may take a line of its own."""
        self.need_browser()
        with Browser(self.out) as browser:
            for way in ("browser", "text"):
                for width in (320, 360, 390, 519, 768, 1280):
                    if way == "browser":
                        browser.ws.call("Page.setFontSizes", fontSizes={"standard": 32})
                    browser.open(ADDRESS, width=width, height=844, scale=1, phone=width < 520)
                    if way == "text":
                        browser.ws.call("Page.setFontSizes", fontSizes={"standard": 16})
                        browser.js("document.documentElement.style.fontSize = '200%'")
                    boxes, where = browser.js(BOXES), f"{way}, {width} px"
                    self.assertEqual({b["size"] for b in boxes[1:]}, {32}, f"{where}: the text did double")
                    for n, a in enumerate(boxes):
                        self.assertGreaterEqual(a["left"], 0, where)
                        self.assertLessEqual(a["right"], width, f"{where}: {a['name']} is cut off")
                        self.assertLessEqual(a["words"], a["width"] + 1, f"{where}: {a['name']}'s words fit its box")
                        for b in boxes[n + 1:]:
                            apart = (a["right"] <= b["left"] or b["right"] <= a["left"]
                                     or a["bottom"] <= b["top"] or b["bottom"] <= a["top"])
                            self.assertTrue(apart, f"{where}: {a['name']} and {b['name']} overlap")

    def test_the_menus_order_for_the_keyboard_and_screen_readers(self):
        """17ze1: drawn above the links on a phone, the button still comes last for the Tab key and for a screen reader;
        each stop shows its focus outline, whole, and the menu is still announced as the navigation called Main."""
        self.need_browser()
        order = ["Brew & Paper, home", "Guides", "For professionals", "About", "Shop on Etsy"]
        with Browser(self.out) as browser:
            browser.open(ADDRESS, width=320, height=844, scale=1, phone=True)
            stops = []
            for _ in range(6):
                for kind in ("rawKeyDown", "keyUp"):
                    browser.ws.call("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab", windowsVirtualKeyCode=9)
                stops.append(browser.js("""(() => { const e = document.activeElement, s = getComputedStyle(e),
                    r = e.getBoundingClientRect(), out = parseFloat(s.outlineWidth) + parseFloat(s.outlineOffset);
                    return [e.querySelector('img')?.alt || e.textContent.trim(), s.outlineStyle, parseFloat(s.outlineWidth),
                            r.left - out >= 0 && r.top - out >= 0 && r.right + out <= innerWidth]; })()"""))
            self.assertEqual([name for name, *_ in stops], ["Skip to the content", *order])
            for name, style, thick, whole in stops[1:]:
                self.assertNotEqual(style, "none", name)
                self.assertGreaterEqual(thick, 2, name)
                self.assertTrue(whole, f"{name}: the outline is cut off")
            browser.ws.call("Accessibility.enable")
            nodes = [n for n in browser.ws.call("Accessibility.getFullAXTree")["nodes"] if not n.get("ignored")]
            read = [(n["role"]["value"], n.get("name", {}).get("value")) for n in nodes]
            self.assertIn(("navigation", "Main"), read)
            tree = {n["nodeId"]: n for n in nodes}
            menu = next(n for n in nodes if n["role"]["value"] == "navigation" and n["name"]["value"] == "Main")
            self.assertEqual([tree[c]["name"]["value"] for c in menu["childIds"]
                              if c in tree and tree[c]["role"]["value"] == "link"], order[1:])

    def need_browser(self):
        if not find_browser():
            self.skipTest("no Chrome, Chromium or Edge on this computer, so the menu wasn't measured")


if __name__ == "__main__":
    unittest.main()
