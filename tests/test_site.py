"""Tests for the Brew & Paper website (prompt 17a, section 6). Standard library only:

    python -m unittest discover -s tests -v

Each test builds the site into a temporary folder, so it checks what the build makes now, and one test checks docs/
matches it, so what's committed is what was tested.
"""

import json
import re
import shutil
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build  # noqa: E402

LIVE = {   # 17a: the live products, by link key; nothing else may appear
    "register-personal", "register-family", "iahf-ew-personal", "iahf-ew-family", "iahf-ew-professional",
    "register-and-file-bundle", "iahf-us-personal", "iahf-us-family", "later-life-move-planner",
    "later-life-move-planner-professional", "emergency-information-card", "medication-tracker", "money-kit-uk",
    "money-kit-us-global", "savings-challenge-tracker", "savings-challenge-pack-uk", "savings-challenge-pack-us",
    "debt-payoff-colouring-pack", "subscription-tracker"}
NOT_LIVE = ["Debt Payoff Tracker", "Simple Budget", "dark edition", "dark mode", "Book Tracker", "money bundle",
            "Symptom Tracker", "Habit Tracker", "Wedding Planner", "Paycheck Budget"]
PAGES = ["index.html", "if-anything-happens-file/index.html", "what-exists-register/index.html",
         "moving-in-later-life/index.html", "money/index.html", "us/emergency-binder/index.html", "about/index.html",
         "404.html"]
GUIDES = PAGES[1:6]
US_PAGE = "us/emergency-binder/index.html"


class Page(HTMLParser):
    """What the tests need from one page: its tags and attributes, its visible text, the text of each h1, h2 and h3,
    the JSON-LD blocks and the ids."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.tags, self.ids, self.text, self.jsonld = [], set(), [], []
        self.headings = {"h1": [], "h2": [], "h3": []}
        self._stack, self._heading, self._script, self._faq_answer = [], None, None, None
        self.faq = []                        # (question, answer) from the visible FAQ
        self._in_faq = False
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "section" and a.get("id") == "questions":
            self._in_faq = True
        if tag in self.headings:
            self._heading = [tag, ""]
        if tag == "script":
            self._script = [a.get("type", ""), ""]
        if tag == "p" and self._in_faq and self.faq and self.faq[-1][1] is None:
            self._faq_answer = ""

    def handle_endtag(self, tag):
        if self._heading and tag == self._heading[0]:
            text = " ".join(self._heading[1].split())
            self.headings[tag].append(text)
            if tag == "h3" and self._in_faq:
                self.faq.append([text, None])
            self._heading = None
        if tag == "script" and self._script:
            self.jsonld.append(self._script)
            self._script = None
        if tag == "p" and self._faq_answer is not None:
            self.faq[-1][1] = " ".join(self._faq_answer.split())
            self._faq_answer = None
        if tag == "section":
            self._in_faq = False

    def handle_data(self, data):
        if self._script:
            self._script[1] += data
            return
        self.text.append(data)
        if self._heading:
            self._heading[1] += data
        if self._faq_answer is not None:
            self._faq_answer += data

    @property
    def visible(self) -> str:
        return " ".join(" ".join(self.text).split())

    def meta(self, name: str):
        for tag, a in self.tags:
            if tag == "meta" and (a.get("name") == name or a.get("property") == name):
                return a.get("content")
        return None

    def link(self, rel: str):
        return next((a.get("href") for tag, a in self.tags if tag == "link" and a.get("rel") == rel), None)


def build_into(folder: Path, config: dict | None = None) -> Path:
    """The site built from a copy of the repo's sources, with site.json changed as given."""
    src = folder / "src"
    src.mkdir()
    for name in ("site.json", "links.json"):
        shutil.copy(ROOT / name, src / name)
    for name in ("content", "templates", "assets"):
        shutil.copytree(ROOT / name, src / name)
    if config:
        site = json.loads((src / "site.json").read_text(encoding="utf-8")) | config
        (src / "site.json").write_text(json.dumps(site), encoding="utf-8")
    return build.build(folder / "out", root=src)


class Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.site = build.Site(ROOT)
        cls.pages = {p: Page((cls.out / p).read_text(encoding="utf-8")) for p in PAGES}
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def all_text_files(self):
        for path in self.out.rglob("*"):
            if path.is_file() and path.suffix in (".html", ".txt", ".xml", ".css", ".svg", ".json"):
                yield path, path.read_text(encoding="utf-8")

    # 1. links and pictures --------------------------------------------------------------------------------------
    def test_every_internal_link_and_picture_resolves(self):
        for name, page in self.pages.items():
            for tag, a in page.tags:
                for attr in ("href", "src"):
                    value = a.get(attr)
                    if not value or not value.startswith("/"):
                        continue
                    path, _, fragment = value.partition("#")
                    target = self.out / path.lstrip("/")
                    if path.endswith("/"):
                        target = target / "index.html"
                    self.assertTrue(target.is_file(), f"{name}: {value} doesn't resolve")
                    if fragment and target.suffix == ".html":
                        ids = Page(target.read_text(encoding="utf-8")).ids
                        self.assertIn(fragment, ids, f"{name}: {value} has no #{fragment}")
                for attr in ("href", "src"):
                    value = a.get(attr, "")
                    if value and not value.startswith(("/", "https://", "mailto:", "#")):
                        self.fail(f"{name}: {attr}={value!r} isn't root-relative")

    def test_every_etsy_link_is_one_of_links_json_in_the_exact_formats(self):
        shop = "https://brewandpaper.etsy.com"
        allowed = {shop} | {f"{shop}/listing/{i}" for i in self.site.links["listings"].values()}
        self.assertEqual(set(self.site.links["listings"]), LIVE)
        used = set()
        for name, page in self.pages.items():
            for tag, a in page.tags:
                href = a.get("href", "")
                if "etsy" in href:
                    self.assertIn(href, allowed, f"{name}: {href}")
                    self.assertEqual(a.get("rel"), "noopener", f"{name}: {href} needs rel=noopener")
                    self.assertNotIn("target", a, f"{name}: Etsy links open in the same tab")
                    used.add(href)
        self.assertEqual(used, allowed, "every live listing and the shop are linked from the site")
        for path, text in self.all_text_files():
            for m in re.finditer(r"https?://[^\s\"'<>)]*etsy[^\s\"'<>)]*", text):
                self.assertIn(m.group(0), allowed, f"{path.name}: {m.group(0)}")

    def test_etsy_links_read_as_plain_words(self):
        for name, raw in self.raw.items():
            for m in re.finditer(r'<a href="https://brewandpaper\.etsy\.com[^"]*"[^>]*>([^<]+)</a>', raw):
                self.assertNotIn("click here", m.group(1).lower(), name)

    def test_every_product_card_has_a_picture_a_name_an_outcome_and_its_guide(self):
        home = self.pages["index.html"]
        for key, p in self.site.products.items():
            self.assertIn(p["name"], home.headings["h3"], key)
            self.assertIn(p["outcome"], home.visible, key)
            self.assertTrue((self.out / "assets/img/products" / p["image"]).is_file(), key)
            self.assertTrue(p["alt"], key)
            for link in p["links"]:
                self.assertIn(link["key"], LIVE, key)
            if p["guide"]:
                self.assertIn(p["guide"], [x["path"] for x in self.site.guides], key)
        imgs = [a for tag, a in home.tags if tag == "img"]
        self.assertTrue(all(a.get("alt") for a in imgs), "every picture has alt text")

    # 2. every page's basics -------------------------------------------------------------------------------------
    def test_every_page_has_its_title_description_h1_canonical_and_ai_line(self):
        titles, descriptions = set(), set()
        for name, page in self.pages.items():
            raw = self.raw[name]
            m = re.search(r"<title>(.*?)</title>", raw, re.S)
            self.assertTrue(m and m.group(1).strip(), name)
            text_title = Page(m.group(1)).visible
            self.assertLessEqual(len(text_title), 60, name)
            description = page.meta("description")
            self.assertTrue(description and len(description) <= 155, name)
            self.assertEqual(len(page.headings["h1"]), 1, name)
            canonical = page.link("canonical")
            path = "/" + name.removesuffix("index.html") if name != "404.html" else "/404.html"
            self.assertEqual(canonical, "https://brewandpaper.co.uk" + path, name)
            self.assertIn("We use AI tools to help draft and build our files and this website", page.visible, name)
            self.assertIn(("a", {"href": "/about/#ai"}), page.tags, name)
            for prop in ("og:title", "og:description", "og:url", "og:image", "twitter:card"):
                self.assertTrue(page.meta(prop), f"{name}: {prop}")
            for block_type, block in page.jsonld:
                self.assertEqual(block_type, "application/ld+json", name)
                json.loads(block)
            titles.add(text_title)
            descriptions.add(description)
        self.assertEqual(len(titles), len(PAGES), "every title is different")
        self.assertEqual(len(descriptions), len(PAGES), "every description is different")

    def test_the_language_is_en_gb_everywhere_but_the_us_page(self):
        for name, raw in self.raw.items():
            want = "en-US" if name == US_PAGE else "en-GB"
            self.assertIn(f'<html lang="{want}">', raw, name)

    def test_the_about_page_carries_the_full_ai_line(self):
        self.assertIn(build.AI_LINE, self.pages["about/index.html"].visible)
        self.assertEqual(build.AI_LINE, "We use AI tools to help draft and build our files and this website. Dom checks "
                                        "and tests everything by hand before it goes on sale.")

    def test_structured_data(self):
        home = [json.loads(b) for _, b in self.pages["index.html"].jsonld]
        types = {item["@type"] for block in home for item in block["@graph"]}
        self.assertEqual(types, {"Organization", "WebSite"})
        for name in GUIDES:
            page = self.pages[name]
            graph = [item for _, b in page.jsonld for item in json.loads(b)["@graph"]]
            types = [item["@type"] for item in graph]
            self.assertEqual(sorted(types), ["Article", "BreadcrumbList", "FAQPage"], name)
            article = next(i for i in graph if i["@type"] == "Article")
            self.assertTrue(article["dateModified"], name)
            faq = next(i for i in graph if i["@type"] == "FAQPage")
            marked = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq["mainEntity"]]
            visible = [tuple(x) for x in page.faq]
            self.assertEqual(marked, visible, f"{name}: the FAQ markup matches the visible questions word for word")
            self.assertTrue(3 <= len(visible) <= 5, name)
        for path, text in self.all_text_files():
            self.assertNotRegex(text, r'"@type":\s*"(Product|Offer|AggregateRating|Review)"', path.name)

    def test_each_guide_has_the_shape_17a_asks_for(self):
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            page = self.pages[name]
            words = len(g["answer"].split())
            self.assertTrue(50 <= words <= 70, f"{name}: the direct answer is {words} words")
            self.assertGreaterEqual(len(g["sections"]), 3, name)
            self.assertTrue(g["ritual"]["steps"], name)
            self.assertIn("How Brew & Paper can help", page.headings["h2"], name)
            self.assertTrue(1 <= len(g["help"]["products"]) <= 2, name)
            self.assertIn("Questions and answers", page.headings["h2"], name)
            self.assertIn("Sources", page.headings["h2"], name)
            self.assertIn("Last reviewed:", page.visible, name)
            self.assertIn(build.GUIDANCE, page.visible, name)
            for s in g["sources"]:
                self.assertTrue(s["url"].startswith("https://") and s["checked"], name)
            first = page.visible.index(g["h1"])
            self.assertIn(g["answer"][:60], page.visible[first:first + 400], f"{name}: the answer comes straight after")

    def test_every_page_is_well_formed_with_ids_used_once(self):
        """Every tag that opens closes, in order, and no id is used twice, so links to a place on a page are sure."""
        void = {"meta", "link", "img", "br", "hr", "input", "source"}

        class Check(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack, self.problems, self.ids = [], [], []

            def handle_starttag(self, tag, attrs):
                if tag not in void:
                    self.stack.append(tag)
                self.ids += [v for k, v in attrs if k == "id"]

            def handle_endtag(self, tag):
                if not self.stack or self.stack.pop() != tag:
                    self.problems.append(f"</{tag}> at line {self.getpos()[0]}")

        for name, raw in self.raw.items():
            check = Check()
            check.feed(raw)
            self.assertEqual(check.problems, [], name)
            self.assertEqual(check.stack, [], f"{name}: left open")
            self.assertEqual(len(check.ids), len(set(check.ids)), f"{name}: an id is used twice")

    def test_links_with_the_same_words_say_which_product_to_a_screen_reader(self):
        """Several cards say "See it on Etsy": each such link's accessible name starts with the words on screen and
        adds the product. Every picture has its size, so nothing jumps as it loads."""
        for name, raw in self.raw.items():
            for m in re.finditer(r'<a[^>]*aria-label="([^"]*)"[^>]*>([^<]+)</a>', raw):
                self.assertTrue(m.group(1).startswith(m.group(2) + ": "), f"{name}: {m.group(1)!r}")
            seen = {}
            for m in re.finditer(r'<a([^>]*)href="(https://brewandpaper\.etsy\.com/listing/\d+)"([^>]*)>([^<]+)</a>', raw):
                label = re.search(r'aria-label="([^"]*)"', m.group(1) + m.group(3))
                accessible = label.group(1) if label else m.group(4)
                self.assertEqual(seen.setdefault(accessible, m.group(2)), m.group(2),
                                 f"{name}: two links called {accessible!r} go to different listings")
            for tag, a in self.pages[name].tags:
                if tag == "img":
                    self.assertTrue(a.get("width") and a.get("height"), f"{name}: {a.get('src')}")

    def test_a_card_doesnt_link_to_the_guide_its_on(self):
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            links = re.findall(r'<p class="card-guide"><a href="([^"]+)"', self.raw[name])
            self.assertNotIn(g["path"], links, name)
        home = re.findall(r'<p class="card-guide"><a href="([^"]+)"', self.raw["index.html"])
        self.assertEqual(len(home), sum(1 for p in self.site.products.values() if p["guide"]))

    def test_the_sitemap_and_llms_txt_list_every_page(self):
        import xml.etree.ElementTree as ET

        base = "https://brewandpaper.co.uk"
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = [u.text for u in ET.parse(self.out / "sitemap.xml").getroot().findall("s:url/s:loc", ns)]
        want = [base + "/" + name.removesuffix("index.html") for name in PAGES if name != "404.html"]
        self.assertEqual(sorted(urls), sorted(want))
        llms = (self.out / "llms.txt").read_text(encoding="utf-8")
        self.assertTrue(llms.startswith("# Brew & Paper\n"))
        self.assertIn("https://brewandpaper.etsy.com", llms)
        self.assertIn(build.AI_LINE, llms)
        for g in self.site.guides:
            self.assertIn(f"({base}{g['path']})", llms, g["path"])
        for p in self.site.products.values():
            self.assertIn(p["name"], llms)

    # 3. words we never use --------------------------------------------------------------------------------------
    def test_no_claims_prices_ratings_testimonials_or_products_that_arent_live(self):
        for name, page in self.pages.items():
            text = page.visible
            for phrase in ("the first", "the only", "#1", "best-selling", "bestseller", "best seller"):
                self.assertNotIn(phrase, text.lower(), f"{name}: {phrase}")
            self.assertNotRegex(text, r"[£$€]\s?\d", f"{name}: a price")
            self.assertNotRegex(text, r"\d[\d,.]*\s?(dollars|pounds|USD|GBP|EUR)\b", f"{name}: a price")
            self.assertNotRegex(text.lower(), r"★|☆|\bstars?\b|\brating|\breviews? say|\btestimonial", name)
            self.assertNotIn("<blockquote", self.raw[name], name)
            self.assertNotIn("<q>", self.raw[name], name)
            for product in NOT_LIVE:
                self.assertNotIn(product.lower(), text.lower(), f"{name}: {product} isn't live")

    def test_life_admin_pages_avoid_will_as_a_verb_where_it_could_mean_the_document(self):
        for name in ("if-anything-happens-file/index.html", "what-exists-register/index.html", US_PAGE,
                     "moving-in-later-life/index.html"):
            for m in re.finditer(r"\b(\w+) will (\w+)", self.pages[name].visible):
                before, after = m.group(1).lower(), m.group(2).lower()
                self.assertIn(before, {"a", "your", "valid", "the", "their", "new", "made", "own", "living"},
                              f"{name}: “{m.group(0)}” reads as the verb")

    # 4. nothing from anyone else's server, no cookies -------------------------------------------------------------
    def test_no_request_goes_to_a_third_party_and_there_is_no_javascript(self):
        for name, page in self.pages.items():
            for tag, a in page.tags:
                if tag in ("img", "source", "iframe", "video", "audio", "embed", "object", "script"):
                    src = a.get("src", "") + a.get("srcset", "") + a.get("data", "")
                    self.assertFalse(src.startswith(("http:", "https:", "//")), f"{name}: {tag} {src}")
                if tag == "script":
                    self.assertEqual(a.get("type"), "application/ld+json", f"{name}: no JavaScript")
                    self.assertNotIn("src", a, name)
                if tag == "link" and a.get("rel") in ("stylesheet", "icon", "preload", "manifest", "apple-touch-icon",
                                                       "preconnect", "dns-prefetch"):
                    self.assertTrue(a["href"].startswith("/"), f"{name}: {a['href']}")
                self.assertFalse(any(k.startswith("on") for k in a), f"{name}: an inline event handler on {tag}")
                self.assertNotIn(tag, ("iframe", "embed", "object"), name)
            for word in ("document.cookie", "localStorage", "sessionStorage", "set-cookie", "googletagmanager",
                         "google-analytics", "fonts.googleapis"):
                self.assertNotIn(word.lower(), self.raw[name].lower(), name)
        css = (self.out / "assets" / "site.css").read_text(encoding="utf-8")
        for url in re.findall(r"url\(([^)]*)\)", css) + re.findall(r"@import\s+([^;]+)", css):
            self.assertFalse(url.strip("'\" ").startswith(("http", "//")), url)

    # 5. nothing private ------------------------------------------------------------------------------------------
    def test_nothing_private_is_in_the_built_site(self):
        allowed_email = self.site.config["contact_email"]
        for path, text in self.all_text_files():
            for pattern in (r"docs\.google\.com", r"drive\.google\.com", r"sheets\.google\.com", r"/copy\b",
                            r"OneDrive", r"C:\\", r"Users[\\/]", r"\.etsy\.com/your/", r"masters?[- ]link"):
                self.assertNotRegex(text, pattern, f"{path.relative_to(self.out)}: {pattern}")
            for email in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text):
                if path.suffix == ".svg" and email.startswith("w3.org"):
                    continue
                self.assertEqual(email, allowed_email, f"{path.relative_to(self.out)}: {email}")

    def test_nothing_private_is_in_the_repo_either(self):
        """The public repo's own files: no master or copy links, no private paths, no email but site.json's."""
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or path.suffix not in (".py", ".json", ".html", ".css",
                                                                                ".md", ".txt", ".xml", ".svg"):
                continue
            text = path.read_text(encoding="utf-8")
            if path.name == "test_site.py":
                continue
            for pattern in (r"docs\.google\.com", r"drive\.google\.com", r"/copy\b", r"OneDrive", r"C:\\",
                            r"Users[\\/]"):
                self.assertNotRegex(text, pattern, f"{path.relative_to(ROOT)}: {pattern}")

    # 7. weight and US spelling ---------------------------------------------------------------------------------
    def test_every_page_weighs_300_kb_or_less_with_its_pictures(self):
        for name, page in self.pages.items():
            files = {self.out / name}
            for tag, a in page.tags:
                ref = a.get("src") if tag == "img" else a.get("href") if tag == "link" and a.get("rel") == "stylesheet" \
                    else None
                if ref and ref.startswith("/"):
                    files.add(self.out / ref.lstrip("/"))
            total = sum(f.stat().st_size for f in files)
            self.assertLessEqual(total, 300 * 1024, f"{name}: {total:,} bytes")

    def test_the_us_page_uses_us_spelling(self):
        text = self.pages[US_PAGE].visible.lower() + " " + (self.pages[US_PAGE].meta("description") or "").lower()
        for word in ("colour", "organise", "organisation", "licence"):               # 17a names these three
            self.assertNotIn(word, text, word)
        for pattern in (r"\b(favour|flavour|honour|labour|neighbour|behaviour|humour|harbour)\w*",
                        r"\b(organ|real|recogn|personal|priorit|categor|summar|minim|maxim|apolog|custom|final|memor"
                        r"|util|special)is(e|ed|es|ing|ation|ations)\b",
                        r"\b(centre|cheque|programme|whilst|fortnight|postcode|solicitor|kettle|tick|ticked|queue"
                        r"|holiday|mum|adviser)s?\b"):
            found = [m.group(0) for m in re.finditer(pattern, text)]
            self.assertEqual(found, [], f"UK wording on the US page: {found}")

    # 8. contrast -----------------------------------------------------------------------------------------------
    def test_body_text_and_buttons_meet_wcag_aa(self):
        css = (ROOT / "assets" / "site.css").read_text(encoding="utf-8")
        colours = dict(re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6})", css))

        def lum(hex_):
            rgb = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            f = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
            return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]

        def ratio(a, b):
            hi, lo = sorted((lum(colours[a]), lum(colours[b])), reverse=True)
            return (hi + 0.05) / (lo + 0.05)

        pairs = [("ink", "paper"), ("ink", "white"), ("ink", "milky"), ("muted", "paper"), ("muted", "white"),
                 ("green", "paper"), ("green", "white"), ("brew-dark", "paper"),
                 ("white", "green"), ("white", "brew-dark"), ("white", "slate"), ("white", "marmalade-text"),
                 ("white", "teal")]
        for text, background in pairs:
            self.assertGreaterEqual(ratio(text, background), 4.5, f"{text} on {background}")
        for rule, colour in (("card-brown .button", "brew-dark"), ("card-slate .button", "slate"),
                             ("card-marmalade .button", "marmalade-text"), ("card-green .button", "green"),
                             ("card-teal .button", "teal")):
            self.assertRegex(css, rf"\.{re.escape(rule)} \{{ background: var\(--{colour}\); \}}", rule)


