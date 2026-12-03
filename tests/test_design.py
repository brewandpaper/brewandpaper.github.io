"""Tests for the design pass (prompt 17d, section 7). Standard library only:

    python -m unittest discover -s tests -v

`Design` reads what the build makes: the markup and the stylesheet that the layout rests on. `InABrowser` then measures
the real thing in a headless Chrome, Chromium or Edge (tests/browser.py): the colours a button computes to, where the
buttons sit, how wide the page and its lines are, how tall the home page is on a phone, and what prints. Where there is
no such browser those tests are skipped, and say so.
"""

import json
import re
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import EW_PAGE, GUIDES, PAGES, US_PAGE, Page, build_into  # noqa: E402

GREEN, WHITE, BLACK = "rgb(47, 93, 80)", "rgb(255, 255, 255)", "rgb(0, 0, 0)"
BUTTON_CLASSES = {"button", "button-large", "button-small", "button-outline"}
SECTIONS = [   # 17d: three sections of four, in this order, each card with its kicker
    ("if-anything-happens", "If anything happens", [
        ("What Exists Register", "End of life planner · spreadsheet"),
        ("If Anything Happens File", "End of life planner · fillable PDF"),
        ("Register and File set", "Both together"),
        ("If Anything Happens File, US edition", "End of life planner · US edition")]),
    ("money", "Money", [
        ("Money Kit", "Budget spreadsheet"),
        ("Savings Challenge Tracker", "Savings challenge spreadsheet"),
        ("2027 Savings Challenge pack", "Savings challenges to colour in · printable"),
        ("Debt Payoff Colouring Pack", "Debt payoff tracker · printable")]),
    ("home-and-family", "Home and family", [
        ("Later-Life Move Planner", "Moving planner · downsizing or care home"),
        ("Emergency Information Card", "Emergency contact card · printable"),
        ("Medication Tracker", "Medicines list and weekly chart · printable"),
        ("Subscription Sort-Out", "Subscription tracker · printable")]),
]
WHICH = [("Every account, pension and policy listed, with totals kept for you", "What Exists Register (spreadsheet)"),
         ("Who to call, where things are and your wishes, to type or print", "If Anything Happens File (PDF)"),
         ("Both, so the detail and the summary sit together", "Register and File set")]
FACTS = ["Instant download from Etsy", "Works in Excel, Google Sheets or any PDF app", "Never asks for passwords"]
CARD = re.compile(r'<article class="card card-(\w+)">\n(.*?)</article>', re.S)


def text_of(fragment: str) -> str:
    """A piece of a page as its words, without the space the end of a link leaves before a comma or a full stop."""
    return re.sub(r" ([.,])", r"\1", Page(fragment).visible)


