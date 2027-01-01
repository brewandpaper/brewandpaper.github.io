"""Tests for the design pass (prompt 17d, section 7) and the phone and laptop fixes after it (17e). Standard library
only:

    python -m unittest discover -s tests -v

`Design` reads what the build makes: the markup and the stylesheet that the layout rests on. `InABrowser` then measures
the real thing in a headless Chrome, Chromium or Edge (tests/browser.py): the colours a button computes to, where the
buttons sit, how wide the page and its lines are, how tall the home page is on a phone, and what prints. Where there is
no such browser those tests are skipped, and say so.
"""

import html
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
from test_site import (BUDGET_PAGE, CHART_PAGES, DEBT_PAGE, DIGIT_FONTS, EW_PAGE, FONTS, FUNERAL_PAGE, GUIDES, PAGES,
                       MONEY_FOUND_PAGE, MTD_PAGE, NO_CHECKLIST, OWN_PRINTABLE, PENSION_TAX_PAGE, PENSIONS_PAGE,
                       SAVINGS_PAGE, SCRIPTED, US_PAGE, VIDEO_PAGES,  # noqa: E402
                       Page, build_into)

GREEN, WHITE, BLACK = "rgb(47, 93, 80)", "rgb(255, 255, 255)", "rgb(0, 0, 0)"
BUTTON_CLASSES = {"button", "button-large", "button-small", "button-outline"}
SECTIONS = [   # 17d: three sections, in this order, each card with its kicker; 17e: each as long as its products
    ("if-anything-happens", "If anything happens", [
        ("What Exists Register", "End of life planner · spreadsheet"),
        ("If Anything Happens File", "End of life planner · fillable PDF"),
        ("Register and File set", "Both together"),
        ("If Anything Happens File, US edition", "End of life planner · US edition")]),
    ("money", "Money", [
        ("Money Kit", "Budget spreadsheet"),
        ("Paycheck Budget", "Paycheck budget · spreadsheet"),                   # 17zl
        ("Simple Budget", "Budget spreadsheet · beginners"),                    # 17f
        ("Savings Challenge Tracker", "Savings challenge spreadsheet"),
        ("Debt Payoff Tracker", "Debt payoff tracker · spreadsheet"),
        ("2027 Savings Challenge pack", "Savings challenges · printable"),
        ("Debt Payoff Colouring Pack", "Debt payoff tracker · printable"),
        ("Subscription Sort-Out", "Subscription tracker · printable")]),
    ("home-and-family", "Home and family", [
        ("Later-Life Move Planner", "Moving planner · later life"),
        ("Emergency Information Card", "Emergency contact card · printable"),
        ("Medication Tracker", "Medication tracker · printable"),               # 17f: was two lines at four across
        ("Meal Planner", "Meal planner · spreadsheet"),                         # 17zm
        ("Habit Tracker", "Habit tracker · spreadsheet"),                       # 17zj
        ("Wedding Planner", "Wedding planner · spreadsheet"),
        ("Book Tracker", "Book tracker · spreadsheet")]),                        # 17f
]
PRODUCTS = sum(len(cards) for _, _, cards in SECTIONS)        # 19
STRIPS = CHART_PAGES[:3]      # 17zj: the pages with the tracker's small strip
# 17a's guides are checklists, each with more than ten tick boxes; 17h's two explain a choice, and since 17i their
# lists are plain bullets. 17j's pensions guide is a checklist with HQ's seven, and its "Short of time?" line says
# "this list"
CHECKLISTS = [name for name in GUIDES if name not in (SAVINGS_PAGE, DEBT_PAGE, *NO_CHECKLIST)]
FEWEST_TICKS = {PENSIONS_PAGE: 7, BUDGET_PAGE: 9,    # 17o: Bills to plan for
                MONEY_FOUND_PAGE: 8}                   # 17v: What to write down
CALCULATOR = re.compile(r'<section class="(?:calculator|checker|video)".*?</section>', re.S)   # 17j, 17s: their own
                                                                                           # forms; 17x: the player


def offer(name: str) -> str:
    """What a guide's "Short of time?" line says its product does."""
    if name not in CHECKLISTS:
        return "does the working out for you"
    return {PENSIONS_PAGE: "has this list already laid out",                                # 17j
            FUNERAL_PAGE: "has space for your wishes already laid out",                     # 17o
            BUDGET_PAGE: "has these categories ready to fill in",
            MONEY_FOUND_PAGE: "has this list already laid out"}.get(name, "has this checklist already laid out")   # 17v
# 17f: the longest kicker that fits on one line at four across on a 1366 px screen ("End of life planner · fillable
# PDF", "Emergency contact card · printable"); no kicker may be longer. The browser test keeps the number honest
KICKER_MAX = 34
WHICH = [("Every account, pension and policy listed, with totals kept for you", "What Exists Register (spreadsheet)"),
         ("Who to call, where things are and your wishes, to type or print", "If Anything Happens File (PDF)"),
         ("Both, so the detail and the summary sit together", "Register and File set")]
# 17l section 5: the money section's table, each product named and linked to its listing (Share & Save)
WHICH_MONEY = [
    ("To know what's left each week, with bills, pots and a 15-minute Sunday check-in",
     "Money Kit (spreadsheet)", ["Money Kit"]),
    ("What's left this month on one tab, with no jargon", "Simple Budget (spreadsheet)", ["Simple Budget"]),
    ("To save towards something with a challenge that fills itself in",
     "Savings Challenge Tracker (spreadsheet), or the 2027 Savings Challenge pack to colour in on paper",
     ["Savings Challenge Tracker", "2027 Savings Challenge pack"]),
    ("To see your debt-free date and keep it true each month",
     "Debt Payoff Tracker (spreadsheet), or the Debt Payoff Colouring Pack on paper",
     ["Debt Payoff Tracker", "Debt Payoff Colouring Pack"]),
    ("To find every subscription and cancel one", "Subscription Sort-Out (printable)", ["Subscription Sort-Out"]),
    ("The Money Kit and both trackers together, for less than buying them one by one",      # 17zf1
     "Money bundle (spreadsheets), or the US and Global edition", ["Money bundle", "US and Global edition"])]
FACTS = ["Instant download from Etsy", "Works in Excel, Google Sheets or any PDF app", "Never asks for passwords"]
CARD = re.compile(r'<article class="card card-(\w+)">\n(.*?)</article>', re.S)