class NotYetLaunched(unittest.TestCase):
    def test_noindex_and_robots_follow_launched(self):
        for launched in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                out = build_into(Path(tmp), {"launched": launched})
                robots = (out / "robots.txt").read_text(encoding="utf-8")
                for name in PAGES:
                    raw = (out / name).read_text(encoding="utf-8")
                    noindex = not launched or name == "404.html"          # the not-found page is never indexed
                    self.assertEqual('<meta name="robots" content="noindex">' in raw, noindex, name)
                if launched:
                    self.assertIn("Allow: /", robots)
                    self.assertIn("Sitemap: https://brewandpaper.co.uk/sitemap.xml", robots)
                    self.assertNotIn("Disallow", robots)
                else:
                    self.assertIn("Disallow: /", robots)
                    self.assertNotIn("Sitemap", robots)
        self.assertFalse(build.Site(ROOT).config["launched"], "17a: not launched until HQ flips it")

    def test_an_empty_trader_detail_hides_its_line_and_a_full_one_shows(self):
        with tempfile.TemporaryDirectory() as tmp:
            about = (build_into(Path(tmp)) / "about/index.html").read_text(encoding="utf-8")
            self.assertNotIn("Trader details", about)
        with tempfile.TemporaryDirectory() as tmp:
            out = build_into(Path(tmp), {"trader_name": "Test Name", "address": ""})
            about = (out / "about/index.html").read_text(encoding="utf-8")
            self.assertIn("Trader details", about)
            self.assertIn("Test Name", about)
            self.assertNotIn("<dt>Address</dt>", about)