def css_rules(css: str) -> list[tuple[str, str]]:
    """(selector, declarations) for each plain rule, with comments and the @media wrappers taken off."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"@(media|supports)[^{]*\{", "", css)
    return [(sel.strip(), body.strip()) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def print_block(css: str) -> str:
    start = css.index("@media print")
    depth, at = 0, css.index("{", start)
    for i in range(at, len(css)):
        depth += {"{": 1, "}": -1}.get(css[i], 0)
        if depth == 0:
            return css[at + 1:i]
    raise AssertionError("the print block never closes")


def png(width: int, height: int) -> bytes:
    """A small plain PNG, for the photo slot's test."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\x00" + b"\xe8\xd9\xc4" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.site = build.Site(ROOT)
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.pages = {p: Page(text) for p, text in cls.raw.items()}
        cls.css = (cls.out / "assets" / "site.css").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # 1. the rails ------------------------------------------------------------------------------------------------
    def test_the_stylesheet_has_one_container_one_column_and_one_scale(self):
        self.assertIn("--page: 1180px;", self.css)
        self.assertIn(".wrap { width: min(var(--page), 100% - 2 * var(--gutter)); margin-inline: auto; }", self.css)
        self.assertIn(".narrow { width: min(var(--words), 100% - 2 * var(--gutter)); }", self.css)
        scale = dict(re.findall(r"--(s\d): ([\d.]+)rem;", self.css))
        self.assertEqual({k: float(v) * 16 for k, v in scale.items()},
                         {"s1": 8, "s2": 16, "s3": 24, "s4": 32, "s5": 48, "s6": 64})
        for name, raw in self.raw.items():        # the header, every section and the footer sit in the container
            self.assertIn('<div class="wrap header-row">', raw, name)
            self.assertRegex(raw, r'<footer class="site-footer">\n<div class="wrap">', name)
            self.assertGreaterEqual(raw.count('class="wrap') + raw.count(' wrap '), 3, name)
        self.assertNotIn("72rem", self.css, "the old, wider container")

    # 2. one button colour -----------------------------------------------------------------------------------------
    def test_every_button_is_green_and_no_other_button_colour_exists(self):
        """In the stylesheet: a button's fill is the brand's green, or white for the outline button, whose words and
        edge are that green; no rule gives a card's button a colour of its own. In the pages: a button has only the
        classes the stylesheet knows."""
        colours = dict(re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6})", self.css))
        self.assertEqual(colours["green"].upper(), "#2F5D50")
        self.assertNotIn("marmalade-text", self.css)
        for selector, body in css_rules(self.css):
            if ".button" not in selector.replace(":not(.button)", ""):
                continue
            self.assertNotRegex(selector, r"\.card-(green|brown|slate|marmalade|teal)",
                                "a card's button has no colour of its own")
            for prop, value in re.findall(r"(background|color|border(?:-color)?):\s*([^;]+)", body):
                used = re.findall(r"var\(--([\w-]+)\)", value) or re.findall(r"#[0-9A-Fa-f]{3,6}|rgb", value)
                self.assertTrue(used, f"{selector}: {prop}: {value}")
                self.assertLessEqual(set(used), {"green", "white"}, f"{selector}: {prop}: {value}")
        self.assertRegex(self.css, r"\.button \{[^}]*background: var\(--green\); color: var\(--white\); "
                                   r"border: 2px solid var\(--green\);")
        self.assertIn(".button-outline { background: var(--white); color: var(--green); }", self.css)
        buttons = 0
        for name, page in self.pages.items():
            for tag, a in page.tags:
                classes = set(a.get("class", "").split())
                if "button" in " ".join(classes):
                    self.assertEqual(tag, "a", name)
                    self.assertIn("button", classes, name)
                    self.assertLessEqual(classes, BUTTON_CLASSES, f"{name}: {classes}")
                    buttons += 1
        self.assertGreater(buttons, 30)
        for colour in ("green", "brown", "slate", "marmalade", "teal"):       # the family colour is the thin band only
            self.assertRegex(self.css, rf"\.card-{colour} \{{ border-top-color: var\(--[\w-]+\); \}}")

    # 3. the header ------------------------------------------------------------------------------------------------
    def test_the_header_has_a_shop_button_and_marks_where_you_are(self):
        for name, raw in self.raw.items():
            nav = raw[raw.index('<nav class="site-nav" aria-label="Main">'):raw.index("</nav>")]
            self.assertIn('<a class="button button-small" href="https://brewandpaper.etsy.com" rel="noopener">'
                          'Shop on Etsy</a>', nav, name)
            self.assertEqual(nav.count("<a "), 3, name)
            guides = '<a href="/#guides" aria-current="true">Guides</a>' in nav
            about = '<a href="/about/" aria-current="page">About</a>' in nav
            home = '<a class="logo" href="/" aria-current="page">' in raw
            self.assertEqual((home, guides, about), (name == "index.html", name in GUIDES, name == "about/index.html"),
                             name)
            self.assertEqual(raw.count("aria-current="), 0 if name == "404.html" else 1, name)
        self.assertRegex(self.css, r"\.site-nav a\[aria-current\] \{ text-decoration: underline;")
        self.assertIn("--tap: 2.75rem;", self.css, "44 px at the usual text size")
        self.assertIn(".site-nav a { display: inline-flex; align-items: center; min-height: var(--tap); }", self.css)

    # 4. the home page ---------------------------------------------------------------------------------------------
    def test_the_home_hero_says_what_we_do_not_who_we_are(self):
        raw, page = self.raw["index.html"], self.pages["index.html"]
        self.assertEqual(page.headings["h1"], ["Life admin, one brew at a time."])
        self.assertNotIn("Brew & Paper", page.headings["h1"][0])
        hero = raw[raw.index('<section class="hero">'):raw.index("</section>")]
        self.assertIn("<p class=\"hero-intro\">Calm, ready-made spreadsheets and fillable PDFs for the jobs that are easy "
                      "to put off: what you have, where it is, what you&#x27;d want, and where your money goes.</p>", hero)
        self.assertEqual(re.findall(r'<a class="([^"]+)" href="([^"]+)"[^>]*>([^<]+)</a>', hero),
                         [("button button-large", "https://brewandpaper.etsy.com", "Visit the shop on Etsy"),
                          ("button button-large button-outline", "/#guides", "Read the free guides")])
        picture = next(a for tag, a in Page(hero).tags if tag == "img")
        self.assertEqual(picture["srcset"], "/assets/img/hero.webp 560w, /assets/img/hero-2x.webp 1120w")
        self.assertEqual((picture["width"], picture["height"], picture["loading"]), ("560", "440", "lazy"))
        self.assertIn("Summary tab on a laptop", picture["alt"])
        self.assertIn("If Anything Happens File", picture["alt"])
        self.assertEqual(build.image_size(self.out / "assets/img/hero.webp"), (560, 440))
        self.assertEqual(build.image_size(self.out / "assets/img/hero-2x.webp"), (1120, 880))
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        self.assertIn('SUMMARY = "register/screens/excel_summary.png"', tool, "a real render of the register")
        self.assertIn('page("file_p01.png"', tool, "and real pages of the file")
        self.assertNotIn("draw.text(", tool[tool.index("def hero("):tool.index("def slim_svg(")], "no words added")

    def test_the_three_facts_have_drawn_icons(self):
        raw = self.raw["index.html"]
        strip = raw[raw.index('<div class="facts">'):raw.index('<nav class="jump"')]
        items = re.findall(r"<li>(<svg.*?</svg>)<span>([^<]+)</span></li>", strip)
        self.assertEqual([text for _, text in items], FACTS)
        for svg, text in items:
            self.assertIn('aria-hidden="true"', svg, text)
            self.assertIn('stroke="currentColor"', svg, text)
            self.assertNotIn("<image", svg)
            self.assertNotIn("href", svg)
        self.assertEqual(len({svg for svg, _ in items}), 3, "three different drawings")
        self.assertLess(raw.index('<section class="hero">'), raw.index('<div class="facts">'))

    def test_the_links_down_the_page_go_to_the_three_sections_and_the_guides(self):
        raw = self.raw["index.html"]
        nav = raw[raw.index('<nav class="jump" aria-label="On this page">'):raw.index('<section class="family"')]
        self.assertEqual(re.findall(r'<a href="([^"]+)">([^<]+)</a>', nav),
                         [("/#if-anything-happens", "If anything happens"), ("/#money", "Money"),
                          ("/#home-and-family", "Home and family"), ("/#guides", "Free guides")])
        self.assertLess(raw.index('<div class="facts">'), raw.index('<nav class="jump"'))

    def test_three_sections_of_four_cards_each_with_its_kicker(self):
        raw = self.raw["index.html"]
        sections = re.findall(r'<section class="family" id="([\w-]+)">\n<div class="wrap">\n<h2>([^<]+)</h2>\n(.*?)'
                              r'</section>', raw, re.S)
        self.assertEqual([(key, heading) for key, heading, _ in sections], [(k, h) for k, h, _ in SECTIONS])
        for (key, _, body), (_, _, want) in zip(sections, SECTIONS):
            cards = CARD.findall(body)
            self.assertEqual(len(cards), 4, f"{key}: no card sits alone")
            self.assertIn('<div class="cards cards-4">', body, key)
            found = [(text_of(re.search(r"<h3>(.*?)</h3>", card).group(1)),
                      text_of(re.search(r'<p class="card-kicker">(.*?)</p>', card).group(1))) for _, card in cards]
            self.assertEqual(found, want, key)
        self.assertEqual(len(self.site.products), 12)
        for name, raw in self.raw.items():                       # a card anywhere has its kicker, above its name
            for _, card in CARD.findall(raw):
                self.assertRegex(card, r'<div class="card-text">\n<p class="card-kicker">[^<]+</p>\n<h3>', name)

    def test_every_card_has_the_same_four_parts_in_the_same_order(self):
        """What lines the buttons up: each card is picture, words, one button, then the small links, in that order,
        and the cards of a row share their rows (subgrid), with the button's block pushed to the bottom where a
        browser has no subgrid."""
        cards = 0
        for name, raw in self.raw.items():
            for colour, card in CARD.findall(raw):
                cards += 1
                parts = re.findall(r'^<(img|div class="card-text"|p class="card-action"|div class="card-below")',
                                   card, re.M)
                self.assertEqual(parts, ["img", 'div class="card-text"', 'p class="card-action"',
                                         'div class="card-below"'], name)
                words = card[card.index('<div class="card-text">'):card.index('<p class="card-action">')]
                self.assertEqual(re.findall(r'<(?:p class="([\w-]+)"|(h3))', words),
                                 [("card-kicker", ""), ("", "h3"), ("card-format", ""), ("card-outcome", "")], name)
                action = re.search(r'<p class="card-action">(.*?)</p>', card, re.S).group(1)
                self.assertEqual(action.count("<a "), 1, f"{name}: one button")
                self.assertIn('<a class="button" href="https://brewandpaper.etsy.com/listing/', action, name)
                self.assertEqual(card.count('class="button"'), 1, name)
        self.assertEqual(cards, 12 + sum(len(g["help"]["products"]) for g in self.site.guides))
        self.assertIn("grid-template-rows: subgrid; grid-row: span 4;", self.css)
        self.assertIn(".card-action { margin-top: auto;", self.css)

    def test_a_cards_other_editions_are_one_small_line(self):
        """17d: under the button, "Also: family edition · professional edition", then "Read the guide": not a stack
        of underlined links."""
        raw = self.raw["index.html"]
        cards = {text_of(re.search(r"<h3>(.*?)</h3>", card).group(1)): card for _, card in CARD.findall(raw)}
        want = {"What Exists Register": "Also: family licence",
                "If Anything Happens File": "Also: family edition · professional edition",
                "If Anything Happens File, US edition": "Also: family edition",
                "Later-Life Move Planner": "Also: professional edition",
                "Money Kit": "Also: US and Global edition", "2027 Savings Challenge pack": "Also: US edition"}
        for name, card in cards.items():
            also = re.search(r'<p class="card-also">(.*?)</p>', card, re.S)
            self.assertEqual(text_of(also.group(1)) if also else None, want.get(name), name)
            self.assertNotIn("card-more", card, name)
            below = card[card.index('<div class="card-below">'):]
            self.assertLessEqual(below.count("<p "), 2, name)
            for label in re.findall(r'aria-label="([^"]+)"', below):
                self.assertRegex(label, r": .+", name)
        self.assertNotRegex(raw, r">See the (family|professional)[^<]* on Etsy<")

    def test_card_pictures_are_the_site_set_with_a_2x_file(self):
        """17d: no listing headline on a card's picture. Each comes from assets/img/cards, the preview part of its
        listing picture cut to 4:3, with a file twice the size in srcset. The old square listing pictures are gone."""
        self.assertFalse((ROOT / "assets" / "img" / "products").exists())
        self.assertFalse((self.out / "assets" / "img" / "products").exists())
        for key in self.site.products:
            self.assertEqual(build.image_size(self.out / f"assets/img/cards/{key}.webp"), (280, 210), key)
            self.assertEqual(build.image_size(self.out / f"assets/img/cards/{key}-2x.webp"), (560, 420), key)
        files = sorted(p.name for p in (self.out / "assets/img/cards").iterdir())
        self.assertEqual(files, sorted(f"{k}{s}.webp" for k in self.site.products for s in ("", "-2x")))
        seen = 0
        for name, page in self.pages.items():
            for tag, a in page.tags:
                if tag != "img" or "/cards/" not in a.get("src", ""):
                    continue
                seen += 1
                m = re.fullmatch(r"/assets/img/cards/([\w-]+)\.webp", a["src"])
                self.assertTrue(m and m.group(1) in self.site.products, f"{name}: {a['src']}")
                self.assertEqual(a["srcset"], f"{a['src']} 280w, /assets/img/cards/{m.group(1)}-2x.webp 560w", name)
                self.assertEqual((a["width"], a["height"]), ("280", "210"), name)
                self.assertTrue(a.get("sizes"), name)
                self.assertNotRegex(a["alt"], r"(?i)listing picture|above the words", f"{name}: {a['alt']}")
        self.assertGreaterEqual(seen, 12)
        for name, page in self.pages.items():
            for tag, a in page.tags:
                if tag == "img" and "logo" not in a["src"]:
                    self.assertRegex(a["src"], r"^/assets/img/(cards/[\w-]+|hero)\.webp$", name)
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        self.assertIn("preview = image.crop((left, 0, left + width, top))", tool, "only the part above the band")

    def test_which_one_do_i_need_is_a_real_table_under_the_first_section(self):
        raw = self.raw["index.html"]
        first = raw[raw.index('<section class="family" id="if-anything-happens">'):raw.index('<section class="family" '
                                                                                          'id="money">')]
        self.assertLess(first.index('<div class="cards cards-4">'), first.index('<div class="which">'))
        box = first[first.index('<div class="which">'):]
        self.assertIn('<h3 id="which-one">Which one do I need?</h3>', box)
        self.assertIn('<table aria-labelledby="which-one">', box)
        self.assertEqual(re.findall(r'<th scope="col">([^<]+)</th>', box), ["If you want…", "Choose"])
        self.assertEqual(re.findall(r'<tr><th scope="row">([^<]+)</th><td>([^<]+)</td></tr>', box), WHICH)
        self.assertIn("<p>In the US? The US edition of the file is written for US paperwork and prints on US Letter.</p>",
                      box)
        self.assertEqual(raw.count("<table"), 1)

    # 5. guides ----------------------------------------------------------------------------------------------------
    def test_checklist_items_are_real_tick_boxes_with_labels(self):
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            raw = self.raw[name]
            items = sum(len(s.get("list", [])) for s in g["sections"])
            self.assertGreater(items, 10, name)
            lists = re.findall(r'<ul class="checklist">\n(.*?)</ul>', raw, re.S)
            lines = [line for block in lists for line in block.strip().split("\n")]
            self.assertEqual(len(lines), items, name)
            for line in lines:
                self.assertRegex(line, r'^<li><label><input type="checkbox"> <span>.+</span></label></li>$', name)
            self.assertEqual(raw.count('<input type="checkbox">'), items, f"{name}: a tick box for every item")
            self.assertEqual(raw.count("<input"), items, name)
            self.assertNotIn("<form", raw, name)
        for name in ("index.html", "about/index.html", "404.html"):
            self.assertNotIn("<input", self.raw[name], name)
        self.assertNotIn(".checklist li::before", self.css, "the drawn squares that only looked tickable are gone")
        self.assertRegex(self.css, r"\.checklist label \{[^}]*min-height: var\(--tap\);")
        self.assertIn(".checklist input:checked { background: var(--green); }", self.css)

    def test_each_guide_says_it_prints_and_offers_help_early(self):
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            raw, page = self.raw[name], self.pages[name]
            tip = "<p class=\"print-tip\">This checklist prints neatly: use Print in your browser&#x27;s menu.</p>"
            self.assertEqual(raw.count(tip), 1, name)
            self.assertLess(raw.index('<p class="answer">'), raw.index(tip), name)
            self.assertLess(raw.index(tip), raw.index('<nav class="toc"'), name)
            product = self.site.products[g["help"]["products"][0]]
            callout = re.search(r'<p class="callout">(.*?)</p>', raw, re.S)
            self.assertTrue(callout, name)
            self.assertLess(raw.index("</nav>", raw.index('<nav class="toc"')), callout.start(), "after On this page")
            self.assertLess(callout.start(), raw.index("<section "), f"{name}: before the first section")
            said = text_of(callout.group(1))
            comma = "," if "," in product["name"] else ""
            self.assertTrue(said.startswith(f"Short of time? Our {product['name']}{comma} has this checklist already "
                                            f"laid out. {product['links'][0]['label']}"), said)
            self.assertIn(f'href="{self.site.etsy(product["links"][0]["key"])}"', callout.group(1), name)
            self.assertIn('<section class="help" id="help">', raw, f"{name}: the full card stays at the bottom")
            self.assertNotIn("<button", raw, f"{name}: a print button would need JavaScript")
            self.assertEqual(page.headings["h2"].count("How Brew & Paper can help"), 1, name)
        ew = text_of(re.search(r'<p class="callout">(.*?)</p>', self.raw[EW_PAGE], re.S).group(1))
        self.assertEqual(ew, "Short of time? Our If Anything Happens File has this checklist already laid out. "
                             "See it on Etsy.")

    def test_the_two_if_anything_happens_guides_say_it_isnt_a_will(self):
        line = "<p class=\"not-a-will\">It isn&#x27;t a will and has no legal force. It helps your family find the " \
               "documents that do.</p>"
        for name in GUIDES:
            raw = self.raw[name]
            self.assertEqual(raw.count(line), 1 if name in (EW_PAGE, US_PAGE) else 0, name)
            if name in (EW_PAGE, US_PAGE):
                help_section = raw[raw.index('<section class="help" id="help">'):]
                self.assertLess(help_section.index(line), help_section.index('<div class="cards">'), name)
                self.assertLess(help_section.index('<div class="cards">') - help_section.index(line), len(line) + 5,
                                f"{name}: right beside the cards")

    def test_the_print_stylesheet_hides_the_site_and_keeps_the_tick_boxes(self):
        block = print_block(self.css)
        hidden = [sel for sel, body in css_rules(block) if re.search(r"display:\s*none", body)]
        self.assertEqual(len(hidden), 1)
        gone = {s.strip() for s in hidden[0].split(",")}
        for selector in (".site-header", "nav", ".cards", ".card", ".site-footer", ".print-tip", ".callout"):
            self.assertIn(selector, gone, selector)
        self.assertFalse(any("checklist" in s for s in gone), "the tick boxes print")
        self.assertRegex(block, r"body \{ background: #fff; color: #000;")
        self.assertRegex(block, r"@page \{ margin: \d+mm; \}")
        self.assertNotRegex(block, r"size:\s*(A4|letter)", "no paper size named, so it prints on A4 or US Letter")
        self.assertRegex(block, r"\.checklist input \{[^}]*border: 1pt solid #000;")

    # 6. About and the trader details --------------------------------------------------------------------------------
    def test_about_and_the_footer_carry_the_trader_details(self):
        config = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
        self.assertEqual((config["trader_name"], config["address"], config["contact_email"]),
                         ("Brew & Paper", "Saddleworth, England", "hello@brewandpaper.co.uk"))
        self.assertEqual((config["about_photo"], config["about_photo_alt"]), ("", ""))
        about = text_of(self.raw["about/index.html"])
        self.assertIn("Trader details Brew & Paper · Saddleworth, England · hello@brewandpaper.co.uk. For anything "
                      "about an order, please message us on Etsy, where our full trader details are shown.", about)
        raw = self.raw["about/index.html"]
        self.assertIn('<a href="mailto:hello@brewandpaper.co.uk">hello@brewandpaper.co.uk</a>', raw)
        self.assertIn('please <a href="https://brewandpaper.etsy.com" rel="noopener">message us on Etsy</a>', raw)
        self.assertNotIn("about-photo", raw, "the photo's place is hidden while site.json has no photo")
        for name, raw in self.raw.items():
            footer = raw[raw.index('<footer class="site-footer">'):]
            self.assertIn('<p class="small">Brew &amp; Paper, Saddleworth, England</p>\n<p class="small">© 2026 Brew '
                          '&amp; Paper</p>', footer, name)

    def test_abouts_photo_shows_once_site_json_names_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            shutil.copy(ROOT / "links.json", src / "links.json")
            for name in ("content", "templates", "assets"):
                shutil.copytree(ROOT / name, src / name)
            (src / "assets" / "img" / "dom.png").write_bytes(png(48, 60))
            config = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
            config |= {"about_photo": "dom.png", "about_photo_alt": "Dom at his desk with a brew."}
            (src / "site.json").write_text(json.dumps(config), encoding="utf-8")
            about = (build.build(Path(tmp) / "out", root=src) / "about/index.html").read_text(encoding="utf-8")
            self.assertIn('<section id="who-we-are">\n<h2>Who we are</h2>\n<img class="about-photo" '
                          'src="/assets/img/dom.png" alt="Dom at his desk with a brew." width="48" height="60" '
                          'loading="lazy" decoding="async">', about)
            config["about_photo_alt"] = ""
            (src / "site.json").write_text(json.dumps(config), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "about_photo_alt"):
                build.build(Path(tmp) / "out2", root=src)

    def test_a_pictures_size_is_read_from_its_own_bytes(self):
        self.assertEqual(build.image_size(ROOT / "assets" / "og.png"), (1200, 630))
        self.assertEqual(build.image_size(ROOT / "assets" / "img" / "hero.webp"), (560, 440))          # with a clear part
        self.assertEqual(build.image_size(ROOT / "assets" / "img" / "cards" / "money-kit.webp"), (280, 210))
        with tempfile.TemporaryDirectory() as tmp:
            jpeg = Path(tmp) / "a.jpg"
            jpeg.write_bytes(b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + bytes(9)
                             + b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, 300, 400, 3) + bytes(9) + b"\xff\xd9")
            self.assertEqual(build.image_size(jpeg), (400, 300))
            (Path(tmp) / "b.png").write_bytes(png(7, 5))
            self.assertEqual(build.image_size(Path(tmp) / "b.png"), (7, 5))
            (Path(tmp) / "c.gif").write_bytes(b"GIF89a")
            with self.assertRaises(ValueError):
                build.image_size(Path(tmp) / "c.gif")