def ticked(g: dict) -> int:
    """How many tick boxes a guide has: the items of its lists, less those shown as plain bullets (17i)."""
    return sum(len(s.get("list", [])) for s in g["sections"] if s.get("style", "checklist") == "checklist")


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
                    self.assertEqual(tag, "button" if name in SCRIPTED and tag == "button" else "a", name)  # 17j, 17s
                    self.assertIn("button", classes, name)
                    self.assertLessEqual(classes, BUTTON_CLASSES, f"{name}: {classes}")
                    buttons += 1
        self.assertGreater(buttons, 30)
        for colour in ("green", "brown", "slate", "marmalade", "teal", "mulberry"):   # the family colour is the thin
                                                                                          # band only
            self.assertRegex(self.css, rf"\.card-{colour} \{{ border-top-color: var\(--[\w-]+\); \}}")

    # 3. the header ------------------------------------------------------------------------------------------------
    def test_the_header_has_a_shop_button_and_marks_where_you_are(self):
        for name, raw in self.raw.items():
            nav = raw[raw.index('<nav class="site-nav" aria-label="Main">'):raw.index("</nav>")]
            self.assertIn('<a class="button button-small" href="https://brewandpaper.etsy.com" rel="noopener">'
                          'Shop on Etsy</a>', nav, name)
            self.assertEqual(re.findall(r">([^<]+)</a>", nav), ["Guides", "For professionals", "About", "Shop on Etsy"], name)
            guides = '<a href="/#guides" aria-current="true">Guides</a>' in nav
            about = '<a href="/about/" aria-current="page">About</a>' in nav
            pros = '<a href="/for-professionals/" aria-current="page">For professionals</a>' in nav      # 17ze
            home = '<a class="logo" href="/" aria-current="page">' in raw
            # 17q: the free chart's page sits with the guides, in a guide's layout
            self.assertEqual((home, guides, pros, about),
                             (name == "index.html", name in GUIDES or name in CHART_PAGES,
                              name == "for-professionals/index.html", name == "about/index.html"), name)
            self.assertEqual(raw.count("aria-current="), 0 if name == "404.html" else 1, name)
        self.assertRegex(self.css, r"\.site-nav a\[aria-current\] \{ text-decoration: underline;")
        self.assertIn("--tap: 2.75rem;", self.css, "44 px at the usual text size")
        self.assertIn(".site-nav a { display: inline-flex; align-items: center; min-height: var(--tap); }", self.css)

    # 4. the home page ---------------------------------------------------------------------------------------------
    def test_the_home_hero_says_what_we_do_not_who_we_are(self):
        """17l section 3: the heading says what we make, with the tagline as a small label above it; the paragraph
        and the buttons stay. The picture is a clean crop of the register's Summary, readable at desktop width."""
        raw, page = self.raw["index.html"], self.pages["index.html"]
        self.assertEqual(page.headings["h1"], ["Calm spreadsheets and printables for life admin and money"])
        self.assertIn("<title>Calm life admin and money templates | Brew &amp; Paper</title>", raw)
        self.assertNotIn("Brew & Paper", page.headings["h1"][0])
        hero = raw[raw.index('<section class="hero">'):raw.index("</section>")]
        self.assertIn('<p class="hero-label">Life admin, one brew at a time</p>\n<h1>', hero)
        self.assertIn("<p class=\"hero-intro\">Calm, ready-made spreadsheets and fillable PDFs for the jobs that are easy "
                      "to put off: what you have, where it is, what you&#x27;d want, and where your money goes.</p>", hero)
        self.assertEqual(re.findall(r'<a class="([^"]+)" href="([^"]+)"[^>]*>([^<]+)</a>', hero),
                         [("button button-large", "https://brewandpaper.etsy.com", "Visit the shop on Etsy"),
                          ("button button-large button-outline", "/#guides", "Read the free guides")])
        picture = next(a for tag, a in Page(hero).tags if tag == "img")
        self.assertEqual(picture["srcset"], "/assets/img/hero.webp 560w, /assets/img/hero-2x.webp 1120w, "
                                            "/assets/img/hero-3x.webp 1680w")
        self.assertEqual((picture["width"], picture["height"]), ("560", "440"))
        self.assertNotIn("loading", picture, "17e: it shows on every screen now, in the first one, so it loads at once")
        self.assertEqual(picture["fetchpriority"], "high")
        self.assertEqual(picture["sizes"], "(min-width: 62rem) 30rem, (min-width: 37rem) 35rem, calc(100vw - 2rem)")
        self.assertLess(hero.index('<p class="hero-actions">'), hero.index('<img class="hero-picture"'),
                        "under the buttons where the hero is one column")
        self.assertIn("Summary tab on a laptop", picture["alt"])
        self.assertIn("If Anything Happens File", picture["alt"])
        self.assertEqual(build.image_size(self.out / "assets/img/hero.webp"), (560, 440))
        self.assertEqual(build.image_size(self.out / "assets/img/hero-2x.webp"), (1120, 880))
        self.assertEqual(build.image_size(self.out / "assets/img/hero-3x.webp"), (1680, 1320))
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        self.assertIn('SUMMARY = "website-screens/register-summary-laptop.png"', tool, "a clean render of the register")
        screens = (ROOT / "tools" / "render_screens.py").read_text(encoding="utf-8")
        self.assertIn('"register-summary-laptop": (REGISTER, "Summary", "A1:C15")', screens)
        self.assertIn("no gridlines, column letters, row numbers or sheet tabs", screens)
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

    def test_the_three_sections_and_their_cards_each_with_its_kicker(self):
        """17e: a section is as long as its products. The Subscription Sort-Out is a money tool, so it is in Money."""
        raw = self.raw["index.html"]
        sections = re.findall(r'<section class="family" id="([\w-]+)">\n<div class="wrap">\n<h2>([^<]+)</h2>\n(.*?)'
                              r'</section>', raw, re.S)
        self.assertEqual([(key, heading) for key, heading, _ in sections], [(k, h) for k, h, _ in SECTIONS])
        for (key, _, body), (_, _, want) in zip(sections, SECTIONS):
            cards = CARD.findall(body)
            self.assertIn('<div class="cards cards-4">', body, key)
            found = [(text_of(re.search(r"<h3>(.*?)</h3>", card).group(1)),
                      text_of(re.search(r'<p class="card-kicker">(.*?)</p>', card).group(1))) for _, card in cards]
            self.assertEqual(found, want, key)
        money = dict(SECTIONS[1][2])
        self.assertIn("Subscription Sort-Out", money)
        self.assertNotIn("Subscription Sort-Out", dict(SECTIONS[2][2]))
        self.assertEqual(len(self.site.products), PRODUCTS)
        for name, raw in self.raw.items():                       # a card anywhere has its kicker, above its name
            for _, card in CARD.findall(raw):
                self.assertRegex(card, r'<div class="card-text">\n<p class="card-kicker">[^<]+</p>\n<h3>', name)

    def test_no_kicker_is_longer_than_the_longest_that_fits_on_one_line_at_four_across(self):
        """17f: a kicker longer than the longest one that fits on one line at four across (KICKER_MAX characters,
        measured on a 1366 px screen) would take two lines there. The Medication Tracker's took two, and is now
        "Medication tracker · printable"."""
        long = {p["name"]: p["kicker"] for p in self.site.products.values() if len(p["kicker"]) > KICKER_MAX}
        self.assertEqual(long, {})
        self.assertEqual(self.site.products["medication-tracker"]["kicker"], "Medication tracker · printable")

    def test_every_card_has_the_same_four_parts_in_the_same_order(self):
        """What lines a row of cards up: each card is picture, words, one button, then the small links, in that
        order, and its words are kicker, name, format and sentence (a product still waiting for its sentence goes
        without). The cards of a row share their rows (subgrid): seven of them (17e), so each part starts on the
        same line across the row, with the button's block pushed to the bottom where a browser has no subgrid."""
        waiting = {p["name"] for p in self.site.products.values() if not p["outcome"]}
        cards = 0
        for name, raw in self.raw.items():
            for colour, card in CARD.findall(raw):
                cards += 1
                parts = re.findall(r'^<(img|div class="card-text"|p class="card-action"|div class="card-below")',
                                   card, re.M)
                self.assertEqual(parts, ["img", 'div class="card-text"', 'p class="card-action"',
                                         'div class="card-below"'], name)
                words = card[card.index('<div class="card-text">'):card.index('<p class="card-action">')]
                parts = [("card-kicker", ""), ("", "h3"), ("card-format", ""), ("card-outcome", "")]
                if text_of(re.search(r"<h3>(.*?)</h3>", card).group(1)) in waiting:
                    parts.pop()
                self.assertEqual(re.findall(r'<(?:p class="([\w-]+)"|(h3))', words), parts, name)
                action = re.search(r'<p class="card-action">(.*?)</p>', card, re.S).group(1)
                self.assertEqual(action.count("<a "), 1, f"{name}: one button")
                self.assertIn('<a class="button" href="https://brewandpaper.etsy.com/listing/', action, name)
                self.assertEqual(card.count('class="button"'), 1, name)
        # 17q: and the product's card on each free chart's page (17zb: three; 17zj: four)
        self.assertEqual(cards, PRODUCTS + sum(len(g.get("help", {}).get("products", [])) for g in self.site.guides) + len(CHART_PAGES))
        self.assertEqual(waiting, set(), "17f: HQ gave the Debt Payoff Tracker's sentence")
        self.assertIn("grid-template-rows: subgrid; grid-row: span 7; }", self.css)
        self.assertIn(".card-text { display: contents; }", self.css)
        self.assertIn(".card-action { margin-top: auto; }", self.css)
        for part in (".card-text .card-kicker", ".card-text h3"):                # 17e: no word left alone on a line
            self.assertRegex(self.css, rf"{re.escape(part)} \{{[^}}]*text-wrap: balance; \}}")

    def test_a_cards_other_editions_are_one_small_line(self):
        """17d: under the button, "Also:" and the other editions, then "Read the guide": not a stack of underlined
        links. 17e: with commas between them, and the guide on a line of its own."""
        raw = self.raw["index.html"]
        cards = {text_of(re.search(r"<h3>(.*?)</h3>", card).group(1)): card for _, card in CARD.findall(raw)}
        want = {"What Exists Register": "Also: family licence",
                "If Anything Happens File": "Also: family edition, professional edition",
                "If Anything Happens File, US edition": "Also: family edition",
                "Later-Life Move Planner": "Also: professional edition",
                "Money Kit": "Also: US and Global edition", "2027 Savings Challenge pack": "Also: US edition",
                "Simple Budget": "Also: $, £ or € edition"}                              # 17f
        for name, card in cards.items():
            also = re.search(r'<p class="card-also">(.*?)</p>', card, re.S)
            self.assertEqual(text_of(also.group(1)) if also else None, want.get(name), name)
            self.assertNotIn("card-more", card, name)
            below = card[card.index('<div class="card-below">'):]
            self.assertLessEqual(below.count("<p "), 2, name)
            for label in re.findall(r'aria-label="([^"]+)"', below):
                self.assertRegex(label, r": .+", name)
        self.assertNotRegex(raw, r">See the (family|professional)[^<]* on Etsy<")

    def test_no_also_item_starts_with_a_separator(self):
        """17e: "Also:" and its links are one block. "Also:" is in the first item, each comma ends the item before it,
        nothing sits between the items but a space, and an item's words never split, so however the line wraps no
        line starts with a dot or a comma. The guide is its own paragraph, under it."""
        items = 0
        for name, raw in self.raw.items():
            for _, card in CARD.findall(raw):
                below = card[card.index('<div class="card-below">'):]
                self.assertRegex(below, r'^<div class="card-below">\n(<p class="card-also">.*</p>\n)?'
                                        r'(<p class="card-guide"><a [^>]*>(Read the guide|Get the free chart)</a></p>\n)?</div>\n$', name)
                also = re.search(r'<p class="card-also">(.*?)</p>', below, re.S)
                if not also:
                    continue
                self.assertNotIn("aria-hidden", also.group(1), f"{name}: no drawn dot")
                parts = re.findall(r'<span class="also-item">(.*?)</span>', also.group(1), re.S)
                self.assertEqual(" ".join(f'<span class="also-item">{part}</span>' for part in parts), also.group(1),
                                 f"{name}: nothing between the items but a space")
                for i, part in enumerate(parts):
                    items += 1
                    words = text_of(part)
                    self.assertNotIn(words[0], build.SEPARATORS + " ", f"{name}: {words!r}")
                    self.assertTrue(words[0].isalpha(), f"{name}: {words!r}")
                    self.assertEqual(words.startswith("Also: "), i == 0, f"{name}: {words!r}")
                    self.assertEqual(words.endswith(","), i < len(parts) - 1, f"{name}: {words!r}")
                    self.assertEqual(part.count("<a "), 1, name)
        self.assertGreaterEqual(items, 7)
        self.assertIn(".also-item { white-space: nowrap; }", self.css)
        self.assertNotIn(".card-also span", self.css)

    def test_the_phone_card_rule_is_at_the_breakpoint(self):
        """17e: below 32.5rem (520 px) a card is one to a row with its picture the card's full width above its words.
        That is the stylesheet's first rule for a card; the rule that sets cards side by side starts at 32.5rem, the
        pictures' `sizes` say the same, and nothing draws the small picture beside the words any more."""
        self.assertEqual(build.PHONE, "32.5rem")
        self.assertEqual(self.css.count("@media (min-width: 32.5rem)"), 1)
        first, wider = self.css.split("@media (min-width: 32.5rem)")
        self.assertIn(".cards { display: grid; grid-template-columns: minmax(0, 1fr);", first)
        self.assertRegex(first, r"\.card \{[^}]*display: flex; flex-direction: column;")
        self.assertIn(".card img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover;", first)
        self.assertIn(".cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }", wider)
        self.assertNotIn("36rem", self.css, "the old breakpoint")
        self.assertNotRegex(self.css, r"(?<![\d.])6rem", "the small picture's column")
        self.assertNotIn("grid-row: 1 / span 3", self.css)
        self.assertEqual(build.CARD_SIZES, {
            "home": "(min-width: 75rem) 280px, (min-width: 62rem) 23vw, (min-width: 32.5rem) 46vw, calc(100vw - 2rem)",
            "guide": "(min-width: 32.5rem) 19rem, calc(100vw - 2rem)"})
        for name, page in self.pages.items():
            for tag, a in page.tags:
                if tag == "img" and "/cards/" in a.get("src", "") and "srcset" in a:          # 17zj: not a strip's
                    self.assertEqual(a["sizes"], build.CARD_SIZES["home" if name == "index.html" else "guide"], name)
                    self.assertEqual(a.get("loading"), "lazy", f"{name}: a card's picture loads as it's scrolled to")

    def test_the_links_down_the_page_are_a_2_by_2_grid_on_a_phone(self):
        first, wider = self.css.split("@media (min-width: 32.5rem)")
        self.assertIn(".jump .wrap { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));", first)
        self.assertRegex(first, r"\.jump a \{ display: flex; align-items: center; justify-content: center; "
                                r"min-height: var\(--tap\);")
        self.assertIn(".jump .wrap { display: flex; flex-wrap: wrap;", wider)

    def test_which_one_do_i_need_is_as_wide_as_the_container(self):
        rule = re.search(r"\.which \{([^}]*)\}", self.css).group(1)
        self.assertNotIn("max-width", rule)
        self.assertNotIn("52rem", self.css)

    def test_card_pictures_are_the_site_set_with_a_2x_file(self):
        """17d: no listing headline on a card's picture. Each comes from assets/img/cards, the preview part of its
        listing picture cut to 4:3, with a file twice the size in srcset. The old square listing pictures are gone.
        17l: and a file three times the size, for a phone's sharp screen."""
        self.assertFalse((ROOT / "assets" / "img" / "products").exists())
        self.assertFalse((self.out / "assets" / "img" / "products").exists())
        for key in self.site.products:
            self.assertEqual(build.image_size(self.out / f"assets/img/cards/{key}.webp"), (280, 210), key)
            self.assertEqual(build.image_size(self.out / f"assets/img/cards/{key}-2x.webp"), (560, 420), key)
            self.assertEqual(build.image_size(self.out / f"assets/img/cards/{key}-3x.webp"), (840, 630), key)
        files = sorted(p.name for p in (self.out / "assets/img/cards").iterdir())
        self.assertEqual(files, sorted(f"{k}{s}.webp" for k in self.site.products for s in ("", "-2x", "-3x")))
        seen, strips = 0, []
        for name, page in self.pages.items():
            for tag, a in page.tags:
                if tag != "img" or "/cards/" not in a.get("src", ""):
                    continue
                if "srcset" not in a:                       # 17zj: the strip's small picture, at one size
                    strips.append(name)
                    self.assertEqual((a["src"], a["width"], a["height"]),
                                     ("/assets/img/cards/savings-challenge-tracker.webp", "280", "210"), name)
                    continue
                seen += 1
                m = re.fullmatch(r"/assets/img/cards/([\w-]+)\.webp", a["src"])
                self.assertTrue(m and m.group(1) in self.site.products, f"{name}: {a['src']}")
                self.assertEqual(a["srcset"], f"{a['src']} 280w, /assets/img/cards/{m.group(1)}-2x.webp 560w, "
                                              f"/assets/img/cards/{m.group(1)}-3x.webp 840w", name)
                self.assertEqual((a["width"], a["height"]), ("280", "210"), name)
                self.assertTrue(a.get("sizes"), name)
                self.assertNotRegex(a["alt"], r"(?i)listing picture|above the words", f"{name}: {a['alt']}")
        self.assertGreaterEqual(seen, PRODUCTS)
        self.assertEqual(sorted(strips), sorted(STRIPS))
        for name, page in self.pages.items():
            for tag, a in page.tags:
                if tag == "img" and "logo" not in a["src"]:
                    self.assertRegex(a["src"], r"^/assets/img/(cards/[\w-]+|charts/[\w-]+|covers/[\w-]+|hero|video/[\w-]+-640)\.webp$", name)
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        self.assertIn("card_files(image.crop((left, 0, left + width, top)), folder, key)", tool, "only the part above "
                                                                                              "the band")

    def test_which_one_do_i_need_is_a_real_table_under_the_first_section(self):
        raw = self.raw["index.html"]
        first = raw[raw.index('<section class="family" id="if-anything-happens">'):raw.index('<section class="family" '
                                                                                          'id="money">')]
        self.assertLess(first.index('<div class="cards cards-4">'), first.index('<div class="which">'))
        box = first[first.index('<div class="which">'):]
        self.assertIn('<h3 id="which-if-anything-happens">Which one do I need?</h3>', box)
        self.assertIn('<table aria-labelledby="which-if-anything-happens">', box)
        self.assertEqual(re.findall(r'<th scope="col">([^<]+)</th>', box), ["If you want…", "Choose"])
        self.assertEqual(re.findall(r'<tr><th scope="row">([^<]+)</th><td>([^<]+)</td></tr>', box), WHICH)
        self.assertIn("<p>In the US? The US edition of the file is written for US paperwork and prints on US Letter.</p>",
                      box)
        self.assertEqual(raw.count("<table"), 2, "17l: and one under the money cards")

    def test_the_money_section_has_its_own_which_one_table_with_linked_names(self):
        """17l section 5: below the money cards, the products named in each row link to their listings, the
        Share & Save way (brewandpaper.etsy.com/listing/<number>)."""
        raw = self.raw["index.html"]
        money = raw[raw.index('<section class="family" id="money">'):raw.index('<section class="family" '
                                                                               'id="home-and-family">')]
        self.assertLess(money.rindex("</article>"), money.index('<div class="which">'), "below the cards")
        box = money[money.index('<div class="which">'):]
        self.assertIn('<h3 id="which-money">Which one do I need?</h3>', box)
        self.assertIn('<table aria-labelledby="which-money">', box)
        self.assertEqual(re.findall(r'<th scope="col">([^<]+)</th>', box), ["If you want…", "Choose"])
        rows = re.findall(r'<tr><th scope="row">(.*?)</th><td>(.*?)</td></tr>', box)      # 17zf1: "check-in" in its span
        self.assertEqual(len(rows), len(WHICH_MONEY))
        listings = self.site.links["listings"]
        for (want, choose), (want_text, choose_text, names) in zip(rows, WHICH_MONEY):
            self.assertEqual(text_of(want), want_text)
            self.assertEqual(text_of(choose), choose_text)
            links = re.findall(r'<a href="([^"]+)" rel="noopener">([^<]+)</a>', choose)
            self.assertEqual([n for _, n in links], names, want_text)
            for href, name in links:
                self.assertRegex(href, r"^https://brewandpaper\.etsy\.com/listing/(\d{10})$", name)
                self.assertIn(href.rsplit("/", 1)[1], listings.values(), name)
        self.assertNotIn("<p>", box, "no line under this one")

    # 5. guides ----------------------------------------------------------------------------------------------------
    def test_checklist_items_are_real_tick_boxes_with_labels(self):
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            raw = self.raw[name]
            items = ticked(g)
            if name in CHECKLISTS:
                self.assertGreaterEqual(items, FEWEST_TICKS.get(name, 11), name)
            else:
                self.assertEqual(items, 0, f"{name}: 17i, an explainer's lists are plain bullets")
            lists = re.findall(r'<ul class="checklist">\n(.*?)</ul>', raw, re.S)
            lines = [line for block in lists for line in block.strip().split("\n")]
            self.assertEqual(len(lines), items, name)
            for line in lines:
                self.assertRegex(line, r'^<li><label><input type="checkbox"> <span>.+</span></label></li>$', name)
            self.assertEqual(raw.count('<input type="checkbox">'), items, f"{name}: a tick box for every item")
            rest = CALCULATOR.sub("", raw)              # 17j: the calculator's fields are its own, on the debt guide
            self.assertEqual(rest.count("<input"), items, name)
            self.assertNotIn("<form", rest, name)
            self.assertEqual(rest != raw, name in SCRIPTED or name in VIDEO_PAGES, name)     # 17x: the player
        for name in ("index.html", "about/index.html", "404.html"):
            self.assertNotIn("<input", self.raw[name], name)
        self.assertNotIn(".checklist li::before", self.css, "the drawn squares that only looked tickable are gone")
        self.assertRegex(self.css, r"\.checklist label \{[^}]*min-height: var\(--tap\);")
        self.assertIn(".checklist input:checked { background: var(--green); }", self.css)

    def test_each_guide_says_it_prints_and_offers_help_early(self):
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            raw, page = self.raw[name], self.pages[name]
            tip = '<p class="print-tip">Or print this whole page: use Print in your browser&#x27;s menu.</p>'  # 17n
            if name in OWN_PRINTABLE:                # 17s: HQ's print line in its place, and no product to offer
                self.assertNotIn(tip, raw, name)
                self.assertLess(raw.index('<p class="byline">'), raw.index('<p class="print-line">'), name)
                self.assertNotIn('class="callout"', raw, name)
                self.assertNotIn('class="help"', raw, name)
                continue
            if name in NO_CHECKLIST:                 # 17v: a product, but no print tip and no "Short of time?" line
                self.assertNotIn(tip, raw, name)
                self.assertNotIn('class="callout"', raw, name)
                self.assertNotIn('class="print-line"', raw, name)
                self.assertIn('<section class="help" id="help">', raw, name)
                continue
            self.assertEqual(raw.count(tip), 1, name)
            self.assertLess(raw.index('<p class="answer">'), raw.index(tip), name)
            self.assertLess(raw.index(tip), raw.index('<nav class="toc"'), name)
            product = self.site.products[g["help"]["products"][0]]
            callout = re.search(r'<p class="callout">(.*?)</p>', raw, re.S)
            self.assertTrue(callout, name)
            self.assertLess(raw.index("</nav>", raw.index('<nav class="toc"')), callout.start(), "after On this page")
            first = re.search(r'<section (?!class="(?:video|free-charts)")', raw).start()     # 17x, 17zb: both sit above the tip
            self.assertLess(callout.start(), first, f"{name}: before the first section")
            said = text_of(callout.group(1))
            comma = "," if "," in product["name"] else ""
            self.assertTrue(said.startswith(f"Short of time? Our {product['name']}{comma} {offer(name)}. "
                                            f"{product['links'][0]['label']}"), said)
            self.assertIn(f'href="{self.site.etsy(product["links"][0]["key"])}"', callout.group(1), name)
            self.assertIn('<section class="help" id="help">', raw, f"{name}: the full card stays at the bottom")
            self.assertNotIn("<button", CALCULATOR.sub("", raw), f"{name}: a print button would need JavaScript")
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
                # right beside the cards, but for the celebrant's quote, which 17o puts just above them
                between = help_section[help_section.index(line) + len(line):help_section.index('<div class="cards">')]
                between = re.sub(r'<h3 class="quote-heading">.*?</figure>', "", between, flags=re.S)
                self.assertEqual(between.strip(), "", f"{name}: right beside the cards")

    def test_the_print_stylesheet_hides_the_site_and_keeps_the_tick_boxes(self):
        block = print_block(self.css)
        hidden = [sel for sel, body in css_rules(block) if re.search(r"display:\s*none", body)]
        self.assertEqual(len(hidden), 1)
        gone = {s.strip() for s in hidden[0].split(",")}
        for selector in (".site-header", "nav", ".cards", ".card", ".site-footer", ".print-tip", ".callout",
                         ".calculator"):                       # 17j: a form to type in is for the screen
            self.assertIn(selector, gone, selector)
        self.assertFalse(any("checklist" in s and "checklist-pdf" not in s for s in gone), "the tick boxes print")
        self.assertIn(".checklist-pdf", gone, "17l: the button to the printable PDF is for the screen")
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
            for name in ("content", "templates", "assets", build.AS_THEY_ARE):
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
  const down = e => e && e.getClientRects().length ? Math.round(e.getBoundingClientRect().top + scrollY) : null;
  const c = card.getBoundingClientRect(), b = card.querySelector('.card-action .button').getBoundingClientRect();
  const i = card.querySelector('img').getBoundingClientRect(), kicker = card.querySelector('.card-kicker');
  const words = document.createRange();
  words.selectNodeContents(kicker);            // one box for each line of the kicker's words
  return {name: card.querySelector('h3').textContent, top: Math.round(c.top + scrollY), left: Math.round(c.left),
          width: Math.round(c.width), height: Math.round(c.height),
          buttonTop: Math.round(b.top + scrollY), buttonBottom: Math.round(b.bottom + scrollY),
          buttonLeft: Math.round(b.left), picture: Math.round(i.width), pictureLeft: Math.round(i.left),
          pictureTop: Math.round(i.top + scrollY), pictureBottom: Math.round(i.bottom + scrollY),
          kickerTop: down(kicker), kickerLines: new Set([...words.getClientRects()].map(r => Math.round(r.top))).size,
          titleTop: down(card.querySelector('h3')), formatTop: down(card.querySelector('.card-format')),
          outcomeTop: down(card.querySelector('.card-outcome')), belowTop: down(card.querySelector('.card-below'))};
}))
"""
ALSO = """
[...document.querySelectorAll('.card')].map(card => {
  // the small links under a card's button, as the lines a reader sees
  const linesOf = el => {
    const chars = [], range = document.createRange();
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      for (let i = 0; i < node.length; i++) {
        range.setStart(node, i); range.setEnd(node, i + 1);
        const box = range.getClientRects()[0];
        if (box) chars.push({ch: node.data[i], x: box.left, y: (box.top + box.bottom) / 2});
      }
    }
    chars.sort((a, b) => a.y - b.y);
    const lines = [];
    let last = null;
    for (const c of chars) {
      if (last === null || c.y - last > 8) lines.push([]);
      lines[lines.length - 1].push(c);
      last = c.y;
    }
    return lines.map(line => line.sort((a, b) => a.x - b.x).map(c => c.ch).join('').trim()).filter(line => line);
  };
  const also = card.querySelector('.card-also'), guide = card.querySelector('.card-guide');
  return {name: card.querySelector('h3').textContent, lines: also ? linesOf(also) : [],
          alsoBottom: also ? also.getBoundingClientRect().bottom : null,
          guideTop: guide ? guide.getBoundingClientRect().top : null, guideLines: guide ? linesOf(guide) : []};
})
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