class Cname(unittest.TestCase):
    def test_the_build_never_deletes_or_changes_docs_cname(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            out.mkdir()
            (out / "CNAME").write_text("brewandpaper.co.uk\n", encoding="utf-8")
            (out / "stale.html").write_text("old", encoding="utf-8")
            build.build(out)
            self.assertEqual((out / "CNAME").read_text(encoding="utf-8"), "brewandpaper.co.uk\n")
            self.assertFalse((out / "stale.html").exists())

    def test_the_repo_has_no_cname_of_its_own(self):
        """17a: GitHub adds docs/CNAME when HQ sets the domain; we never create one."""
        self.assertFalse((ROOT / "CNAME").exists())
        if (ROOT / "docs" / "CNAME").exists():
            self.skipTest("docs/CNAME exists: GitHub wrote it, and the build keeps it")


class RootGuard(unittest.TestCase):
    def test_the_root_robots_txt_keeps_crawlers_away(self):
        """GitHub Pages serves this repo's root by itself until it's set to serve /docs: the root robots.txt shuts the
        door meanwhile. It's never served once /docs is the source, so it never needs to open."""
        text = (ROOT / "robots.txt").read_text(encoding="utf-8")
        rules = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
        self.assertEqual(rules, ["User-agent: *", "Disallow: /"])


class UpToDate(unittest.TestCase):
    def test_docs_is_what_the_build_makes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = build_into(Path(tmp))
            made = {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}
            docs = ROOT / "docs"
            have = {p.relative_to(docs).as_posix(): p.read_bytes() for p in docs.rglob("*")
                    if p.is_file() and p.name != "CNAME"}
            self.assertEqual(sorted(made), sorted(have), "run python build.py and commit docs/")
            for name in made:
                self.assertEqual(made[name], have[name], f"docs/{name} is out of date: run python build.py")
            self.assertTrue((docs / ".nojekyll").is_file())


if __name__ == "__main__":
    unittest.main()