LINES = """
(() => {
  // how many characters sit on each line of the guide's words
  const counts = [];
  const blocks = document.querySelectorAll('.guide p, .guide .checklist span, .guide li, .guide h3');
  for (const block of blocks) {
    if (block.closest('.card') || block.querySelector('p, li, label')) continue;
    const lines = new Map();
    const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    while (walker.nextNode()) {
      const node = walker.currentNode;
      for (let i = 0; i < node.length; i++) {
        range.setStart(node, i); range.setEnd(node, i + 1);
        const box = range.getClientRects()[0];
        if (!box || box.width === 0) continue;
        const key = Math.round(box.bottom / 3);
        lines.set(key, (lines.get(key) || 0) + 1);
      }
    }
    for (const n of lines.values()) counts.push(n);
  }
  counts.sort((a, b) => a - b);
  const full = counts.filter(n => n >= 45);
  return {longest: counts[counts.length - 1], lines: counts.length,
          usual: full[Math.floor(full.length / 2)]};
})()
"""
BUTTONS = """
[...document.querySelectorAll('a.button')].map(a => {
  const s = getComputedStyle(a);
  return {text: a.textContent.trim(), outline: a.classList.contains('button-outline'), background: s.backgroundColor,
          colour: s.color, edges: [s.borderTopColor, s.borderRightColor, s.borderBottomColor, s.borderLeftColor]};
})
"""
ROWS = """
[...document.querySelectorAll('.cards')].map(grid => [...grid.querySelectorAll('.card')].map(card => {
  const c = card.getBoundingClientRect(), b = card.querySelector('.card-action .button').getBoundingClientRect();
  const i = card.querySelector('img').getBoundingClientRect(), t = card.querySelector('.card-text').getBoundingClientRect();
  return {top: Math.round(c.top + scrollY), left: Math.round(c.left), width: Math.round(c.width),
          buttonTop: Math.round(b.top + scrollY), buttonBottom: Math.round(b.bottom + scrollY),
          picture: Math.round(i.width), pictureLeft: Math.round(i.left), wordsLeft: Math.round(t.left),
          buttonLeft: Math.round(b.left)};
}))
"""
WIDEST = """
(() => {
  const view = document.documentElement.clientWidth;
  const wraps = [...document.querySelectorAll('.wrap')].map(e => e.getBoundingClientRect());
  const inside = [...document.querySelectorAll('.wrap *')].map(e => e.getBoundingClientRect()).filter(r => r.width > 0);
  return {view, wraps: wraps.length, widest: Math.max(...wraps.map(r => r.width)),
          lefts: [...new Set(wraps.map(r => Math.round(r.left)))], rights: [...new Set(wraps.map(r => Math.round(r.right)))],
          left: Math.min(...inside.map(r => r.left)), right: Math.max(...inside.map(r => r.right)),
          scroll: document.documentElement.scrollWidth};
})()
"""