CONTRAST = """(() => {
  const parse = c => { const m = c.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
                       const p = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number);
                       return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
                               return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const over = (top, under) => [0, 1, 2].map(i => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
  const behind = el => { const layers = [];
    for (let e = el; e; e = e.parentElement) { const c = parse(getComputedStyle(e).backgroundColor);
      if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break; } }
    let base = [255, 255, 255, 1]; for (const c of layers.reverse()) base = over(c, base); return base; };
  const found = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const st = getComputedStyle(el), r = el.getBoundingClientRect();
    if (st.display === 'none' || st.visibility === 'hidden' || r.width === 0 || r.height === 0) continue;
    const back = behind(el), fore = over(parse(st.color), back);
    const [hi, lo] = [lum(fore), lum(back)].sort((a, b) => b - a);
    const size = parseFloat(st.fontSize), weight = parseInt(st.fontWeight, 10);
    found.push({what: el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : ''),
                words: el.textContent.trim().slice(0, 40), ratio: (hi + 0.05) / (lo + 0.05),
                large: size >= 24 || (size >= 18.66 && weight >= 700)});
  }
  return found; })()"""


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
        return ["/"] + [g["path"] for g in self.site.guides] + ["/for-professionals/", "/about/", "/404.html"]

    @staticmethod
    def rows(grid: list[dict]) -> list[list[dict]]:
        """A grid's cards as the rows they sit in, top to bottom."""
        return [[c for c in grid if c["top"] == top] for top in sorted({c["top"] for c in grid})]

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
        self.assertEqual([len(g) for g in grids], [len(cards) for _, _, cards in SECTIONS])
        for grid in grids:
            rows = self.rows(grid)
            self.assertEqual([len(row) for row in rows], [4] * (len(grid) // 4) + [len(grid) % 4] * bool(len(grid) % 4),
                             "four across at 1280 px, and a section is as long as its products (17e)")
            for row in rows:
                self.assertEqual(len({c["buttonTop"] for c in row}), 1, f"the buttons' tops: {row}")
                self.assertEqual(len({c["buttonBottom"] for c in row}), 1, f"and their bottoms: {row}")
                self.assertEqual({c["buttonBottom"] - c["buttonTop"] for c in row}, {44}, "each button's words fit one line")
            self.assertEqual(len({c["width"] for c in grid}), 1)
        for width in (1024, 1100, 1199):                 # four across from a tablet on its side: a long button may
            self.browser.open("/", width=width)          # take two lines, and then the row's buttons all grow
            for grid in self.browser.js(ROWS):
                for row in self.rows(grid):
                    self.assertLessEqual(len(row), 4, f"four across at {width} px")
                    self.assertEqual(len({(c["buttonTop"], c["buttonBottom"]) for c in row}), 1, f"{width} px: {row}")
                self.assertEqual(len(self.rows(grid)[0]), min(4, len(grid)), f"{width} px")
        for width in (520, 600, 768, 900):                                   # two across from 520 px (17e) to a tablet
            self.browser.open("/", width=width)
            for grid in self.browser.js(ROWS):
                rows = self.rows(grid)
                self.assertEqual([len(row) for row in rows], [2] * (len(grid) // 2) + [1] * (len(grid) % 2), f"{width} px")
                for row in rows:
                    self.assertEqual(len({(c["buttonTop"], c["buttonBottom"]) for c in row}), 1, f"{width} px: {row}")
        for g in self.site.guides:                     # and a guide's own cards, two across (/money/ has three: 17g)
            self.browser.open(g["path"], width=1280)
            for grid in self.browser.js(ROWS):
                for row in self.rows(grid):
                    self.assertLessEqual(len(row), 2, g["path"])
                    self.assertEqual(len({c["buttonTop"] for c in row}), 1, g["path"])

    def test_a_row_of_cards_lines_up_its_words(self):
        """17e: a kicker or a name that takes two lines no longer pushes its own card's words down past its
        neighbours'. Across a row every kicker starts on one line, and so does every name, format, sentence, button
        and block of small links. The two kickers HQ shortened fit one line when four cards sit side by side."""
        for width in (768, 1024, 1280, 1900):
            self.browser.open("/", width=width, height=1000)
            for grid in self.browser.js(ROWS):
                for row in self.rows(grid):
                    for part in ("pictureTop", "kickerTop", "titleTop", "formatTop", "buttonTop", "belowTop"):
                        self.assertEqual(len({c[part] for c in row}), 1, f"{width} px, {part}: {[c['name'] for c in row]}")
                    sentences = {c["outcomeTop"] for c in row if c["outcomeTop"] is not None}
                    self.assertLessEqual(len(sentences), 1, f"{width} px: {[c['name'] for c in row]}")
        for width in (1280, 1900):
            self.browser.open("/", width=width, height=1000)
            lines = {c["name"]: c["kickerLines"] for grid in self.browser.js(ROWS) for c in grid}
            self.assertEqual((lines["2027 Savings Challenge pack"], lines["Later-Life Move Planner"]), (1, 1), width)
            self.assertEqual(lines["Debt Payoff Tracker"], 1, width)

    def test_every_kicker_is_one_line_at_four_across_on_a_1366_px_screen(self):
        """17f: HQ's check, every kicker at four across on a 1366 px wide screen. None wraps, and the longest is
        KICKER_MAX characters, the limit the static test holds every kicker to."""
        self.browser.open("/", width=1366, height=768)
        grids = self.browser.js(ROWS)
        cards = {c["name"]: c["kickerLines"] for grid in grids for c in grid}
        self.assertEqual(len(cards), PRODUCTS)
        self.assertEqual({name: lines for name, lines in cards.items() if lines != 1}, {})
        self.assertTrue(all(len(self.rows(grid)[0]) == min(4, len(grid)) for grid in grids), "four across")
        kickers = [kicker for _, _, section in SECTIONS for _, kicker in section]
        self.assertEqual(max(len(k) for k in kickers), KICKER_MAX)

    def test_under_600_px_a_cards_picture_is_a_2_by_1_strip_from_its_top_left(self):
        """17f: on screens under 600 px wide each card's picture shows as a 2:1 crop from its top-left corner, where
        the page's or the tab's heading is, so a phone's page is shorter; from 600 px it's the whole 4:3 picture. The
        files don't change: the same 4:3 picture, cut by the page (object-fit: cover)."""
        js = """[...document.querySelectorAll('main .card img')].map(i => {
                  const r = i.getBoundingClientRect(), s = getComputedStyle(i);
                  return [r.width, r.height, s.objectFit, s.objectPosition, i.getAttribute('width') /
                          i.getAttribute('height')];      // the file's own size, which a lazy picture may not have yet
                })"""
        for path in ("/", "/money/"):
            for width in (320, 360, 390, 519, 520, 599, 600, 768, 1366):
                self.browser.open(path, width=width, height=844, scale=2 if width < 600 else 1, phone=width < 520)
                pictures = self.browser.js(js)
                self.assertTrue(pictures, f"{path} at {width} px")
                for w, h, fit, position, natural in pictures:
                    where = f"{path} at {width} px: {w:.1f} by {h:.1f}"
                    self.assertEqual(fit, "cover", where)
                    self.assertAlmostEqual(natural, 4 / 3, delta=0.01, msg=where)
                    if width < 600:
                        self.assertAlmostEqual(h, w / 2, delta=1, msg=where)
                        self.assertEqual(position, "0% 0%", f"{where}: from the top-left corner")
                    else:
                        self.assertAlmostEqual(h, w * 3 / 4, delta=1, msg=where)

    def test_a_phones_card_has_its_picture_on_top_the_cards_full_width(self):
        """17e: below 520 px, one card to a row, its picture as wide as the card (inside the card's own edges) and its
        words under it; from 520 px, two across. The same on every guide, which reuses the cards."""
        seen = 0
        for path in ["/"] + [g["path"] for g in self.site.guides if g.get("help")]:      # 17s: a guide may have none
            for width in (320, 360, 390, 519):
                self.browser.open(path, width=width, height=844, scale=2, phone=True)
                for grid in self.browser.js(ROWS):
                    self.assertEqual(len(self.rows(grid)), len(grid), f"{path} at {width} px: one card to a row")
                    for c in grid:
                        seen += 1
                        where = f"{path} at {width} px: {c['name']}"
                        self.assertEqual(c["width"], width - 32, where)
                        self.assertEqual((c["picture"], c["pictureLeft"]), (c["width"] - 2, c["left"] + 1), where)
                        self.assertEqual(c["picture"], width - 34, f"{where}: not a small picture beside the words")
                        self.assertGreaterEqual(c["kickerTop"], c["pictureBottom"], f"{where}: the words are under it")
                        self.assertLess(c["pictureTop"], c["kickerTop"], where)
                        self.assertGreater(c["buttonTop"], c["formatTop"], where)
                        self.assertEqual(c["buttonLeft"], c["left"] + 17, f"{where}: the button is the card's width too")
        self.assertEqual(seen, 4 * (PRODUCTS + sum(len(g.get("help", {}).get("products", [])) for g in self.site.guides)))
        self.browser.open("/", width=520, height=844)
        for grid in self.browser.js(ROWS):
            self.assertEqual(len(self.rows(grid)[0]), 2, "two across from 520 px")
        self.browser.open("/", width=390, height=844, scale=2, phone=True)
        shown = self.browser.js("[...document.querySelectorAll('.card-outcome')].map(e => getComputedStyle(e).display)")
        self.assertEqual(set(shown), {"none"}, "the phone's card leaves the sentence out")
        self.browser.open("/", width=1280)
        shown = self.browser.js("[...document.querySelectorAll('.card-outcome')].map(e => getComputedStyle(e).display)")
        self.assertEqual(set(shown), {"block"})

    def test_the_also_line_wraps_as_one_block_at_every_width(self):
        """17e, on Dom's phone (360 px) and his laptop (1,900 px) alike: "Also:" and its links are one block, no line of
        it starts with a separator, a line ends only after a comma, and "Read the guide" is on its own line under it."""
        def also(on):          # 17zi: a link can be on its guide's card and not on the home page's
            more = {p["name"]: [link["short"] for link in p["links"][1:] if link.get("only_on", on) == on]
                    for p in self.site.products.values()}
            return {name: "Also: " + ", ".join(shorts) for name, shorts in more.items() if shorts}

        seen = two_lines = 0
        for path in ["/"] + [g["path"] for g in self.site.guides]:
            want = also("home" if path == "/" else "guide")
            for width, phone in ((320, True), (360, True), (390, True), (520, False), (768, False), (1024, False),
                                 (1280, False), (1366, False), (1900, False)):
                self.browser.open(path, width=width, height=900, scale=2 if phone else 1, phone=phone)
                for card in self.browser.js(ALSO):
                    where = f"{path} at {width} px: {card['name']}: {card['lines']}"
                    self.assertEqual(bool(card["lines"]), card["name"] in want, where)
                    if card["lines"]:
                        seen += 1
                        two_lines += len(card["lines"]) == 2
                        self.assertEqual(" ".join(card["lines"]), want[card["name"]], where)
                        self.assertLessEqual(len(card["lines"]), 2, where)
                        for line in card["lines"]:
                            self.assertTrue(line[0].isalpha(), f"{where}: a line starts with a separator")
                            self.assertNotIn(line[0], build.SEPARATORS, where)
                        for line in card["lines"][:-1]:
                            self.assertTrue(line.endswith(","), f"{where}: a line breaks only after a comma")
                        self.assertFalse(card["lines"][-1].endswith(","), where)
                    if card["guideTop"] is not None:
                        own = "Get the free chart" if card["name"] == "Habit Tracker" else "Read the guide"       # 17zk
                        self.assertEqual(card["guideLines"], [own], where)
                        if card["alsoBottom"] is not None:
                            self.assertGreaterEqual(card["guideTop"], card["alsoBottom"] - 0.5,
                                                    f"{where}: the guide is on its own line, under")
        self.assertGreater(seen, 60)
        self.assertGreater(two_lines, 0, "some width wraps the three links, and it wraps cleanly")

    def test_the_links_down_the_page_are_2_by_2_on_a_phone(self):
        js = """[...document.querySelectorAll('.jump a')].map(a => { const r = a.getBoundingClientRect();
                return [a.textContent, Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; })"""
        for width in (320, 360, 390, 519):
            self.browser.open("/", width=width, height=844, scale=2, phone=True)
            links = self.browser.js(js)
            self.assertEqual([link[0] for link in links], ["If anything happens", "Money", "Home and family", "Free guides"])
            lefts, tops = sorted({link[1] for link in links}), sorted({link[2] for link in links})
            self.assertEqual((len(lefts), len(tops)), (2, 2), f"{width} px: {links}")
            self.assertEqual([(link[1], link[2]) for link in links],
                             [(lefts[0], tops[0]), (lefts[1], tops[0]), (lefts[0], tops[1]), (lefts[1], tops[1])])
            self.assertEqual(len({link[3] for link in links}), 1, f"{width} px: the four are one width")
            self.assertAlmostEqual(links[0][3], (width - 32 - 8) / 2, delta=1, msg=f"{width} px: each fills its half")
            for link in links:
                self.assertGreaterEqual(link[4], 44, f"{width} px: {link}")
            self.assertEqual(links[0][4], links[1][4], f"{width} px: a row's two are one height")
            self.assertEqual(links[2][4], links[3][4], f"{width} px")
        self.browser.open("/", width=768)
        self.assertEqual(len({link[2] for link in self.browser.js(js)}), 1, "one line from a tablet up")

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
    def test_the_home_page_on_a_phone_is_as_tall_as_its_cards_and_no_taller(self):
        """17d held the home page under 6,000 px at 390 px wide, with a small picture beside each card's words; 17e put
        each picture on top at the card's full width (a card about 530 px, the page 9,845 px with 13). HQ dropped the
        6,000 px target in 17f and made the pictures 2:1 strips under 600 px: at 360 px a card is now at most 428 px
        (it was 510) and the page 9,336 px with 15 cards (it was 9,597 with 13). What's held: a card is under 460 px
        at 360 and 390 px, a guide in the list under 200 px, and everything else under 2,800 px (17h: it was 2,660 px at
        360 px with seven guides), so the page grows by a card for each new product, a line for each new guide and by
        nothing else. 17l added the story and the money section's table, each held to its own height, and the small
        label above the heading and the three From lines, about 110 px, so everything else is under 2,900 px."""
        guide_list = "[...document.querySelectorAll('.guide-list li')].map(e => e.getBoundingClientRect().height)"
        for width in (360, 390):
            self.browser.open("/", width=width, height=844, scale=2, phone=True)
            cards = [c["height"] for grid in self.browser.js(ROWS) for c in grid]
            self.assertEqual(len(cards), PRODUCTS)
            self.assertLess(max(cards), 460, f"{width} px")
            guides = self.browser.js(guide_list)
            self.assertEqual(len(guides), len(GUIDES))
            self.assertLess(max(guides), 200, f"{width} px")
            whole = self.browser.js("document.querySelector('.guide-list').getBoundingClientRect().height")
            story = self.browser.js("document.querySelector('.story').getBoundingClientRect().height")
            table = self.browser.js("document.querySelectorAll('.which')[1].getBoundingClientRect().height")
            self.assertLess(story, 600, f"{width} px: the story")
            # 17zf: 900 (it was 800), for the money bundles' row, about 120 px on a phone
            self.assertLess(table, 900, f"{width} px: the money section's table")
            # 17q: 2,960 since the money section's line for the free chart (about 40 px on a phone); 17zb: 3,000, as
            # that line names all three charts; 17ze1: 3,100, for the line to the page for professionals (113 px at 360 px)
            # 17zj: 3,200, for Home and family's own line for the free habit chart
            # 17zl: 3,250, for the space between one more card and the next (24 px)
            # 17zg: the New Year line, while home.json has it, is held to its own height, so the rest keeps its limit
            new_year = self.browser.js("document.querySelector('.new-year')?.getBoundingClientRect().height ?? 0")
            self.assertLess(new_year, 165, f"{width} px: the New Year line")     # 17zj: five lines, with its fourth link; was 110
            sale = self.browser.js("document.querySelector('.sale')?.getBoundingClientRect().height ?? 0")
            self.assertLess(sale, 150, f"{width} px: the January Sale's strip")          # 17zl: held to its own height too
            self.assertLess(self.browser.page_height() - sum(cards) - whole - story - table - new_year - sale, 3250, f"{width} px")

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
        pros = ["For professionals", None, "none"]                                                # 17ze
        self.browser.open("/about/", width=1280)
        self.assertEqual(self.browser.js(js), [["Guides", None, "none"], pros, ["About", "page", "underline"]])
        self.browser.open("/money/", width=1280)
        self.assertEqual(self.browser.js(js), [["Guides", "true", "underline"], pros, ["About", None, "none"]])
        self.browser.open("/", width=1280)
        self.assertEqual(self.browser.js(js), [["Guides", None, "none"], pros, ["About", None, "none"]])
        self.browser.open("/for-professionals/", width=1280)
        self.assertEqual(self.browser.js(js), [["Guides", None, "none"], ["For professionals", "page", "underline"],
                                               ["About", None, "none"]])

    # 3, the hero ----------------------------------------------------------------------------------------------------
    def test_the_hero_picture_sits_beside_the_words_or_under_the_buttons(self):
        """17d: beside the words on a wide screen. 17e: on a phone, under the buttons at the page's full width, where
        it used to be hidden; never bigger than the file behind it."""
        js = """(() => { const i = document.querySelector('.hero-picture'), h = document.querySelector('.hero h1');
                 const r = i.getBoundingClientRect(), b = document.querySelector('.hero-actions').getBoundingClientRect();
                 return {shown: getComputedStyle(i).display, file: i.currentSrc.split('/').pop(), left: r.left,
                         top: r.top, width: r.width, wordsRight: h.getBoundingClientRect().right,
                         buttonsBottom: b.bottom}; })()"""
        for width in (1280, 1900):
            self.browser.open("/", width=width, height=1000, scale=2)
            wide = self.browser.js(js)
            self.assertEqual((wide["shown"], wide["file"]), ("block", "hero-2x.webp"), "a sharp screen gets the 2x file")
            self.assertGreaterEqual(wide["left"], wide["wordsRight"], "on the right of the words")
            self.assertLess(wide["top"], wide["buttonsBottom"], "beside them, not under")
            self.assertEqual(wide["width"], 480, "30rem, so the hero is short enough for a laptop's first screen")
        for width in (320, 360, 390):
            self.browser.open("/", width=width, height=844, scale=2, phone=True)
            phone = self.browser.js(js)
            self.assertEqual((phone["shown"], phone["file"]), ("block", "hero-2x.webp"), width)
            self.assertGreaterEqual(phone["top"], phone["buttonsBottom"], f"{width} px: under the buttons")
            self.assertEqual((phone["left"], phone["width"]), (16, width - 32), f"{width} px: the page's full width")
        for width in (600, 768, 900):
            self.browser.open("/", width=width, height=1000)
            tablet = self.browser.js(js)
            self.assertEqual((tablet["shown"], tablet["width"]), ("block", min(560, width - 48)),
                             f"{width} px: its own size, no bigger")
            self.assertGreaterEqual(tablet["top"], tablet["buttonsBottom"], width)

    def test_the_three_facts_show_in_a_laptops_first_screen(self):
        """17e: the hero is short enough for the strip of three facts to show without scrolling on a 1366 by 768 and
        a 1920 by 1080 screen. A browser's own bars and the taskbar take up to about 150 px of the screen's height.
        17l: the heading is longer, with a label above it, so it's 2.8rem at most, and the hero still 440 px or less."""
        js = """(() => { const f = document.querySelector('.facts').getBoundingClientRect();
                 return [Math.round(f.bottom), innerHeight, Math.round(document.querySelector('.hero')
                         .getBoundingClientRect().height)]; })()"""
        for width, height in ((1366, 768), (1920, 1080), (1900, 1080), (1280, 800)):
            self.browser.open("/", width=width, height=height - 150)
            bottom, view, hero = self.browser.js(js)
            self.assertEqual(view, height - 150)
            self.assertLessEqual(bottom, view, f"{width} by {height}: the facts end at {bottom} px")
            self.assertLessEqual(hero, 440, f"{width} by {height}")

    def test_which_one_do_i_need_fills_the_container(self):
        """Both tables (17l: one under the money cards too), each with the first one's columns; the first one's rows
        are one line each."""
        js = """[...document.querySelectorAll('.which')].map(box => { const w = box.getBoundingClientRect();
                 const c = box.closest('.wrap').getBoundingClientRect();
                 const cols = [...box.querySelectorAll('thead th')].map(e => e.getBoundingClientRect().width);
                 const rows = [...box.querySelectorAll('tbody tr')].map(e => e.getBoundingClientRect().height);
                 return {box: [w.left, w.right], wrap: [c.left, c.right], cols, rows}; })"""
        for width in (1280, 1366, 1900):
            self.browser.open("/", width=width, height=1000)
            tables = self.browser.js(js)
            self.assertEqual(len(tables), 2)
            for n, m in enumerate(tables):
                self.assertEqual(m["box"], m["wrap"], f"{width} px: the full width of the container")
                self.assertEqual(m["box"][1] - m["box"][0], 1180, width)
                share = m["cols"][1] / sum(m["cols"])
                self.assertTrue(0.35 <= share <= 0.45, f"{width} px: the two columns share the width, {share:.2f}")
            self.assertEqual(len({round(h) for h in tables[0]["rows"]}), 1, f"{width} px: each row is one line")

    def test_every_words_colour_meets_wcag_aa_on_what_it_sits_on(self):
        """17l section 9: every piece of text on every page, measured in the browser against the colour it really sits
        on (the brown labels on cream too): 4.5 to 1, or 3 to 1 for large text (24 px, or 18.66 px bold), on a laptop
        and a phone."""
        for path in self.paths():
            for screen in (dict(width=1280, height=900), dict(width=390, height=844, scale=2, phone=True)):
                self.browser.open(path, **screen)
                found = self.browser.js(CONTRAST)
                self.assertGreater(len(found), 10, path)
                low = [f"{f['what']} '{f['words']}' {f['ratio']:.2f}" for f in found
                       if f["ratio"] < (3 if f["large"] else 4.5)]
                self.assertEqual(low, [], f"{path} at {screen['width']} px")

    def test_the_brand_fonts_load_and_set_the_words(self):
        for path, phone in (("/", False), ("/money/", True), ("/about/", False)):
            self.browser.open(path, width=390 if phone else 1280, height=844, scale=2 if phone else 1, phone=phone)
            fonts = self.browser.js("[...document.fonts].map(f => [f.family.replace(/\"/g, ''), f.weight, f.display, f.status])")
            self.assertEqual(fonts, [["Fraunces", "600", "swap", "loaded"],
                                     ["Atkinson Hyperlegible", "400", "swap", "loaded"],
                                     ["Atkinson Hyperlegible", "700", "swap", "loaded"],
                                     ["Atkinson Hyperlegible", "400", "swap", "loaded"],      # 17n: Arimo's figures
                                     ["Atkinson Hyperlegible", "700", "swap", "loaded"]], path)
            first = self.browser.js("['h1', 'body', '.button'].map(s => getComputedStyle(document.querySelector(s))"
                                    ".fontFamily.split(',')[0].replace(/\"/g, ''))")
            self.assertEqual(first, ["Fraunces", "Atkinson Hyperlegible", "Atkinson Hyperlegible"], path)
            fallback = self.browser.js("['h1', 'body'].map(s => getComputedStyle(document.querySelector(s))"
                                       ".fontFamily.split(',').length)")
            self.assertTrue(all(n > 3 for n in fallback), f"{path}: the device's own fonts stay as the fallback")

    def test_the_figures_are_arimos_plain_zero_the_size_of_the_words(self):
        """17n: the browser draws every figure 0 to 9 in Atkinson Hyperlegible's words with Arimo (a plain zero), and
        everything else with Atkinson Hyperlegible: in a byline, an introduction, a "From" line, the footer and the
        calculator's figures (tests/test_calculator.py). Headings stay Fraunces, figures and all. Arimo's figures
        stand as tall as Atkinson Hyperlegible's capitals and sit on the same line, regular and bold."""
        def count(selector):
            words = self.browser.js(f"[...document.querySelector({json.dumps(selector)}).childNodes]"
                                    ".filter(n => n.nodeType === 3).map(n => n.textContent).join('')")
            return sum(c.isdigit() for c in words), sum(not c.isspace() and not c.isdigit() for c in words)

        for path, phone in (("/money/", False), ("/", True), (PENSIONS_PAGE, False)):
            path = "/" + path.removesuffix("index.html") if path.endswith(".html") else path
            self.browser.open(path, width=375 if phone else 1440, height=900, scale=2 if phone else 1, phone=phone)
            for selector in (".byline time", ".answer", ".from strong", ".site-footer p:last-child"):
                if not self.browser.js(f"!!document.querySelector({json.dumps(selector)})"):
                    continue
                figures, others = count(selector)
                drawn = self.browser.fonts_drawing(selector)
                self.assertGreater(figures, 0, f"{path} {selector}")
                self.assertEqual(drawn.get("Arimo"), figures, f"{path} {selector}: {drawn}")
                self.assertGreaterEqual(drawn.get("Atkinson Hyperlegible", 0), others, f"{path} {selector}: {drawn}")
                self.assertEqual(set(drawn), {"Arimo", "Atkinson Hyperlegible"}, f"{path} {selector}")
            self.assertEqual(set(self.browser.fonts_drawing("h1")), {"Fraunces"}, path)
        metrics = self.browser.js("""(() => {
            const c = document.createElement('canvas').getContext('2d'), out = {};
            for (const weight of [400, 700]) {
              c.font = weight + ' 100px "Atkinson Hyperlegible"';
              out[weight] = Object.fromEntries(['0', '8', 'H', 'x'].map(s => {
                const m = c.measureText(s); return [s, [m.actualBoundingBoxAscent, m.actualBoundingBoxDescent]]; }));
            }
            return out; })()""")
        for weight, m in metrics.items():
            for figure in "08":
                self.assertLessEqual(abs(m[figure][0] - m["H"][0]), 2, f"{weight}: {figure} as tall as H at 100 px")
                self.assertLessEqual(abs(m[figure][1]), 2, f"{weight}: {figure} on the line")
            self.assertLess(m["x"][0], m["0"][0] * 0.8, weight)

    def test_the_story_is_centred_until_the_photo_comes(self):
        """17n: "Why Brew & Paper" is centred under the home page's facts at the guides' reading width (42rem); on a
        phone it's the page's width (About has the words in its own section, without the card). With a photo (.story-photo) the words and the photo sit side by
        side on a wide screen, the words still at their reading width."""
        js = """(() => { const grid = document.querySelector('.story-grid').getBoundingClientRect(),
                           text = document.querySelector('.story-text').getBoundingClientRect();
                         return [grid.left, grid.right, text.left, text.right, text.top]; })()"""
        for path in ("/",):
            for width, phone in ((1440, False), (1024, False), (375, True)):
                self.browser.open(path, width=width, height=900, scale=2 if phone else 1, phone=phone)
                left, right, text_left, text_right, top = self.browser.js(js)
                where = f"{path} at {width} px"
                if phone:
                    self.assertAlmostEqual(text_left, left, delta=1, msg=where)
                    self.assertAlmostEqual(text_right, right, delta=1, msg=where)
                    continue
                self.assertAlmostEqual(text_right - text_left, 42 * 16, delta=1, msg=f"{where}: the reading width")
                self.assertAlmostEqual(text_left - left, right - text_right, delta=1, msg=f"{where}: centred")
                self.browser.js("""(() => { const photo = document.createElement('div'); photo.className = 'story-photo';
                                   photo.style.height = '20rem'; document.querySelector('.story-grid').append(photo);
                                   return true; })()""")
                photo = self.browser.js("(() => { const r = document.querySelector('.story-photo').getBoundingClientRect();"
                                        " return [r.left, r.right, r.top]; })()")
                left, right, text_left, text_right, _ = self.browser.js(js)
                self.assertAlmostEqual(text_left, left, delta=1, msg=f"{where}, with a photo: the words on the left")
                self.assertAlmostEqual(text_right - text_left, 42 * 16, delta=1, msg=f"{where}, with a photo")
                self.assertGreater(photo[0], text_right, f"{where}: the photo beside the words")
                self.assertAlmostEqual(photo[1], right, delta=1, msg=f"{where}: the photo to the right-hand edge")

    # 17zb: a page is opened at nine sizes, so the pages are shared between three tests, which can run at once
    def test_card_pictures_are_sharp_and_never_stretched_1(self):
        self.cards_are_sharp(0)

    def test_card_pictures_are_sharp_and_never_stretched_2(self):
        self.cards_are_sharp(1)

    def test_card_pictures_are_sharp_and_never_stretched_3(self):
        self.cards_are_sharp(2)

    def cards_are_sharp(self, third: int) -> None:
        """On a sharp screen every card's picture is its 2x file, and no picture is ever shown bigger than the file
        behind it, at any width, on the home page or a guide. 17l: a phone's sharp screen gets the 3x file, and a
        browser may show the 3x file anywhere once it has it."""
        js = """[...document.querySelectorAll('.card img')].map(i =>
                  [i.currentSrc.split('/').pop(), Math.round(i.getBoundingClientRect().width)])"""
        paths = ["/"] + [g["path"] for g in self.site.guides if g.get("help")]        # 17s: cards only
        for path in paths[third::3]:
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
                    real = 840 if file.endswith("-3x.webp") else 560 if file.endswith("-2x.webp") else 280
                    self.assertLessEqual(shown, real, f"{where}: stretched")
                    if scale == 2 and not phone:
                        self.assertRegex(file, r"-[23]x\.webp$", where)
                        self.assertGreaterEqual(real, 1.5 * shown, f"{where}: soft on a sharp screen")
                    if scale == 2 and width >= 1024:
                        self.assertGreaterEqual(real, 2 * shown, f"{where}: two of the file's pixels to each of the page's")
                    if phone:               # 17e: the card's full width; 17l: so a phone's sharp screen gets the 3x
                        self.assertEqual(shown, width - 34, where)
                        self.assertTrue(file.endswith("-3x.webp"), where)
                        self.assertGreaterEqual(real, 2 * shown, f"{where}: two of the file's pixels to each of the page's")

    def test_a_first_visit_fetches_only_what_its_screen_needs(self):
        """A browser that has just started, so nothing is kept from an earlier page. Before any scrolling it fetches
        the page, the stylesheet, the three fonts and the pictures at the top, well inside 300 KB on a phone. Read to
        the bottom, a desktop screen has fetched each card's small picture and the small hero; a sharp screen, and a
        phone, whose pictures are the card's full width (17e), the 2x files (17l: the 3x files). Nothing is fetched
        twice, and nothing comes from anywhere but this site."""
        cards = sorted(self.site.products)
        visits = {"phone": (dict(width=390, height=844, scale=2, phone=True), "-3x", "hero-2x.webp"),
                  "desktop": (dict(width=1280, height=900), "", "hero.webp"),
                  "sharp desktop": (dict(width=1280, height=900, scale=2), "-2x", "hero-2x.webp")}

        def weight(paths) -> int:
            return sum((self.out / (p.lstrip("/") or "index.html")).stat().st_size for p in set(paths))

        for name, (screen, suffix, hero) in visits.items():
            with Browser(self.out) as browser:
                browser.open("/", **screen)
                browser.js("new Promise(r => setTimeout(r, 400)).then(() => true)")
                first = [p for p in browser.fetched() if p != "/favicon.ico"]
                self.assertEqual(sorted(p for p in first if p.startswith("/assets/fonts/")), sorted(FONTS + DIGIT_FONTS),
                                 f"{name}: 17n, and the figures, for the prices and the year")
                self.assertIn(f"/assets/img/{hero}", first, f"{name}: the hero's picture is in the first screen")
                if name == "phone":
                    self.assertLessEqual(weight(first), 300 * 1024, f"{name}, before scrolling: {weight(first):,} bytes")
                    self.assertLess(len([p for p in first if "/cards/" in p]), 5, "only the cards near the top")
                browser.read_to_the_bottom()
                pictures = sorted(p for p in browser.fetched() if p.startswith("/assets/img/"))
                want = [f"/assets/img/cards/{key}{suffix}.webp" for key in cards] + [f"/assets/img/{hero}"]
                self.assertEqual(pictures, sorted(want), name)
                asked = [p for p in browser.fetched() if p != "/favicon.ico"]
                self.assertEqual(len(asked), len(set(asked)), f"{name}: nothing is fetched twice")
                each = {"-3x": 30_000, "-2x": 16_000, "": 7_000}[suffix]
                extra = 15_000 if suffix == "-3x" else 0            # 17zd: the Savings Challenge Tracker's 3x, 45 KB
                self.assertLessEqual(weight(asked), weight(first) + len(cards) * each + extra, name)

    # 5 and 6 --------------------------------------------------------------------------------------------------------
    def test_a_tick_box_ticks_when_its_line_is_tapped(self):
        self.browser.open("/getting-your-affairs-in-order/", width=390, height=844, scale=2, phone=True)
        ticked = self.browser.js("""(() => { const label = document.querySelector('.checklist label');
            const box = label.querySelector('input'); const before = box.checked;
            label.querySelector('span').click(); const after = box.checked;
            return [before, after, getComputedStyle(box).backgroundColor, box.getBoundingClientRect().width]; })()""")
        self.assertEqual(ticked, [False, True, GREEN, 24])
        self.assertEqual(self.browser.js("document.scripts.length - document.querySelectorAll("
                                         "'script[type=\"application/ld+json\"], script[data-cf-beacon], script[src=\"/assets/sale.js\"]').length"), 0,
                         "17zl: but the January Sale's end date, and with no JavaScript (17m: but the analytics beacon, which the test browser blocks)")

    def test_a_guide_prints_as_its_checklist_black_on_white(self):
        boxes = """(s => [...document.querySelectorAll(s)].map(e => e.getClientRects().length))"""
        for g in self.site.guides:
            self.browser.open(g["path"], width=794, height=1123, print_media=True)
            own = g["path"].lstrip("/") + "index.html" in OWN_PRINTABLE      # 17s: no cards, tip or callout on it
            bare = g["path"].lstrip("/") + "index.html" in NO_CHECKLIST       # 17v: no tip or callout
            for selector in (".site-header", "nav", ".cards", ".card", ".site-footer", ".print-tip", ".callout",
                             ".button", "img"):
                found = self.browser.js(f"{boxes}({selector!r})")
                if (own and selector in (".cards", ".card", ".print-tip", ".callout")) or (
                        bare and selector in (".print-tip", ".callout")):
                    self.assertEqual(found, [], f"{g['path']}: {selector}")
                    continue
                self.assertTrue(found, f"{g['path']}: {selector}")
                self.assertEqual(set(found), {0}, f"{g['path']}: {selector} prints")
            ticks = self.browser.js(f"{boxes}('.checklist input')")
            self.assertEqual(len(ticks), ticked(g), g["path"])
            checklist = g["path"].lstrip("/") + "index.html" in CHECKLISTS
            if checklist:
                self.assertGreaterEqual(len(ticks), FEWEST_TICKS.get(g["path"].lstrip("/") + "index.html", 11))
            else:
                self.assertEqual(ticks, [], g["path"])
            self.assertNotIn(0, ticks, "the tick boxes print")
            item = ".checklist span" if checklist else ".bullets li"            # 17i: an explainer's plain bullets
            self.assertTrue(self.browser.js(f"{boxes}({item!r})"), f"{g['path']}: {item}")
            if self.browser.js("document.querySelector('.calculator') !== null"):     # 17j: stays on the screen
                self.assertEqual(set(self.browser.js(f"{boxes}('.calculator')")), {0}, g["path"])
            if self.browser.js("document.querySelector('.video') !== null"):         # 17x: nor does the video
                self.assertEqual(set(self.browser.js(f"{boxes}('.video')")), {0}, g["path"])
            for selector in ("h1", ".answer", ".guide section:not(.help):not(.related):not(.calculator):not(.video):not(.free-charts) > h2",
                             item,
                             ".sources li"):
                self.assertNotIn(0, self.browser.js(f"{boxes}({selector!r})"), f"{g['path']}: {selector} is missing")
            box = "'.checklist input').borderTopColor" if checklist else "'.bullets li').color"
            colours = self.browser.js(f"""(() => {{ const c = s => getComputedStyle(document.querySelector(s));
                return [c('body').backgroundColor, c('body').color, c('h1').color, c('.guide section > h2').color,
                        c({box}, c({item!r}).color] }})()""")
            self.assertEqual(colours, [WHITE, BLACK, BLACK, BLACK, BLACK, BLACK], g["path"])
            self.assertEqual(self.browser.js("document.documentElement.scrollWidth"), 794, g["path"])
        self.browser.ws.call("Emulation.setEmulatedMedia", media="")


if __name__ == "__main__":
    unittest.main()