class InABrowser(unittest.TestCase):
    """The same build, looked at in a real browser. Widths are in CSS px."""

    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the layout wasn't measured")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)
        cls.site = build.Site(ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def paths(self):
        return ["/"] + [g["path"] for g in self.site.guides] + ["/about/", "/404.html"]

    # 1 ------------------------------------------------------------------------------------------------------------
    def test_every_button_computes_to_the_brand_green(self):
        seen = 0
        for path in self.paths():
            self.browser.open(path, width=1280)
            for b in self.browser.js(BUTTONS):
                seen += 1
                where = f"{path}: {b['text']}"
                self.assertEqual(set(b["edges"]), {GREEN}, where)
                if b["outline"]:
                    self.assertEqual((b["background"], b["colour"]), (WHITE, GREEN), where)
                else:
                    self.assertEqual((b["background"], b["colour"]), (GREEN, WHITE), where)
        self.assertGreater(seen, 30)

    # 2 ------------------------------------------------------------------------------------------------------------
    def test_the_buttons_in_each_row_of_cards_sit_on_one_line(self):
        self.browser.open("/", width=1280)
        grids = self.browser.js(ROWS)
        self.assertEqual([len(g) for g in grids], [4, 4, 4])
        for grid in grids:
            self.assertEqual(len({c["top"] for c in grid}), 1, "four across at 1280 px")
            self.assertEqual(len({c["buttonTop"] for c in grid}), 1, f"the buttons' tops: {grid}")
            self.assertEqual(len({c["buttonBottom"] for c in grid}), 1, f"and their bottoms: {grid}")
            self.assertEqual({c["buttonBottom"] - c["buttonTop"] for c in grid}, {44}, "each button's words fit one line")
            self.assertEqual(len({c["width"] for c in grid}), 1)
        for width in (1024, 1100, 1199):                 # four across from a tablet on its side: a long button may
            self.browser.open("/", width=width)          # take two lines, and then the row's buttons all grow
            for grid in self.browser.js(ROWS):
                self.assertEqual(len({c["top"] for c in grid}), 1, f"four across at {width} px")
                self.assertEqual(len({(c["buttonTop"], c["buttonBottom"]) for c in grid}), 1, f"{width} px: {grid}")
        for width in (600, 768, 900):                                        # two by two on a tablet
            self.browser.open("/", width=width)
            for grid in self.browser.js(ROWS):
                self.assertEqual(len({c["top"] for c in grid}), 2, f"{width} px")
                for top in {c["top"] for c in grid}:
                    row = [c for c in grid if c["top"] == top]
                    self.assertEqual(len(row), 2)
                    self.assertEqual(len({(c["buttonTop"], c["buttonBottom"]) for c in row}), 1, f"{width} px: {row}")
        for g in self.site.guides:                                           # and a guide's own cards
            self.browser.open(g["path"], width=1280)
            for grid in self.browser.js(ROWS):
                self.assertEqual(len({c["buttonTop"] for c in grid}), 1, g["path"])

    def test_a_phones_card_is_the_compact_one(self):
        """Picture about 96 px on the left, the words and the button on the right, one card to a row."""
        self.browser.open("/", width=390, height=844, scale=2, phone=True)
        for grid in self.browser.js(ROWS):
            self.assertEqual(len({c["top"] for c in grid}), 4)
            for c in grid:
                self.assertEqual(c["picture"], 96)
                self.assertLess(c["pictureLeft"] + c["picture"], c["wordsLeft"])
                self.assertEqual(c["wordsLeft"], c["buttonLeft"])
        shown = self.browser.js("[...document.querySelectorAll('.card-outcome')].map(e => getComputedStyle(e).display)")
        self.assertEqual(set(shown), {"none"}, "the phone's card leaves the sentence out")
        self.browser.open("/", width=1280)
        shown = self.browser.js("[...document.querySelectorAll('.card-outcome')].map(e => getComputedStyle(e).display)")
        self.assertEqual(set(shown), {"block"})

    # 3 ------------------------------------------------------------------------------------------------------------
    def test_nothing_is_wider_than_1180_px_on_a_wide_screen(self):
        for path in self.paths():
            self.browser.open(path, width=1900, height=1000)
            m = self.browser.js(WIDEST)
            self.assertEqual(m["view"], 1900)
            self.assertGreaterEqual(m["wraps"], 3, path)
            self.assertLessEqual(m["widest"], 1180, path)
            self.assertGreaterEqual(m["left"], 360 - 1, f"{path}: something sits left of the container")
            self.assertLessEqual(m["right"], 1540 + 1, f"{path}: something sits right of the container")
            self.assertEqual(m["scroll"], 1900, path)
        self.browser.open("/", width=1900, height=1000)
        m = self.browser.js(WIDEST)
        self.assertEqual((m["widest"], m["lefts"], m["rights"]), (1180, [360], [1540]),
                         "the header, every section and the footer share one container")
        self.browser.open("/", width=1280)
        self.assertEqual(self.browser.js(WIDEST)["widest"], 1180)

    def test_a_guides_lines_are_75_characters_or_fewer(self):
        for g in self.site.guides:
            for width in (1280, 1900):
                self.browser.open(g["path"], width=width, height=1000)
                m = self.browser.js(LINES)
                self.assertGreater(m["lines"], 60, g["path"])
                self.assertLessEqual(m["longest"], 75, f"{g['path']} at {width} px")
                self.assertTrue(58 <= m["usual"] <= 72, f"{g['path']} at {width} px: a usual line is {m['usual']}")

    # 7 ------------------------------------------------------------------------------------------------------------
    def test_the_home_page_on_a_phone_is_under_6000_px_tall(self):
        self.browser.open("/", width=390, height=844, scale=2, phone=True)
        self.assertLess(self.browser.page_height(), 6000)

    def test_no_page_scrolls_sideways_on_a_phone(self):
        for path in self.paths():
            self.browser.open(path, width=390, height=844, scale=2, phone=True)
            self.assertEqual(self.browser.js("document.documentElement.scrollWidth"), 390, path)
            self.browser.open(path, width=320, height=640, scale=2, phone=True)
            self.assertEqual(self.browser.js("document.documentElement.scrollWidth"), 320, f"{path} at 320 px")

    def test_the_things_you_tap_are_44_px_tall_on_a_phone(self):
        js = """[...document.querySelectorAll('.site-nav a, .logo, a.button, .jump a, .checklist label')]
                .map(e => [e.className || e.tagName, Math.round(e.getBoundingClientRect().height)])"""
        for path in ("/", "/getting-your-affairs-in-order/", "/about/"):
            self.browser.open(path, width=390, height=844, scale=2, phone=True)
            found = self.browser.js(js)
            self.assertGreaterEqual(len(found), 4, path)
            for what, height in found:
                self.assertGreaterEqual(height, 44, f"{path}: {what}")
        self.browser.open("/", width=390, height=844, scale=2, phone=True)
        rows = self.browser.js("[...new Set([...document.querySelectorAll('.site-header .logo, .site-nav a')]"
                               ".map(e => Math.round(e.getBoundingClientRect().top)))].length")
        self.assertEqual(rows, 2, "the logo on one row and the nav on the next")

    # 2, the header ------------------------------------------------------------------------------------------------
    def test_the_current_page_is_underlined_in_the_nav(self):
        js = """[...document.querySelectorAll('.site-nav a:not(.button)')].map(a =>
                [a.textContent, a.getAttribute('aria-current'), getComputedStyle(a).textDecorationLine])"""
        self.browser.open("/about/", width=1280)
        self.assertEqual(self.browser.js(js), [["Guides", None, "none"], ["About", "page", "underline"]])
        self.browser.open("/money/", width=1280)
        self.assertEqual(self.browser.js(js), [["Guides", "true", "underline"], ["About", None, "none"]])
        self.browser.open("/", width=1280)
        self.assertEqual(self.browser.js(js), [["Guides", None, "none"], ["About", None, "none"]])

    # 3, the hero ----------------------------------------------------------------------------------------------------
    def test_the_hero_picture_sits_beside_the_words_on_a_wide_screen_only(self):
        js = """(() => { const i = document.querySelector('.hero-picture'), h = document.querySelector('.hero h1');
                 const r = i.getBoundingClientRect();
                 return {shown: getComputedStyle(i).display, file: i.currentSrc.split('/').pop(),
                         left: r.left, width: r.width, wordsRight: h.getBoundingClientRect().right}; })()"""
        for width in (1280, 1900):
            self.browser.open("/", width=width, height=1000, scale=2)
            self.browser.read_to_the_bottom()
            wide = self.browser.js(js)
            self.assertEqual((wide["shown"], wide["file"]), ("block", "hero-2x.webp"), "a sharp screen gets the 2x file")
            self.assertGreaterEqual(wide["left"], wide["wordsRight"], "on the right of the words")
            self.assertLessEqual(wide["width"], 560, "never stretched past its own size")
        self.browser.open("/", width=390, height=844, scale=2, phone=True)
        self.assertEqual(self.browser.js(js)["shown"], "none")

    def test_card_pictures_are_sharp_and_never_stretched(self):
        """On a sharp screen every card's picture is its 2x file, and no picture is ever shown bigger than the file
        behind it, at any width, on the home page or a guide."""
        js = """[...document.querySelectorAll('.card img')].map(i =>
                  [i.currentSrc.split('/').pop(), Math.round(i.getBoundingClientRect().width)])"""
        for path in ["/"] + [g["path"] for g in self.site.guides]:
            for width, scale, phone in ((1280, 1, False), (1900, 1, False), (1280, 2, False), (1900, 2, False),
                                        (1024, 1, False), (768, 1, False), (768, 2, False), (390, 2, True),
                                        (390, 3, True)):
                self.browser.open(path, width=width, height=1000, scale=scale, phone=phone)
                self.browser.read_to_the_bottom()
                pictures = self.browser.js(js)
                self.assertTrue(pictures, path)
                for file, shown in pictures:
                    where = f"{path} at {width} px x{scale}: {file} shown {shown} px wide"
                    self.assertRegex(file, r"^[\w-]+\.webp$", where)
                    real = 560 if file.endswith("-2x.webp") else 280
                    self.assertLessEqual(shown, real, f"{where}: stretched")
                    if scale == 2 and not phone:
                        self.assertTrue(file.endswith("-2x.webp"), where)
                        self.assertGreaterEqual(real, 1.5 * shown, f"{where}: soft on a sharp screen")
                    if scale == 2 and width >= 1024:
                        self.assertGreaterEqual(real, 2 * shown, f"{where}: two of the file's pixels to each of the page's")
                    if phone:
                        self.assertEqual(shown, 96, where)

    def test_a_first_visit_fetches_only_the_pictures_its_screen_needs(self):
        """A browser that has just started, so nothing is kept from an earlier page. A phone fetches the twelve small
        card pictures and never the hero's; a desktop screen fetches the small cards and the hero; a sharp desktop
        screen fetches the 2x files, and that is the heaviest the home page gets."""
        cards = sorted(self.site.products)
        visits = {"phone": (dict(width=390, height=844, scale=2, phone=True), "", None),
                  "desktop": (dict(width=1280, height=900), "", "hero.webp"),
                  "sharp desktop": (dict(width=1280, height=900, scale=2), "-2x", "hero-2x.webp")}
        for name, (screen, suffix, hero) in visits.items():
            with Browser(self.out) as browser:
                browser.open("/", **screen)
                browser.read_to_the_bottom()
                pictures = sorted(p for p in browser.fetched() if p.startswith("/assets/img/"))
                want = [f"/assets/img/cards/{key}{suffix}.webp" for key in cards] + ([f"/assets/img/{hero}"] if hero else [])
                self.assertEqual(pictures, sorted(want), name)
                asked = [p for p in browser.fetched() if p != "/favicon.ico"]
                self.assertEqual(len(asked), len(set(asked)), f"{name}: nothing is fetched twice")
                weight = sum((self.out / p.lstrip("/")).stat().st_size if p != "/" else
                             (self.out / "index.html").stat().st_size for p in set(asked))
                self.assertLessEqual(weight, 300 * 1024, f"{name}: {weight:,} bytes")

    # 5 and 6 --------------------------------------------------------------------------------------------------------
    def test_a_tick_box_ticks_when_its_line_is_tapped(self):
        self.browser.open("/getting-your-affairs-in-order/", width=390, height=844, scale=2, phone=True)
        ticked = self.browser.js("""(() => { const label = document.querySelector('.checklist label');
            const box = label.querySelector('input'); const before = box.checked;
            label.querySelector('span').click(); const after = box.checked;
            return [before, after, getComputedStyle(box).backgroundColor, box.getBoundingClientRect().width]; })()""")
        self.assertEqual(ticked, [False, True, GREEN, 24])
        self.assertEqual(self.browser.js("document.scripts.length - document.querySelectorAll("
                                         "'script[type=\"application/ld+json\"]').length"), 0, "and with no JavaScript")

    def test_a_guide_prints_as_its_checklist_black_on_white(self):
        boxes = """(s => [...document.querySelectorAll(s)].map(e => e.getClientRects().length))"""
        for g in self.site.guides:
            self.browser.open(g["path"], width=794, height=1123, print_media=True)
            for selector in (".site-header", "nav", ".cards", ".card", ".site-footer", ".print-tip", ".callout",
                             ".button", "img"):
                found = self.browser.js(f"{boxes}({selector!r})")
                self.assertTrue(found, f"{g['path']}: {selector}")
                self.assertEqual(set(found), {0}, f"{g['path']}: {selector} prints")
            ticks = self.browser.js(f"{boxes}('.checklist input')")
            self.assertGreater(len(ticks), 10)
            self.assertNotIn(0, ticks, "the tick boxes print")
            for selector in ("h1", ".answer", ".guide section:not(.help):not(.related) > h2", ".checklist span", ".sources li"):
                self.assertNotIn(0, self.browser.js(f"{boxes}({selector!r})"), f"{g['path']}: {selector} is missing")
            colours = self.browser.js("""(() => { const c = s => getComputedStyle(document.querySelector(s));
                return [c('body').backgroundColor, c('body').color, c('h1').color, c('.guide section > h2').color,
                        c('.checklist input').borderTopColor, c('.checklist span').color] })()""")
            self.assertEqual(colours, [WHITE, BLACK, BLACK, BLACK, BLACK, BLACK], g["path"])
            self.assertEqual(self.browser.js("document.documentElement.scrollWidth"), 794, g["path"])
        self.browser.ws.call("Emulation.setEmulatedMedia", media="")


if __name__ == "__main__":
    unittest.main()
