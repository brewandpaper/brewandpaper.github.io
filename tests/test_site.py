"""Tests for the Brew & Paper website (prompt 17a, section 6, and prompts 17b to 17e). Standard library only:

    python -m unittest discover -s tests -v

Each test builds the site into a temporary folder, so it checks what the build makes now, and one test checks docs/
matches it, so what's committed is what was tested. The design pass's own tests (17d) are in test_design.py.
"""

import base64
import hashlib
import html
import json
import re
import shutil
import sys
import tempfile
import unittest
import zlib
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build  # noqa: E402

LIVE = {   # 17a: the live products, by link key; nothing else may appear
    "register-personal", "register-family", "iahf-ew-personal", "iahf-ew-family", "iahf-ew-professional",
    "register-and-file-bundle", "iahf-us-personal", "iahf-us-family", "later-life-move-planner",
    "later-life-move-planner-professional", "emergency-information-card", "medication-tracker", "money-kit-uk",
    "money-kit-us-global", "savings-challenge-tracker", "savings-challenge-pack-uk", "savings-challenge-pack-us",
    "debt-payoff-colouring-pack", "subscription-tracker",
    "debt-payoff-tracker",                             # 17e
    "simple-budget-uk", "simple-budget-standard", "book-tracker",                     # 17f
    "iahf-ew-own-name-25", "iahf-ew-own-name-100",                                    # 17ze
    "money-bundle-uk", "money-bundle-us-global",                                      # 17zf
    "later-life-move-planner-own-name-25",                                            # 17zi
    "habit-tracker", "wedding-planner",                                               # 17zj
    "paycheck-budget",                                                                # 17zl
    "meal-planner"}                                                                   # 17zm
NOT_LIVE = ["dark edition", "dark mode", "Symptom Tracker"]
LAUNCHED = True              # 17e: what was asked. Dom's line said "and launch" (3 December 2026)
FONTS = ["/assets/fonts/fraunces-600.woff2", "/assets/fonts/atkinson-hyperlegible-400.woff2",
         "/assets/fonts/atkinson-hyperlegible-700.woff2"]                      # 17e: the brand's fonts, from this site
DIGIT_FONTS = ["/assets/fonts/arimo-digits-400.woff2", "/assets/fonts/arimo-digits-700.woff2"]  # 17n: plain zeros
PRINT_TIP = "Or print this whole page: use Print in your browser's menu."               # 17n: every guide's
PICTURE_BYTES = {"card": 7_000, "card-2x": 16_000, "card-3x": 30_000,                      # tools/prepare_assets.py
                 "hero": 30_000, "hero-2x": 64_000, "hero-3x": 110_000}                    # 17l: a 3x of each
LARGER_3X = {"savings-challenge-tracker": 45_000}       # 17zd: its small figures were fuzzy in 30 KB
EW_PAGE = "getting-your-affairs-in-order/index.html"     # 17c: was if-anything-happens-file/
SAVINGS_PAGE = "savings-challenges/index.html"          # 17h
DEBT_PAGE = "debt-snowball-vs-avalanche/index.html"      # 17h
MTD_PAGE = "making-tax-digital/index.html"               # 17s: the checker; its own printable, no products
MONEY_FOUND_PAGE = "could-your-family-find-your-money/index.html"   # 17v: a checklist guide
PENSION_TAX_PAGE = "state-pension-tax-2027/index.html"   # 17v: plain bullets, no checklist, no "Short of time?"
PENSIONS_PAGE = "pensions-and-inheritance-tax/index.html"  # 17j
FUNERAL_PAGE = "funeral-wishes-checklist/index.html"      # 17o
BUDGET_PAGE = "first-budget/index.html"                    # 17o
CHART_PAGE = "52-week-savings-challenge/index.html"        # 17q: the free chart's page, not a guide
ONE_P_PAGE = "1p-savings-challenge/index.html"             # 17r: the free 1p chart's page
HUNDRED_PAGE = "100-day-savings-challenge/index.html"     # 17zb: the free 1 to 100 chart's page
HABIT_PAGE = "habit-tracker/index.html"                   # 17zj: the free monthly habit chart's page (test_habit_17zj.py)
CHART_PAGES = (CHART_PAGE, ONE_P_PAGE, HUNDRED_PAGE, HABIT_PAGE)
PRO_PAGE = "for-professionals/index.html"                 # 17ze: a page, not a guide (test_professionals_17ze.py)
SAVINGS_CALCULATORS = (ONE_P_PAGE, CHART_PAGE)           # 17zb: the two with the savings challenge calculator
PAGES = ["index.html", EW_PAGE, "what-exists-register/index.html", PENSIONS_PAGE, FUNERAL_PAGE,
         "moving-in-later-life/index.html", "money/index.html", SAVINGS_PAGE, BUDGET_PAGE, DEBT_PAGE,
         MTD_PAGE, MONEY_FOUND_PAGE, PENSION_TAX_PAGE, "us/emergency-binder/index.html", CHART_PAGE, ONE_P_PAGE,
         HUNDRED_PAGE, HABIT_PAGE, PRO_PAGE, "about/index.html", "404.html"]
GUIDES = PAGES[1:14]
SCRIPTED = (DEBT_PAGE, MTD_PAGE, *SAVINGS_CALCULATORS)     # 17s, 17zb: the pages with a script of our own, under the
                                                           # calculator's policy
# 17x: the three guides with a walkthrough video: its player's script, under the same policy but for YouTube's frame
VIDEO_PAGES = {DEBT_PAGE: "1SKY97sYWz0", "savings-challenges/index.html": "TIMUlyIbyZ0", "money/index.html": "723cniRkgM8"}
# 17zl: the January Sale's strip and its script, on these pages while content/sale.json is there (test_sale_17zl.py). Once
# that file is taken out, on 1 February 2027, every test here holds the site without them
ON_SALE = tuple(p for p in PAGES if p not in (MTD_PAGE, PRO_PAGE, "about/index.html", "404.html")) if (ROOT / "content" / "sale.json").is_file() else ()
WITH_POLICY = tuple(p for p in PAGES if p in SCRIPTED or p in VIDEO_PAGES or p in ON_SALE)
QUOTED = (EW_PAGE, FUNERAL_PAGE)                          # 17o: the celebrant's quote, on these two guides only
SHARE = "Know someone who'd find this useful? Send them this page."                     # 17o; every guide since 17p
FUNERAL_PDF = "brew-and-paper_funeral-wishes-checklist.pdf"            # 17p: "checklist" once in the name
CELEBRANT = ("What a celebrant said",
             "I also encourage people to plan ahead, leaving all the information in one place, using a framework like "
             "that provided by Brew & Paper.",
             "Felicity Harvest, Humanist funeral celebrant, East Sussex. We sent Felicity a copy to try.")
US_PAGE = "us/emergency-binder/index.html"
EMAIL = "hello@brewandpaper.co.uk"                # 17d: the only email address anywhere in the site or the repo
# 17v: but for HMRC's own public address for reporting phishing, in HQ's words on the State Pension tax guide only
HMRC_PHISHING = "phishing@hmrc.gov.uk"
OTHER_EMAILS = {PENSION_TAX_PAGE: HMRC_PHISHING, "content/guides/state-pension-tax-2027.json": HMRC_PHISHING}
OWNER = "Dominic Howarth"     # 17d: the only personal name; 17l: in About's "Who we are" and each guide's byline
GOOGLE_FILE = "googlef54aa29df9fcb142.html"       # 17g: Google Search Console's verification file, at the site's root
GOOGLE_LINE = b"google-site-verification: googlef54aa29df9fcb142.html"
# 17z: the links in HQ's new answers, as (words, address), in the order they come. Every other link in an answer is the
# address it goes to (17e)
LINKS_17Z = {
    "getting-your-affairs-in-order/index.html": [
        ("usually get probate within 12 weeks", "https://www.gov.uk/applying-for-probate/after-youve-applied"),
        ("about five weeks on average", "https://www.gov.uk/government/statistics/family-court-statistics-quarterly-"
         "july-to-september-2026/family-court-statistics-quarterly-july-to-september-2026"),
        ("paid by the end of the sixth month",
         "https://www.gov.uk/guidance/applying-for-a-grant-on-credit-for-inheritance-tax"),
        ("within 12 months", "https://www.gov.uk/valuing-estate-of-someone-who-died/inheritance-tax-to-pay"),
        ("straight to the registrar", "https://www.leeds.gov.uk/births-deaths-and-marriages/death/register-a-death"),                   # 17za
        ("within five days", "https://www.citizensadvice.org.uk/family/death-and-wills/what-to-do-after-a-death/"),
        ("Solicitors Register", "https://www.sra.org.uk/consumers/register/"),
        ("ask for them with a form", "https://www.sra.org.uk/consumers/problems/claim-papers/"),
        ("tracing past firms", "https://www.lawsociety.org.uk/contact-or-visit-us/law-society-library/research-guides/"
         "how-to-find-past-solicitors-and-law-firms")],
    "debt-snowball-vs-avalanche/index.html": [
        ("Missing a payment can add charges and interest",
         "https://www.moneyhelper.org.uk/en/everyday-money/credit/what-are-buy-now-pay-later-purchases"),
        ("regulated by the Financial Conduct Authority", "https://www.fca.org.uk/consumers/buy-now-pay-later"),
        ("debt management plan",
         "https://www.gov.uk/options-for-dealing-with-your-debts/debt-management-plans"),
        ("a free debt adviser",
         "https://www.moneyhelper.org.uk/en/money-troubles/dealing-with-debt/debt-advice-locator"),
        ("National Debtline", "https://nationaldebtline.org/get-information/guides/how-to-deal-with-debt-collectors/"),
        ("StepChange", "https://www.stepchange.org/debt-info/your-rights/disputing-debts-with-creditors.aspx"),
        ("30 days to reply", "https://nationaldebtline.org/get-information/guides/letter-before-claim-what-it-means-"
         "and-what-to-do-next/")],
    "first-budget/index.html": [
        ("MoneyHelper",                                                                            # 17za
         "https://www.moneyhelper.org.uk/en/money-troubles/dealing-with-debt/debt-advice-locator")],
}
LINKS_17ZH = {          # 28 December 2026: the links in HQ's next questions
    "debt-snowball-vs-avalanche/index.html": [
        ("National Debtline", "https://nationaldebtline.org/get-information/guides/can-debt-collectors-come-to-your-house-"
         "and-take-your-belongings-your-rights-explained/"),
        ("StepChange", "https://www.stepchange.org/debt-info/debt-collection/bailiff-help-and-advice.aspx")],
    "moving-in-later-life/index.html": [
        ("Leasehold Advisory Service", "https://www.lease-advice.org/leasehold/retirement-properties/buying/")],
    "what-exists-register/index.html": [        # HQ's first address had gone; the same document, where it is now
        ("letter of indemnity", "https://www.shareview.co.uk/DocumentRepository/letterofindemnity/li_guidance_notes_"
         "equiniti.pdf")],
    "getting-your-affairs-in-order/index.html": [
        ("a will", "https://www.gov.uk/make-will"), ("lasting powers of attorney", "https://www.gov.uk/power-of-attorney")],
}
CLAIMS = ("the first", "the only", "#1", "best-selling", "bestseller", "best seller")
PRICES = (r"[£$€]\s?\d", r"\d[\d,.]*\s?(dollars|pounds|USD|GBP|EUR)\b")
STORY = ("When one of my parents had a health scare, I realised we didn't know where anything was: the paperwork, "
         "who to call, what they'd want. I guessed plenty of other families were in the same boat, so I started Brew & "
         "Paper, making calm, simple files that help you get it all written down, one brew at a time. Everything else "
         "in the shop grew from there: money, home and the other bits of life admin that are easy to put off.")  # 17l
# 17m: Cloudflare Web Analytics' beacon, exactly as Cloudflare gave it, on every page; the token is public by design
TOKEN = "a2bb51520c6b4146a362e91d6fd0fff7"
BEACON_SRC = "https://static.cloudflareinsights.com/beacon.min.js"
BEACON = ("<!-- Cloudflare Web Analytics --><script type='module' src='" + BEACON_SRC + "' data-cf-beacon='{\"token\": \""
          + TOKEN + "\"}'></script><!-- End Cloudflare Web Analytics -->")
PRIVACY = ("This site sets no cookies. To see which pages are read, we use Cloudflare Web Analytics, which counts visits "
           "without cookies, without storing anything on your device and without tracking you across other websites. "
           "That's the only thing the site loads from another website. Some guides show a YouTube video. Nothing loads "
           "from YouTube unless you press play; if you do, YouTube's own privacy policy applies to the video. "   # 17x
           "It's hosted on GitHub Pages, and GitHub, as the "
           "host, logs visitors' IP addresses for security. When you follow a link to Etsy, Etsy's own privacy policy "
           "applies.")
OLD_PRIVACY = (r"(?i)no trackers|no analytics|trackers or analytics|loads nothing from other websites|"
               r"no requests? to anyone else")
FROM_LINE = re.compile(r'<p class="from">.*?</p>', re.S)     # 17l: a section's lowest price, from content/prices.json
# 17h: a guide's own explanations on its page: the answer, its sections, the routine and the questions and answers
# 17j: HQ's h1 for the pensions guide says "will" as a verb ("what will your family need?"), and shows under More
# guides on two life admin pages. HQ confirmed in 17k that it can't be read as the document, so it's excused there, and
# the guide itself stays out of the will check
PENSIONS_H1 = "Pensions and inheritance tax from April 2027: what will your family need?"
ORGANIZATION = {"@type": "Organization", "@id": "https://brewandpaper.co.uk/#organization", "name": "Brew & Paper",
                "url": "https://brewandpaper.co.uk/", "logo": "https://brewandpaper.co.uk/assets/logo-512.png",
                "slogan": "Life admin, one brew at a time.",
                "sameAs": ["https://brewandpaper.etsy.com", "https://www.instagram.com/brewandpaperuk/",
                           "https://uk.pinterest.com/brewandpaper/"],
                "email": "hello@brewandpaper.co.uk"}              # 17j: on every page, with HQ's three sameAs links
GUIDE_WORDS = re.compile(r'<p class="answer">.*?</p>|<nav class="toc".*?</nav>|'
                         r'<section (?:class="(?:ritual|faq|checker|notice|sources|glance|goals)" )?'
                         r'id="[^"]+">.*?</section>', re.S)      # 17v: a source's own title may hold an amount
# 17zg: and the savings guide's two tables, and a heading with an amount in it, which the contents list repeats
# 17s: HQ's Making Tax Digital guide breaks three of the guides' house rules on purpose: six questions (3 to 5), no
# product block and its own printable in place of a checklist. 17u: its answer is back under the 50 to 70 words rule
OWN_PRINTABLE = (MTD_PAGE,)
# 17v: guides with no checklist PDF: the MTD guide (its own printable) and the State Pension tax guide, all plain
# bullets, which has a product but no print line and no "Short of time?" line
NO_CHECKLIST = (MTD_PAGE, PENSION_TAX_PAGE)


def guide_words(g: dict) -> list[str]:
    """A guide's own explanations, as its file has them, each link as its words."""
    parts = [g["answer"]]
    for s in g["sections"]:
        parts += s.get("paras", []) + s.get("list", []) + s.get("after", [])
    r = g["ritual"]
    parts += [r["intro"], *r["steps"], r["after"]]
    for q in g["faq"]:
        parts += [q["q"], q["a"]]
    return [build.LINK.sub(r"\1", part) for part in parts]


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.?!:])\s+", text)



def pdf_text_runs(pdf: bytes) -> list[tuple[str, str]]:
    """17n: each piece of words a checklist PDF draws, with the font it's drawn in, as (the font's name, the words);
    an escaped character in the words, a bracket or a character code, becomes NUL. For the PDFs tools/make_checklists.py
    makes (reportlab's layout), with the standard library only."""
    objects = {int(m.group(1)): m for m in re.finditer(rb"\n(\d+) 0 obj\n<<\n(.*?)\n>>\n(?:stream\r?\n)?", pdf, re.S)}

    def stream(n: int) -> bytes:
        m = objects[n]
        data = pdf[m.end():m.end() + int(re.search(rb"/Length (\d+)", m.group(2)).group(1))]
        if b"/ASCII85Decode" in m.group(2):
            data = base64.a85decode(data.strip().removesuffix(b"~>"))
        return zlib.decompress(data) if b"/FlateDecode" in m.group(2) else data

    names = {int(n): re.sub(rb"^[A-Z]{6}\+", b"", base).decode()
             for n, base in re.findall(rb"\n(\d+) 0 obj\n<<\n/BaseFont /([\w+-]+)", pdf)}
    runs = []
    for page in re.finditer(rb"/Contents (\d+) 0 R [^\n]*/Resources <<\n/Font (\d+) 0 R", pdf):
        fonts = {k.decode(): names[int(v)]
                 for k, v in re.findall(rb"/(F\d+(?:\+\d+)?) (\d+) 0 R", objects[int(page.group(2))].group(2))}
        font = None
        for m in re.finditer(r"/(F\d+(?:\+\d+)?) [\d.]+ Tf|\(((?:\\.|[^\\)])*)\) Tj",
                             stream(int(page.group(1))).decode("latin-1")):
            if m.group(1):
                font = fonts[m.group(1)]
            else:
                runs.append((font, re.sub(r"\\([0-7]{1,3}|.)", lambda e: "\0" if e.group(1)[0] in "01234567"
                                          else e.group(1), m.group(2))))
    return runs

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
        if tag == "p" and self._in_faq and self.faq:
            self._faq_answer = ""

    def handle_endtag(self, tag):
        if self._heading and tag == self._heading[0]:
            text = " ".join(self._heading[1].split())
            self.headings[tag].append(text)
            if tag == "h3" and self._in_faq:
                self.faq.append([text, None])
            self._heading = None
        if tag == "script" and self._script:
            if self._script[0] == "application/ld+json" or self._script[1].strip():    # 17j: not the calculator's src
                self.jsonld.append(self._script)
            self._script = None
        if tag == "p" and self._faq_answer is not None:
            words = " ".join(self._faq_answer.split())            # 17z: an answer may have two paragraphs
            self.faq[-1][1] = words if self.faq[-1][1] is None else f"{self.faq[-1][1]} {words}"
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


def page_weight(out: Path, name: str, first_screen: bool = False) -> int:
    """A page's weight in bytes: itself, its stylesheet, the stylesheet's fonts and its pictures, taking the heaviest
    file of each srcset. `first_screen` leaves out the pictures that load only as they're scrolled to."""
    page = Page((out / name).read_text(encoding="utf-8"))
    total = (out / name).stat().st_size
    seen = set()
    for tag, a in page.tags:
        if tag == "link" and a.get("rel") == "stylesheet":
            choices = [a["href"]]
            css = (out / a["href"].lstrip("/")).read_text(encoding="utf-8")
            for font in set(re.findall(r'url\("([^"]+)"\)', css)) - seen:
                seen.add(font)
                total += (out / font.lstrip("/")).stat().st_size
        elif tag == "img":
            if first_screen and a.get("loading") == "lazy":
                continue
            choices = [a["src"]] + [part.split()[0] for part in a.get("srcset", "").split(",") if part.strip()]
        else:
            continue
        heaviest = max(choices, key=lambda ref: (out / ref.lstrip("/")).stat().st_size)
        if heaviest not in seen:
            seen.add(heaviest)
            total += (out / heaviest.lstrip("/")).stat().st_size
    return total


def build_into(folder: Path, config: dict | None = None) -> Path:
    """The site built from a copy of the repo's sources, with site.json changed as given."""
    src = folder / "src"
    src.mkdir()
    for name in ("site.json", "links.json"):
        shutil.copy(ROOT / name, src / name)
    for name in ("content", "templates", "assets", build.AS_THEY_ARE):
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
        if ON_SALE:                                 # 17zl: and the shop with the sale's code, which Etsy gives for it
            allowed.add(f"{shop}?coupon=BREWJAN50")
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
            if p["outcome"]:                    # 17e: a product may wait for its sentence; nothing is made up for it
                self.assertIn(p["outcome"], home.visible, key)
            for name in (f"{key}.webp", f"{key}-2x.webp"):
                self.assertTrue((self.out / "assets/img/cards" / name).is_file(), name)
            self.assertTrue(p["alt"], key)
            for link in p["links"]:
                self.assertIn(link["key"], LIVE, key)
            if p["guide"]:
                self.assertIn(p["guide"], [x["path"] for x in self.site.guides] + ["/habit-tracker/"], key)      # 17zj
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
            self.assertLessEqual(len(text_title), 60, name)          # 17k: every page, the pensions guide too
            description = page.meta("description")
            self.assertTrue(description and len(description) <= 155, name)
            self.assertEqual(len(page.headings["h1"]), 1, name)
            canonical = page.link("canonical")
            path = "/" + name.removesuffix("index.html") if name != "404.html" else "/404.html"
            self.assertEqual(canonical, "https://brewandpaper.co.uk" + path, name)
            self.assertIn("We use AI tools to help draft and build our files and this website", page.visible, name)
            self.assertIn(("a", {"href": "/about/#ai"}), page.tags, name)
            for prop in ("og:title", "og:description", "og:url", "og:image", "og:image:alt", "twitter:card"):
                self.assertTrue(page.meta(prop), f"{name}: {prop}")
            # 17l section 9: a 1200 by 630 picture in the brand's style on every page; home's shows the new hero
            # 17q: the free chart's page shows a render of the UK chart
            picture = {"index.html": "og-home.png", CHART_PAGE: "og-52-week-savings-challenge.png",
                       ONE_P_PAGE: "og-1p-savings-challenge.png",
                       HUNDRED_PAGE: "og-100-savings-challenge.png", HABIT_PAGE: "og-habit-tracker.png",
                       PRO_PAGE: "og-for-professionals.png"}.get(name, "og.png")
            self.assertEqual(page.meta("og:image"), f"https://brewandpaper.co.uk/assets/{picture}", name)
            self.assertEqual((page.meta("og:image:width"), page.meta("og:image:height")), ("1200", "630"), name)
            self.assertEqual(build.image_size(self.out / "assets" / picture), (1200, 630), name)
            self.assertEqual(page.meta("twitter:card"), "summary_large_image", name)
            self.assertEqual(page.meta("og:title"), html.unescape(m.group(1)), name)
            for block_type, block in page.jsonld:
                self.assertEqual(block_type, "application/ld+json", name)
                json.loads(block)
            titles.add(text_title)
            descriptions.add(description)
        self.assertEqual(len(titles), len(PAGES), "every title is different")
        self.assertEqual(len(descriptions), len(PAGES), "every description is different")

    # 17l: the story, the byline and the free printable checklists ----------------------------------------------------
    def test_the_story_is_on_home_and_about_signed_dom(self):
        """17l section 1: HQ's words, signed "Dom". On home, under the facts, in a grid with room for a photo beside it
        later and no empty box now; on About, first under "Who we are", then the one-person-shop line without the
        tagline sentence."""
        raw = self.raw["index.html"]
        story = raw[raw.index('<section class="story" id="why">'):]
        story = story[:story.index("</section>")]
        self.assertLess(raw.index('class="facts"'), raw.index('<section class="story"'), "under the facts")
        self.assertLess(raw.index('<section class="story"'), raw.index('<section class="family"'))
        self.assertIn('<div class="wrap story-grid">\n<div class="story-text">\n<h2>Why Brew &amp; Paper</h2>', story)
        self.assertIn(f"<p>{html.escape(STORY)}</p>\n<p class=\"signature\">Dom</p>", story)
        self.assertEqual(story.count("<div"), 2, "one panel of words, no empty box waiting for the photo")
        self.assertNotIn("<img", story)
        about = self.raw["about/index.html"]
        who = about[about.index('id="who-we-are"'):]
        who = who[:who.index("</section>")]
        self.assertLess(who.index(html.escape(STORY)), who.index('<p class="signature">Dom</p>'))
        self.assertLess(who.index('<p class="signature">Dom</p>'), who.index("a one-person shop run by"))
        self.assertNotIn("Our tagline says", who)
        self.assertIn("Every file is built to get one job done in short, calm sittings, without jargon.", who)

    def test_each_guide_has_a_byline_under_its_heading(self):
        """17l section 2: "Written by Dominic Howarth · Last reviewed <date>" under each guide's h1, the name linking to
        About; the "Last reviewed" line stays at the end."""
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            raw, page = self.raw[name], self.pages[name]
            byline = (f'<p class="byline">Written by <a href="/about/#who-we-are">{OWNER}</a> <span aria-hidden="true">'
                      f'·</span> Last reviewed <time datetime="{g["reviewed"]}">')
            h1 = build.keep_hyphenated_words(f'<h1>{html.escape(g["h1"])}</h1>')      # 17x: "15-minute" kept whole
            self.assertIn(f'{h1}\n{byline}', raw, name)
            date = (build.us_date if g["lang"] == "en-US" else build.long_date)(g["reviewed"])
            self.assertIn(f"Written by {OWNER} · Last reviewed {date}", page.visible, name)
            self.assertIn(f"Last reviewed: {date}", page.visible, name)
            self.assertGreater(page.visible.rindex("Last reviewed:"), page.visible.index("Written by"), name)

    def test_every_guide_links_to_its_free_printable_checklist(self):
        """17l section 8: a "Print the free checklist (PDF)" button under the byline and in the routine's box, to a PDF
        of one or two pages: A4, or US Letter for the US guide; the guide's own words (its fingerprint is current);
        one link, to the product's Share & Save listing; nothing that runs, submits or phones home."""
        sys.path.insert(0, str(ROOT))
        from tools import checklist_words
        folder = self.out / "assets" / "checklists"
        made = []
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            raw = self.raw[name]
            if name in NO_CHECKLIST:                     # 17s: its own print line and printable (test_mtd.py); 17v
                self.assertNotIn('class="checklist-pdf"', raw, name)
                continue
            # 17p: a guide whose name already ends in "checklist" doesn't get the word twice
            href = (f"/assets/checklists/{FUNERAL_PDF}" if g["slug"] == "funeral-wishes-checklist"
                    else f"/assets/checklists/brew-and-paper_{g['slug']}_checklist.pdf")
            button = f'<p class="checklist-pdf"><a class="button button-outline" href="{href}">Print the free checklist (PDF)</a></p>'
            self.assertEqual(raw.count(button), 2, name)
            self.assertLess(raw.index('<p class="byline">'), raw.index(button), name)
            self.assertLess(raw.index(button), raw.index('<p class="answer">'), f"{name}: straight under the byline")
            ritual = raw[raw.index('class="ritual"'):]
            self.assertIn(button, ritual[:ritual.index("</section>")], f"{name}: and in the routine's box")
            pdf = (folder / Path(href).name).read_bytes()
            made.append(Path(href).name)
            self.assertTrue(pdf.startswith(b"%PDF-"), name)
            self.assertLess(len(pdf), 100_000, name)
            boxes = re.findall(rb"/MediaBox \[ ([\d. ]+) \]", pdf)
            self.assertIn(len(boxes), (1, 2), f"{name}: one or two pages")
            self.assertEqual(len(re.findall(rb"/Type /Page\b(?!s)", pdf)), len(boxes), name)
            paper = b"0 0 612 792" if g["lang"] == "en-US" else b"0 0 595.2756 841.8898"
            self.assertEqual(set(boxes), {paper}, f"{name}: {'US Letter' if g['lang'] == 'en-US' else 'A4'}")
            keywords = re.findall(rb"/Keywords \(checklist ([0-9a-f]{16})\)", pdf)
            self.assertEqual(keywords, [checklist_words.fingerprint(self.site, g).encode()],
                             f"{name}: made from the guide as it is now (python tools/make_checklists.py)")
            _, url = checklist_words.product_line(self.site, g)
            self.assertRegex(url, r"^https://brewandpaper\.etsy\.com/listing/\d{10}$", name)
            self.assertEqual(re.findall(rb"/URI \(([^)]*)\)", pdf), [url.encode()], f"{name}: one link, to Etsy")
            self.assertNotRegex(pdf, rb"/(JavaScript|JS|OpenAction|Launch|SubmitForm|ImportData|AA|AcroForm)\b", name)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(made), "a PDF for each guide, and no other")
        self.assertEqual(checklist_words.FOOTER, "brewandpaper.co.uk · © 2026 Brew & Paper · General guidance, not "
                                                  "financial, legal, tax or medical advice.")
        footer = re.search(r'<p class="ai-line">(.*?) <a ', self.raw["index.html"]).group(1)
        self.assertEqual(checklist_words.ai_sentence(), html.unescape(footer), "the site footer's AI sentence exactly")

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
            self.assertEqual(sorted(types), ["Article", "BreadcrumbList", "FAQPage", "Organization"]
                             + (["VideoObject"] if name in VIDEO_PAGES else []), name)          # 17x
            article = next(i for i in graph if i["@type"] == "Article")
            self.assertTrue(article["dateModified"], name)
            faq = next(i for i in graph if i["@type"] == "FAQPage")
            marked = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq["mainEntity"]]
            visible = [tuple(x) for x in page.faq]
            self.assertEqual(marked, visible, f"{name}: the FAQ markup matches the visible questions word for word")
            most = {MTD_PAGE: 6, EW_PAGE: 10, DEBT_PAGE: 8, "what-exists-register/index.html": 6}.get(name, 5)              # 17z, 17zh: HQ's new questions
            self.assertTrue(3 <= len(visible) <= most, name)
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
            if name in OWN_PRINTABLE:                    # 17s: no product block, by HQ's choice
                self.assertNotIn("How Brew & Paper can help", page.headings["h2"], name)
                self.assertNotIn("help", g, name)
            else:
                self.assertIn("How Brew & Paper can help", page.headings["h2"], name)
                most = 3 if g["path"] == "/money/" else 2  # 17a: one card or two; 17g adds the Simple Budget to /money/
                self.assertTrue(1 <= len(g["help"]["products"]) <= most, name)
            self.assertIn("Questions and answers", page.headings["h2"], name)
            self.assertIn("Sources", page.headings["h2"], name)
            self.assertIn("Last reviewed:", page.visible, name)
            self.assertIn(build.GUIDANCE, page.visible, name)
            for s in g["sources"]:
                self.assertTrue(s["url"].startswith("https://") and s["checked"], name)
            first = page.visible.index(g["h1"])
            self.assertIn(g["answer"][:60], page.visible[first:first + 420 + 295 * (name in ON_SALE)],       # 17zl, 17zm: the strip
                          f"{name}: the answer comes straight after")

    def test_the_guides_lead_with_the_words_people_search_for(self):
        """17b: the title, h1 and opening answer of each guide carry the phrase people type."""
        guides = {g["path"]: g for g in self.site.guides}
        ew = guides["/getting-your-affairs-in-order/"]
        self.assertTrue(ew["title"].startswith("Getting your affairs in order"), ew["title"])
        self.assertIn("checklist", ew["title"])
        self.assertIn("England and Wales", ew["title"])
        self.assertEqual(ew["h1"], "Getting your affairs in order: what to put in an “if anything happens” file")
        self.assertTrue(ew["answer"].endswith("You might also hear it called an end of life planner, an emergency "
                                              "binder or a “when I'm gone” folder."))
        funeral = next(s for s in ew["sections"] if s["h2"] == "Your funeral wishes, and letters")
        self.assertIn("Anything you've already planned with a celebrant, faith leader or funeral director, and where "
                      "those notes are kept", funeral["list"])
        move = guides["/moving-in-later-life/"]
        self.assertIn("downsizing", move["answer"])
        self.assertIn("care home", move["answer"])
        self.assertTrue(any("downsizing" in s["h2"].lower() for s in move["sections"]))
        self.assertEqual(guides["/money/"]["answer"].count("weekly budget"), 1)
        us = guides["/us/emergency-binder/"]
        self.assertEqual(us["h1"], "What to put in an emergency binder: a checklist")
        self.assertEqual(us["title"], "What to put in an emergency binder: a checklist (US edition)")
        for g in self.site.guides:                      # the breadcrumb on the page and in the markup say the same
            page = self.pages[g["path"].lstrip("/") + "index.html"]
            graph = [item for _, b in page.jsonld for item in json.loads(b)["@graph"]]
            crumbs = next(i for i in graph if i["@type"] == "BreadcrumbList")
            self.assertEqual(crumbs["itemListElement"][-1]["name"], g["crumb"])
            self.assertIn(f"› {g['crumb']}", page.visible)
            self.assertEqual(next(i for i in graph if i["@type"] == "Article")["headline"], g["h1"])

    def test_the_england_and_wales_guide_lives_at_its_new_address(self):
        """17c: /if-anything-happens-file/ became /getting-your-affairs-in-order/ before launch, with no redirect.
        Nothing is built at the old address and nothing points to it."""
        new, old = "/getting-your-affairs-in-order/", "/if-anything-happens-file/"
        base = "https://brewandpaper.co.uk"
        page = self.pages[EW_PAGE]
        self.assertEqual(page.link("canonical"), base + new)
        self.assertEqual(page.meta("og:url"), base + new)
        graph = [item for _, b in page.jsonld for item in json.loads(b)["@graph"]]
        crumbs = next(i for i in graph if i["@type"] == "BreadcrumbList")
        self.assertEqual(crumbs["itemListElement"][-1]["item"], base + new)
        self.assertEqual(next(i for i in graph if i["@type"] == "Article")["url"], base + new)
        self.assertIn(f"<loc>{base}{new}</loc>", (self.out / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertIn(f"]({base}{new})", (self.out / "llms.txt").read_text(encoding="utf-8"))
        self.assertFalse((self.out / "if-anything-happens-file").exists())
        for path, text in self.all_text_files():
            self.assertNotIn(old, text, f"{path.relative_to(self.out)} still points to the old address")
        home = self.raw["index.html"]
        self.assertEqual(home.count(f'<p class="card-guide"><a href="{new}"'), 2, "the file's card and the set's")
        for name in ("what-exists-register/index.html", "moving-in-later-life/index.html"):
            self.assertIn(f'href="{new}"', self.raw[name], f"{name}: its link in the text and under More guides")
        self.assertEqual([g["path"] for g in self.site.guides],
                         [new, "/what-exists-register/", "/pensions-and-inheritance-tax/",
                          "/funeral-wishes-checklist/", "/moving-in-later-life/", "/money/", "/savings-challenges/",
                          "/first-budget/", "/debt-snowball-vs-avalanche/", "/making-tax-digital/",
                          "/could-your-family-find-your-money/", "/state-pension-tax-2027/", "/us/emergency-binder/"],
                         "the other guides keep their addresses")

    def test_the_excel_year_is_only_claimed_for_the_files_that_state_it(self):
        """17c: the register's own files give no year, so the site gives none for it. llms.txt says who we are."""
        register = self.pages["what-exists-register/index.html"]
        self.assertNotIn("2019", register.visible)
        self.assertIn(["Should I use Excel or Google Sheets?",
                       "Either. Our register works in Excel and in Google Sheets, with no macros."], register.faq)
        self.assertIn("Our spreadsheets work in Excel and in Google Sheets. The Money Kit and the Savings Challenge "
                      "Tracker need Excel 2019 or later. There are no macros, and the dropdown lists are yours to "
                      "edit.", self.pages["about/index.html"].visible)
        for name, page in self.pages.items():
            self.assertEqual("2019" in page.visible, name == "about/index.html", name)
        llms = (self.out / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("Brew & Paper is a one-person UK shop near Manchester, selling on Etsy, that makes", llms)
        self.assertNotIn("small UK shop", llms)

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
    def assert_no_claims_or_prices(self, text: str, where: str):
        text = text.replace("That's the only thing the site loads from another website.", "")   # 17m: HQ's privacy words
        for phrase in CLAIMS:
            self.assertNotIn(phrase, text.lower(), f"{where}: {phrase}")
        for price in PRICES:
            self.assertNotRegex(text, price, f"{where}: a price")

    def test_each_section_shows_one_from_price_and_the_note_once(self):
        """17l section 4: each of the three sections says its lowest price once, under its heading, from one data file
        HQ keeps; "UK prices, as shown on Etsy." comes once, by the first. No card has a price."""
        prices = json.loads((ROOT / "content" / "prices.json").read_text(encoding="utf-8"))
        self.assertEqual(prices["_comment"], "HQ updates these if prices change. The lowest price in each section must "
                                             "stay true.")
        self.assertEqual(prices["from"], {"if-anything-happens": "£7.99", "money": "£1", "home-and-family": "£1"})
        raw = self.raw["index.html"]
        families = re.findall(r'<section class="family" id="([\w-]+)">(.*?)</section>', raw, re.S)
        self.assertEqual([key for key, _ in families], list(prices["from"]))
        for n, (key, body) in enumerate(families):
            lines = FROM_LINE.findall(body)
            self.assertEqual(len(lines), 1, f"{key}: one From line")
            note = ' <span class="from-note">UK prices, as shown on Etsy.</span>' if n == 0 else ""
            self.assertEqual(lines[0], f'<p class="from"><strong>From {prices["from"][key]}</strong>{note}</p>', key)
            self.assertRegex(body, r'</h2>\n?<p class="from">', f"{key}: straight under the heading")
            for card in re.findall(r'<article class="card.*?</article>', body, re.S):
                self.assertNotRegex(Page(card).visible, PRICES[0], f"{key}: a price on a card")
        self.assertEqual(len(FROM_LINE.findall(raw)), 3)
        self.assertEqual(raw.count("UK prices, as shown on Etsy."), 1)
        for name, page_raw in self.raw.items():
            if name in CHART_PAGES:         # 17q, 17r: the page's tracker's "From" price, shown the same way
                key, now = ("habit-tracker", "£2.99") if name == HABIT_PAGE else ("savings-challenge-tracker", "£3.49")
                tracker = prices["products"][key]
                self.assertEqual(FROM_LINE.findall(page_raw), [
                    f'<p class="from"><strong>From {tracker}</strong> <span class="from-note">UK prices, as shown on '
                    f'Etsy.</span></p>'])
                self.assertEqual(tracker, now)
            elif name != "index.html":
                self.assertNotIn('class="from"', page_raw, name)

    def test_no_claims_prices_ratings_testimonials_or_products_that_arent_live(self):
        """No claims and no prices anywhere we talk about our files. A guide's own explanations are the exception
        (17h): there, amounts and "the first" are arithmetic ("£10 across the first four weeks", "the first debt
        clears in month 13"), so they're checked sentence by sentence, and a sentence that names one of our files, the
        shop or Etsy is held to the rule."""
        for name, page in self.pages.items():
            text = page.visible
            if name in GUIDES:
                rest = GUIDE_WORDS.sub("", self.raw[name])
                if name not in OWN_PRINTABLE:
                    self.assertIn("How Brew &amp; Paper can help", rest, name)
                self.assertNotIn('class="answer"', rest, name)
                self.assertNotIn('class="ritual"', rest, name)
                self.assertNotIn('id="questions"', rest, name)
                self.assert_no_claims_or_prices(Page(rest).visible, name)
            elif name == "index.html":          # 17l: the only prices are the sections' "From" lines
                self.assert_no_claims_or_prices(Page(FROM_LINE.sub("", self.raw[name])).visible, name)
            elif name in CHART_PAGES:
                # 17q, 17r: the page is arithmetic, so its amounts are allowed; what it says about our files (the help
                # section, less its "From" line) is held to the rule, and no claim appears anywhere on it
                help_box = re.search(r'<section class="help" id="help">.*?</section>', self.raw[name], re.S).group(0)
                self.assert_no_claims_or_prices(Page(FROM_LINE.sub("", help_box)).visible, name)
                for phrase in CLAIMS:           # 17z: "£1 in the first" envelope is arithmetic, not a claim
                    self.assertNotIn(phrase, text.lower().replace("put £1 in the first, £2", ""), f"{name}: {phrase}")
            elif name == PRO_PAGE:              # 17ze: each edition's price, on its own card and nowhere else
                self.assert_no_claims_or_prices(Page(re.sub(r'<p class="edition-price">[^<]+</p>', "",
                                                            self.raw[name])).visible, name)
            else:
                self.assert_no_claims_or_prices(text, name)
            self.assertNotRegex(text.lower(), r"★|☆|\bstars?\b|\brating|\breviews? say|\btestimonial", name)
            # 17o: the one quote HQ allows, the celebrant's, on its two guides (test_felicitys_quote) and, 17ze, the
            # page for professionals
            self.assertEqual(self.raw[name].count("<blockquote"), 1 if name in (*QUOTED, PRO_PAGE) else 0, name)
            self.assertNotIn("<q>", self.raw[name], name)
            for product in NOT_LIVE:
                self.assertNotIn(product.lower(), text.lower(), f"{name}: {product} isn't live")
        ours = [p["name"].lower() for p in self.site.products.values()] + ["brew & paper", "etsy"]
        named = 0
        for g in self.site.guides:
            for sentence in (s for part in guide_words(g) for s in sentences(part)):
                if any(word in sentence.lower() for word in ours):
                    named += 1
                    self.assert_no_claims_or_prices(sentence, g["path"])
        self.assertGreater(named, 0, "the sentences that name our files are found, and checked")

    def test_life_admin_pages_avoid_will_as_a_verb_where_it_could_mean_the_document(self):
        for name in (EW_PAGE, "what-exists-register/index.html", US_PAGE,
                     "moving-in-later-life/index.html"):
            text = self.pages[name].visible.replace(PENSIONS_H1, "")         # 17j: HQ's h1, under More guides
            for line in ("What will my executor have to do?",                # 17z, 17za: HQ's lines, as written,
                         "What documents will my family need to register my death?",      # and only these
                         "What if the solicitors who hold my will have closed?", "tell them where the signed will is"):
                text = text.replace(line, "")
            for m in re.finditer(r"\b(\w+) will (\w+)", text):
                before, after = m.group(1).lower(), m.group(2).lower()
                self.assertIn(before, {"a", "your", "valid", "the", "their", "new", "made", "own", "living"},
                              f"{name}: “{m.group(0)}” reads as the verb")

    # 4. nothing from anyone else's server, no cookies -------------------------------------------------------------
    def test_no_request_goes_to_a_third_party_but_the_analytics_beacon(self):
        """Nothing from anyone else's server but Cloudflare Web Analytics' beacon (17m): no other script, font,
        picture or frame, and no JavaScript of our own but the debt calculator, (17s) the Making Tax Digital checker
        and (17zb) the savings challenge calculator."""
        for name, page in self.pages.items():
            for tag, a in page.tags:
                if tag == "script" and a.get("src") == BEACON_SRC:              # 17m: the one, exactly as given
                    self.assertEqual(a, {"type": "module", "src": BEACON_SRC,
                                         "data-cf-beacon": '{"token": "' + TOKEN + '"}'}, name)
                    continue
                if tag in ("img", "source", "iframe", "video", "audio", "embed", "object", "script"):
                    src = a.get("src", "") + a.get("srcset", "") + a.get("data", "")
                    self.assertFalse(src.startswith(("http:", "https:", "//")), f"{name}: {tag} {src}")
                if tag == "script" and name in VIDEO_PAGES and a.get("src") == build.VIDEO_JS:     # 17x: our own
                    self.assertEqual(a, {"src": build.VIDEO_JS, "defer": None}, name)
                elif tag == "script" and name in ON_SALE and a.get("src") == build.SALE_JS:       # 17zl: our own
                    self.assertEqual(a, {"src": build.SALE_JS, "defer": None}, name)
                elif tag == "script" and name == DEBT_PAGE and "src" in a:      # 17j: the debt calculator, our own
                    self.assertEqual(a, {"src": build.CALCULATOR_JS, "defer": None}, name)
                elif tag == "script" and name == MTD_PAGE and "src" in a:     # 17s: the checker, our own
                    self.assertEqual(a, {"src": build.CHECKER_JS, "defer": None}, name)
                elif tag == "script" and name in SAVINGS_CALCULATORS and "src" in a:                # 17zb: our own
                    self.assertEqual(a, {"src": build.SAVINGS_JS, "defer": None}, name)
                elif tag == "script":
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

    def test_every_page_has_one_cloudflare_beacon_with_our_token(self):
        """17m section 1: the snippet exactly as Cloudflare gave it, just before </body>, from the shared template, so
        a new page gets it too; once on every page, with our token, and nowhere else."""
        template = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertEqual(template.count(BEACON), 1)
        self.assertIn(BEACON + "\n</body>", template)
        for path, text in self.all_text_files():
            where = path.relative_to(self.out).as_posix()
            if where in self.raw:
                self.assertEqual(text.count(BEACON), 1, where)
                self.assertTrue(text.rstrip().endswith(BEACON + "\n</body>\n</html>"), f"{where}: just before </body>")
                self.assertEqual(text.count(TOKEN), 1, where)
                self.assertEqual(text.count("cloudflareinsights"), 1 + (where in WITH_POLICY) * 2, where)
            else:
                self.assertNotIn(TOKEN, text, where)
        self.assertEqual(sorted(self.raw), sorted(PAGES))
        for path in (ROOT / "content").rglob("*.json"):
            self.assertNotIn("cloudflareinsights", path.read_text(encoding="utf-8"), path.name)

    def test_the_old_no_trackers_or_analytics_wording_is_gone(self):
        """17m section 2: wherever the site said it had no analytics or loaded nothing from other websites, it now says
        HQ's paragraph; the old wording is nowhere, in the built site or the repo's own files."""
        for path, text in self.all_text_files():
            self.assertNotRegex(Page(text).visible if path.suffix == ".html" else text, OLD_PRIVACY, path.name)
        for path in ROOT.rglob("*"):
            if (path.is_file() and ".git" not in path.parts and path.suffix in (".json", ".html", ".md", ".txt")
                    and "docs" not in path.relative_to(ROOT).parts[:1] and path.name != "CHANGELOG.md"):
                self.assertNotRegex(path.read_text(encoding="utf-8"), OLD_PRIVACY, path.relative_to(ROOT).as_posix())
        about = json.loads((ROOT / "content" / "pages" / "about.json").read_text(encoding="utf-8"))
        self.assertEqual(about["description"], "Who we are, how our spreadsheets and fillable PDFs work, how we use AI, "
                                               "and how to reach us. This site sets no cookies.")
        privacy = next(s for s in about["sections"] if s["id"] == "privacy")
        self.assertEqual(privacy["paras"], [PRIVACY])
        self.assertEqual(self.raw["about/index.html"].count("Cloudflare Web Analytics, which counts"), 1)

    def test_the_footer_shows_the_social_links_as_ordinary_links(self):
        """17b: Instagram and Pinterest from site.json, on every page: plain links, same tab, rel=noopener. They are
        links, not requests, so the test above has nothing to say about them; it still fails on a script, font,
        picture or frame from anywhere else."""
        want = {"https://www.instagram.com/brewandpaperuk/": "Instagram",
                "https://uk.pinterest.com/brewandpaper/": "Pinterest"}
        self.assertEqual({self.site.config["instagram_url"]: "Instagram",
                          self.site.config["pinterest_url"]: "Pinterest"}, want)
        for name, raw in self.raw.items():
            footer = raw[raw.index('<footer class="site-footer">'):]
            for url, label in want.items():
                self.assertIn(f'<a href="{url}" rel="noopener">{label}</a>', footer, name)
            self.assertNotIn("target=", raw, f"{name}: every link opens in the same tab")
            shown = re.sub(r"<script.*?</script>", "", raw, flags=re.S)       # sameAs in the markup isn't a link
            self.assertEqual(shown.count("instagram.com") + shown.count("pinterest.com"), 2,
                             f"{name}: only the footer's two links")
        with tempfile.TemporaryDirectory() as tmp:
            out = build_into(Path(tmp), {"instagram_url": "", "pinterest_url": ""})
            for name in PAGES:
                raw = (out / name).read_text(encoding="utf-8")
                self.assertNotIn("Instagram", raw, name)
                self.assertNotIn("Pinterest", raw, name)

    def test_about_says_what_the_host_logs(self):
        """17b: GitHub, as the host, logs IP addresses, so About says so and nothing says "collects nothing". The source
        is kept with the paragraph. 17m: and it says we count visits with Cloudflare Web Analytics, in HQ's words."""
        about = self.pages["about/index.html"].visible
        self.assertIn(PRIVACY, about)
        self.assertIn("Brew & Paper is a one-person shop run by Dominic Howarth in Saddleworth, England. Every file is "
                      "built to get one job done in short, calm sittings, without jargon.", about)     # 17l
        self.assertNotIn("Our tagline says", about)
        for path, text in self.all_text_files():
            self.assertNotRegex(text.lower(), r"collects? nothing", path.name)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("logs visitors' IP addresses", readme)
        privacy = next(s for s in self.site.pages["about"]["sections"] if s["id"] == "privacy")
        self.assertTrue(privacy["source"]["url"].startswith("https://docs.github.com/en/pages/"))
        self.assertEqual(privacy["source"]["checked"], "2026-12-02")

    # 5. nothing private ------------------------------------------------------------------------------------------
    def test_nothing_private_is_in_the_built_site(self):
        """17d allows exactly one email address and one personal name: the shop's address, and the owner's name once,
        in About's "Who we are". 17l adds each guide's byline and its Article's author: twice on each guide."""
        allowed_email = self.site.config["contact_email"]
        self.assertEqual(allowed_email, EMAIL)
        named = 0
        allowed = {"about/index.html": 1} | {name: 2 for name in GUIDES}
        for path, text in self.all_text_files():
            named += text.count(OWNER)
            where = path.relative_to(self.out).as_posix()
            self.assertEqual(text.count(OWNER), allowed.get(where, 0), where)
            if where not in allowed:
                self.assertNotIn(OWNER.split()[1], text, path.name)
            self.assertEqual(text.count(OWNER.split()[1]), text.count(OWNER), f"{path.name}: the surname on its own")
            for word in ("gmail", "hotmail", "outlook.com", "yahoo"):
                self.assertNotIn(word, text.lower(), f"{path.name}: a personal email service")
            for pattern in (r"docs\.google\.com", r"drive\.google\.com", r"sheets\.google\.com", r"/copy\b",
                            r"OneDrive", r"C:\\", r"Users[\\/]", r"\.etsy\.com/your/", r"masters?[- ]link"):
                self.assertNotRegex(text, pattern, f"{path.relative_to(self.out)}: {pattern}")
            for email in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text):
                if path.suffix == ".svg" and email.startswith("w3.org"):
                    continue
                if email == OTHER_EMAILS.get(path.relative_to(self.out).as_posix()):      # 17v
                    continue
                self.assertEqual(email, allowed_email, f"{path.relative_to(self.out)}: {email}")
        self.assertEqual(named, 1 + 2 * len(GUIDES), "once in About, and in each guide's byline and author")
        self.assertEqual(self.site.config["owner"], OWNER)
        self.assertIn(f"a one-person shop run by {OWNER} in Saddleworth, England", self.pages["about/index.html"].visible)

    def test_nothing_private_is_in_the_repo_either(self):
        """The public repo's own files: no master or copy links, no private paths, no email but site.json's, and the
        owner's name only in About's words, in site.json (17l: for the guides' bylines) and the pages they build
        (and the tests that check them)."""
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or path.suffix not in (".py", ".json", ".html", ".css",
                                                                                ".md", ".txt", ".xml", ".svg"):
                continue
            text = path.read_text(encoding="utf-8")
            if path.name in ("test_site.py", "test_design.py"):
                continue
            for pattern in (r"docs\.google\.com", r"drive\.google\.com", r"/copy\b", r"OneDrive", r"C:\\",
                            r"Users[\\/]"):
                self.assertNotRegex(text, pattern, f"{path.relative_to(ROOT)}: {pattern}")
            where = path.relative_to(ROOT).as_posix()
            for email in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text):
                if path.suffix == ".svg" and email.startswith("w3.org"):
                    continue
                if email == OTHER_EMAILS.get(where.removeprefix("docs/")) or email == OTHER_EMAILS.get(where):
                    continue                                                                  # 17v
                self.assertEqual(email, EMAIL, f"{where}: {email}")
            if where not in ["content/pages/about.json", "site.json", "docs/about/index.html"] + [f"docs/{g}" for g in GUIDES]:
                self.assertNotIn(OWNER.split()[1], text, where)

    # 7. weight and US spelling ---------------------------------------------------------------------------------
    def test_every_page_weighs_300_kb_or_less_with_its_pictures(self):
        """The page, its stylesheet, its fonts and every picture, each picture at the heaviest file its srcset offers:
        what a sharp screen fetches (17d). No screen fetches more.

        17e: the home page is held to that for what loads before any scrolling. It has a card for every product, each
        picture sharp at a phone's full width, and a card's picture loads only as it's scrolled to, so the whole page
        read to its end weighs the first screen plus, at most, a 2x picture for each card. Every picture and the
        fonts are held to their own sizes, so that sum can't grow by more than a card at a time.

        17l: each picture has a 3x file too (840 px for a card), for a phone's sharp screen, so the whole home page is
        the first screen plus, at most, a 3x picture for each card; the hero is bigger, the register readable on it."""
        for name in self.pages:
            home = name == "index.html"
            total = page_weight(self.out, name, first_screen=home)
            self.assertLessEqual(total, 300 * 1024, f"{name}: {total:,} bytes")
        first, whole = (page_weight(self.out, "index.html", first_screen=screen) for screen in (True, False))
        cards = len(self.site.products)
        extra = sum(limit - PICTURE_BYTES["card-3x"] for limit in LARGER_3X.values())                     # 17zd
        self.assertLessEqual(whole, first + cards * PICTURE_BYTES["card-3x"] + extra,
                             f"the home page, read to its end: {whole:,}")
        img = self.out / "assets" / "img"
        for key in self.site.products:
            self.assertLessEqual((img / "cards" / f"{key}.webp").stat().st_size, PICTURE_BYTES["card"], key)
            self.assertLessEqual((img / "cards" / f"{key}-2x.webp").stat().st_size, PICTURE_BYTES["card-2x"], key)
            self.assertLessEqual((img / "cards" / f"{key}-3x.webp").stat().st_size,
                                 LARGER_3X.get(key, PICTURE_BYTES["card-3x"]), key)
        self.assertLessEqual((img / "hero.webp").stat().st_size, PICTURE_BYTES["hero"])
        self.assertLessEqual((img / "hero-2x.webp").stat().st_size, PICTURE_BYTES["hero-2x"])
        self.assertLessEqual((img / "hero-3x.webp").stat().st_size, PICTURE_BYTES["hero-3x"])
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        self.assertIn("CARD_BYTES, CARD_2X_BYTES, CARD_3X_BYTES = 7_000, 16_000, 30_000", tool)
        self.assertIn("HERO_BYTES, HERO_2X_BYTES, HERO_3X_BYTES = 30_000, 64_000, 110_000", tool)
        self.assertLessEqual(sum((self.out / f.lstrip("/")).stat().st_size for f in FONTS), 45_000, "the three fonts")

    # 17e: the brand's fonts, the new product, the linked answers ------------------------------------------------------
    def test_the_brand_fonts_are_served_from_this_site_with_their_licences(self):
        css = (self.out / "assets" / "site.css").read_text(encoding="utf-8")
        faces = re.findall(r'@font-face \{ font-family: "([^"]+)"; src: url\("([^"]+)"\) format\("woff2"\);\s+'
                           r'font-weight: (\d+); font-style: normal; font-display: swap;'
                           r'(?: unicode-range: [^;]+; size-adjust: [^;]+;)? \}', css)
        self.assertEqual(faces, [("Fraunces", FONTS[0], "600"), ("Atkinson Hyperlegible", FONTS[1], "400"),
                                 ("Atkinson Hyperlegible", FONTS[2], "700"),
                                 ("Atkinson Hyperlegible", DIGIT_FONTS[0], "400"),      # 17n: the figures, listed last
                                 ("Atkinson Hyperlegible", DIGIT_FONTS[1], "700")])     # so they're used for 0 to 9
        self.assertEqual((css.count("@font-face"), css.count("font-display: swap")), (5, 5))
        self.assertEqual(sorted(set(re.findall(r'url\("([^"]+)"\)', css))), sorted(FONTS + DIGIT_FONTS),
                         "and nothing else is fetched")
        manifest = json.loads((ROOT / "tools" / "fonts.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(manifest), sorted(Path(f).name for f in FONTS + DIGIT_FONTS))
        for font in FONTS + DIGIT_FONTS:
            data = (self.out / font.lstrip("/")).read_bytes()
            self.assertEqual(data[:4], b"wOF2", f"{font} is WOFF2")
            made = manifest[Path(font).name]
            self.assertEqual((len(data), hashlib.sha256(data).hexdigest()), (made["bytes"], made["sha256"]),
                             f"{font} is the file tools/prepare_fonts.py made")
        # each device's own fonts stay as the fallback
        self.assertRegex(css, r'--serif: "Fraunces", "Iowan Old Style", [^;]*Georgia, serif;')
        self.assertRegex(css, r'--sans: "Atkinson Hyperlegible", system-ui, [^;]*Arial, sans-serif;')
        self.assertRegex(css, r"h1, h2, h3 \{ font-family: var\(--serif\);[^}]*font-weight: 600; \}")
        # the heading font is preloaded on every page, and it is the only preload
        for name, page in self.pages.items():
            preloads = [a for tag, a in page.tags if tag == "link" and a.get("rel") == "preload"]
            self.assertEqual(preloads, [{"rel": "preload", "href": FONTS[0], "as": "font", "type": "font/woff2",
                                         "crossorigin": None}], name)
            links = [a.get("rel") for tag, a in page.tags if tag == "link"]
            self.assertLess(links.index("preload"), links.index("stylesheet"), name)
        # all three fonts are under the SIL Open Font License 1.1, which goes with them; none reserves its name
        folder = self.out / "assets" / "fonts"
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         sorted([Path(f).name for f in FONTS + DIGIT_FONTS]
                                + ["OFL-Fraunces.txt", "OFL-AtkinsonHyperlegible.txt", "OFL-Arimo.txt"]))
        for name, owner in (("OFL-Fraunces.txt", "The Fraunces Project Authors"),
                            ("OFL-AtkinsonHyperlegible.txt", "Braille Institute of America"),
                            ("OFL-Arimo.txt", "The Arimo Project Authors")):
            text = (folder / name).read_text(encoding="utf-8")
            self.assertIn("SIL OPEN FONT LICENSE Version 1.1", text, name)
            self.assertRegex(text, rf"^Copyright 20\d\d {owner}", name)
            self.assertNotRegex(text, r"(?i)with reserved font name", name)

    def test_the_figures_have_a_plain_zero_from_arimo_on_this_site_and_in_the_checklists(self):
        """17n, option A: Atkinson Hyperlegible's zero is slashed, so the figures 0 to 9 are Arimo's, cut to the ten
        figures and served from this site with Arimo's licence beside them, drawn at DIGITS_SIZE_ADJUST so they stand
        as tall as Atkinson Hyperlegible's own. Each checklist PDF embeds the same figures, and every figure in its
        Atkinson Hyperlegible words is drawn in them; its headings stay Fraunces, as on the site."""
        css = (self.out / "assets" / "site.css").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "tools" / "fonts.json").read_text(encoding="utf-8"))
        tool = (ROOT / "tools" / "prepare_fonts.py").read_text(encoding="utf-8")
        adjust = float(re.search(r"^DIGITS_SIZE_ADJUST = ([\d.]+)$", tool, re.M).group(1))
        self.assertEqual(adjust, 0.971, "0.668 em (Atkinson Hyperlegible's figures) over 0.688 em (Arimo's)")
        for font, weight in zip(DIGIT_FONTS, ("400", "700")):
            self.assertTrue(font.startswith("/assets/fonts/"), f"{font}: from this site")
            face = re.search(r'@font-face \{ font-family: "Atkinson Hyperlegible"; src: url\("%s"\) format\("woff2"\);'
                             r'\s+font-weight: %s; font-style: normal; font-display: swap; unicode-range: U\+0030-0039; '
                             r'size-adjust: ([\d.]+)%%; \}' % (re.escape(font), weight), css)
            self.assertTrue(face, f"{font}: for the figures only, in the words' family")
            self.assertEqual(float(face.group(1)), round(adjust * 100, 1), font)
            made = manifest[Path(font).name]
            self.assertEqual(made["characters"], [[0x30, 0x39]], f"{font}: the ten figures and nothing else")
            self.assertEqual(made["size_adjust"], f"{adjust * 100:g}%", font)
            self.assertLess(made["bytes"], 2_500, font)
        self.assertIn("Copyright", (self.out / "assets" / "fonts" / "OFL-Arimo.txt").read_text(encoding="utf-8"))
        self.assertEqual(re.findall(r"url\((?![\"']?/)[^)]*\)", css), [], "nothing in the stylesheet from elsewhere")
        for pdf_path in sorted((self.out / "assets" / "checklists").glob("*.pdf")):
            name, pdf = pdf_path.name, pdf_path.read_bytes()
            fonts = set(re.findall(rb"/BaseFont /[A-Z]{6}\+([\w-]+)", pdf))
            self.assertLessEqual({b"AtkinsonHyperlegible-Regular", b"AtkinsonHyperlegible-Bold", b"Arimo-Regular",
                                  b"Arimo-Bold"}, fonts, name)
            self.assertEqual(len(fonts), 5, f"{name}: and Fraunces")
            self.assertEqual(pdf.count(b"/FontFile2"), len(fonts), f"{name}: each font embedded in the file")
            runs = pdf_text_runs(pdf)
            self.assertGreater(len(runs), 40, name)
            figures = [words for font, words in runs if font.startswith("Arimo-")]
            self.assertIn("2026", figures, f"{name}: the footer's year")
            self.assertEqual([w for w in figures if not re.fullmatch(r"[0-9]+", w)], [], f"{name}: figures only")
            slashed = [w for font, w in runs if font.startswith("AtkinsonHyperlegible") and re.search(r"[0-9]", w)]
            self.assertEqual(slashed, [], f"{name}: no figure in Atkinson Hyperlegible's own, with its slashed zero")
        tool = (ROOT / "tools" / "make_checklists.py").read_text(encoding="utf-8")
        self.assertIn("from tools.prepare_fonts import DIGITS, DIGITS_SIZE_ADJUST", tool, "the same figures, the same size")

    def test_every_character_the_site_shows_is_in_its_fonts(self):
        manifest = json.loads((ROOT / "tools" / "fonts.json").read_text(encoding="utf-8"))
        for font, made in manifest.items():
            have = {code for first, last in made["characters"] for code in range(first, last + 1)}
            if font.startswith("arimo-digits-"):            # 17n: the figures alone, over Atkinson Hyperlegible's
                self.assertEqual(have, set(range(0x30, 0x3A)), font)
                continue
            self.assertGreater(len(have), 200, font)
            for name, page in self.pages.items():
                words = page.visible + "".join(a.get("alt", "") for _, a in page.tags)
                missing = sorted({c for c in words if not c.isspace() and ord(c) not in have})
                self.assertEqual(missing, [], f"{name}: not in {font}, so another font would draw them")

    def test_the_debt_payoff_tracker_has_its_card_and_its_share_and_save_link(self):
        raw = self.raw["index.html"]
        money = raw[raw.index('<section class="family" id="money">'):raw.index('<section class="family" '
                                                                              'id="home-and-family">')]
        names = re.findall(r"<h3>([^<]+)</h3>", money)
        self.assertEqual(names.index("Debt Payoff Tracker"), names.index("Savings Challenge Tracker") + 1,
                         "in Money, after the Savings Challenge Tracker")
        card = next(c for c in re.findall(r'<article class="card card-\w+">\n.*?</article>', money, re.S)
                    if "<h3>Debt Payoff Tracker</h3>" in c)
        self.assertIn('<p class="card-kicker">Debt payoff tracker · spreadsheet</p>\n<h3>Debt Payoff Tracker</h3>\n'
                      '<p class="card-format">Spreadsheet for Excel and Google Sheets · snowball, avalanche or your own '
                      'order</p>', card)
        link = "https://brewandpaper.etsy.com/listing/4626128490"
        self.assertIn(f'<a class="button" href="{link}" rel="noopener" aria-label="See it on Etsy: Debt Payoff Tracker">'
                      f'See it on Etsy</a>', card)
        self.assertEqual(self.site.etsy("debt-payoff-tracker"), link)
        self.assertEqual(re.findall(r'href="([^"]*etsy[^"]*)"', card), [link], "one link to Etsy, the Share & Save one")
        self.assertIn('src="/assets/img/cards/debt-payoff-tracker.webp"', card)
        self.assertIn('<p class="card-outcome">See your debt-free date, and keep it true with each month&#x27;s '
                      'statement.</p>', card, "17f: HQ's sentence")
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        self.assertIn('"debt-payoff-tracker": "debt-tracker/listing/bp_debt_img1_hero_v1.png"', tool)
        self.assertIn("- Debt Payoff Tracker (Spreadsheet for Excel and Google Sheets · snowball, avalanche or your own "
                      "order): See your debt-free date, and keep it true with each month's statement.\n",
                      (self.out / "llms.txt").read_text(encoding="utf-8"))

    def test_the_product_list_is_one_file_and_an_entry_is_a_few_lines(self):
        catalogue = json.loads((ROOT / "content" / "products.json").read_text(encoding="utf-8"))
        needs = {"key", "name", "kicker", "family", "colour", "outcome", "format", "alt", "guide", "links"}
        families = [f["key"] for f in catalogue["families"]]
        for p in catalogue["products"]:
            self.assertEqual(set(p) - {"guide_words"}, needs, p["key"])          # 17zk: optional
            self.assertIn(p["family"], families, p["key"])
            self.assertEqual([set(link) - {"only_on"} for link in p["links"]],
                             [{"key", "label"}] + [{"key", "short"}] * (len(p["links"]) - 1), p["key"])
            for link in p["links"]:             # 17zi: a link may be on its guide's card alone
                self.assertEqual(link.get("only_on", "guide"), "guide", p["key"])
        for word in needs | {"only_on"}:
            self.assertIn(word, catalogue["_about"], "the file says what an entry needs")
        order = [families.index(p["family"]) for p in catalogue["products"]]
        self.assertEqual(order, sorted(order), "the file is in the order the home page shows")
        for source in ("build.py", "templates/base.html", "assets/site.css"):          # nothing about one product is
            text = (ROOT / source).read_text(encoding="utf-8")                         # written anywhere else
            for p in catalogue["products"]:
                self.assertNotIn(f'"{p["key"]}"', text, source)
                self.assertNotIn(p["kicker"], text, source)
        self.assertEqual(self.site.products["subscription-sort-out"]["family"], "money", "17e: a money tool")
        self.assertEqual(self.site.products["if-anything-happens-file-us"]["outcome"],
                         "A calm record of what exists and what you'd want, written for life in the US.")
        self.assertEqual(self.site.products["debt-payoff-colouring-pack"]["outcome"],
                         "Four trackers to colour in and a payments log, for paying your debts down.")

    # 17f: every product complete, the two new cards ----------------------------------------------------------------
    def test_every_product_has_its_listing_numbers_two_pictures_and_alt_text(self):
        """17f: each product in content/products.json has a listing number for every link it names, its two card
        pictures (4:3, 280 and 560 px wide), and words for its picture."""
        listings = self.site.links["listings"]
        cards = self.out / "assets" / "img" / "cards"
        for key, p in self.site.products.items():
            for link in p["links"]:
                self.assertRegex(listings.get(link["key"], ""), r"^\d{10}$", f"{key}: {link['key']}")
            self.assertEqual(build.image_size(cards / f"{key}.webp"), (280, 210), key)
            self.assertEqual(build.image_size(cards / f"{key}-2x.webp"), (560, 420), key)
            self.assertEqual(build.image_size(cards / f"{key}-3x.webp"), (840, 630), key)      # 17l
            self.assertRegex(p["alt"], r"^[A-Z].{30,}\.$", f"{key}: its picture's words")
        alts = [p["alt"] for p in self.site.products.values()]
        self.assertEqual(len(alts), len(set(alts)), "each picture has its own words")
        self.assertEqual(sorted(path.name for path in cards.iterdir()),
                         sorted(f"{key}{size}.webp" for key in self.site.products for size in ("", "-2x", "-3x")),
                         "and no picture for a product that isn't on the site")

    def test_the_simple_budget_and_the_book_tracker_have_their_cards(self):
        """17f sections 2 and 3: the Simple Budget straight after the Money Kit, with its UK edition's button and its
        other edition in the "Also:" line; the Book Tracker last in Home and family, with the listing's mulberry band
        and no guide. Their pictures are cut from screenshots of the products themselves. 17l: the Simple Budget's is
        its listing's own tablet and phone on the wooden table, and the Book Tracker's a clean render on a device. 17zd:
        the Simple Budget's is HQ's own card picture."""
        raw = self.raw["index.html"]
        order = [key for key, p in self.site.products.items() if p["family"] == "money"]
        self.assertEqual(order[:3], ["money-kit", "paycheck-budget", "simple-budget"])            # 17zl
        family = [key for key, p in self.site.products.items() if p["family"] == "home-and-family"]
        self.assertEqual(family[-5:], ["medication-tracker", "meal-planner", "habit-tracker", "wedding-planner",    # 17zj, 17zm
                                       "book-tracker"])
        cards = {re.search(r"<h3>(.*?)</h3>", c).group(1): c
                 for c in re.findall(r'<article class="card card-\w+">\n.*?</article>', raw, re.S)}
        budget, books = cards["Simple Budget"], cards["Book Tracker"]
        self.assertTrue(budget.startswith('<article class="card card-slate">'))
        self.assertIn('<p class="card-kicker">Budget spreadsheet · beginners</p>', budget)
        self.assertIn('<p class="card-format">Spreadsheet for Excel and Google Sheets · UK edition, and a $, £ or € '
                      'edition</p>', budget)
        self.assertIn('<p class="card-outcome">See what&#x27;s left to spend this month on one tab, with no '
                      'jargon.</p>', budget)
        uk, other = (f"https://brewandpaper.etsy.com/listing/{n}" for n in ("4631734994", "4631736840"))
        self.assertIn(f'<a class="button" href="{uk}" rel="noopener" aria-label="See the UK edition on Etsy: Simple '
                      f'Budget">See the UK edition on Etsy</a>', budget)
        self.assertIn(f'<span class="also-item">Also: <a href="{other}" rel="noopener" aria-label="$, £ or € edition: '
                      f'Simple Budget, on Etsy">$, £ or € edition</a></span>', budget)
        self.assertIn('<a href="/money/" aria-label="Read the guide: Simple Budget">Read the guide</a>', budget)
        self.assertTrue(books.startswith('<article class="card card-mulberry">'))
        self.assertIn("--mulberry: #6E3E54;", (self.out / "assets" / "site.css").read_text(encoding="utf-8"))
        self.assertIn('<p class="card-kicker">Book tracker · spreadsheet</p>', books)
        self.assertIn('<p class="card-outcome">Your reading year at a glance, with a bookshelf that fills itself as '
                      'you finish each book.</p>', books)
        self.assertEqual(re.findall(r'href="([^"]*etsy[^"]*)"', books),
                         ["https://brewandpaper.etsy.com/listing/4631738662"])
        self.assertNotIn("card-guide", books, "no guide, like the Emergency Information Card")
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        self.assertIn('"simple-budget": ("website-cards/website-card_simple-budget_2026-12-23.png", 30_000),', tool)
        self.assertIn('"book-tracker": ("website-screens/books-dashboard-tablet.png", "website-screens/books-library-'
                      'phone.png"),', tool)

    # 17zd: three cards with HQ's own pictures, and two facts ---------------------------------------------------------
    def test_three_money_cards_have_their_new_pictures_and_words(self):
        """17zd section 1: pictures already in a card's shape, used whole, each with HQ's words, on every page that
        shows the card."""
        tool = (ROOT / "tools" / "prepare_assets.py").read_text(encoding="utf-8")
        table = tool[tool.index("CARD_SHAPED = {"):tool.index("CARD = (280, 210)")]
        self.assertEqual(re.findall(r'"([\w-]+)": \("website-cards/website-card_\1_2026-12-23\.png", ([\d_]+)\)', table),
                         [("money-kit", "30_000"), ("savings-challenge-tracker", "45_000"), ("simple-budget", "30_000")])
        for key, alt in {
                "money-kit": "The Money Kit's left to spend figure, £338.90, above its chart of money in and money out.",
                "savings-challenge-tracker": "Three of the tracker's savings challenges, partly filled in: 52-week, 100 "
                                             "envelopes and penny a day.",
                "simple-budget": "The Simple Budget's left to spend figure, £617.26, above its spending table."}.items():
            self.assertEqual(self.site.products[key]["alt"], alt)
            shown = [a["alt"] for page in self.pages.values() for tag, a in page.tags
                     if tag == "img" and a["src"] == f"/assets/img/cards/{key}.webp"]
            self.assertGreaterEqual(len(shown), 2, f"{key}: on the home page and a guide")
            self.assertEqual(set(shown), {alt}, key)

    def test_the_files_page_count_and_the_money_kits_month(self):
        """17zd section 2: the England and Wales file has 44 pages since its version 1.2 (the US edition, 42), and the
        Money Kit's left to spend is for the month, so its card doesn't say each week."""
        self.assertIn("already laid out: 44 pages to type into", self.raw["getting-your-affairs-in-order/index.html"])
        for path, text in self.all_text_files():
            self.assertNotIn("41 pages", text, path.relative_to(self.out))
            self.assertNotIn("left to spend each week", text.replace("&#x27;", "'"), path.relative_to(self.out))
        self.assertEqual(self.site.products["money-kit"]["outcome"],
                         "Know what's left to spend, with a 15-minute check-in on a Sunday.")

    # 17g: Google's verification file, and the Simple Budget on the money guide -----------------------------------
    def test_googles_verification_file_is_served_exactly_as_written(self):
        """17g section 1: one line, copied byte for byte, with nothing added but an optional final newline: no
        template, head, header, footer, fonts or scripts. The built file and the one in docs/ are both checked."""
        for where in (self.out, ROOT / "docs"):
            data = (where / GOOGLE_FILE).read_bytes()
            self.assertIn(data, (GOOGLE_LINE, GOOGLE_LINE + b"\n"), where)
        self.assertEqual((self.out / GOOGLE_FILE).read_bytes(), (ROOT / build.AS_THEY_ARE / GOOGLE_FILE).read_bytes())

    def test_the_verification_file_is_in_no_sitemap_llms_txt_or_page(self):
        """17g section 1: it isn't a page, so the sitemap lists exactly the pages (seven then, nine since 17h, ten
        since 17j, twelve since 17o), and neither the sitemap, llms.txt nor any page names it."""
        sitemap = (self.out / "sitemap.xml").read_text(encoding="utf-8")
        self.assertEqual(sitemap.count("<loc>"), 20)          # 17zj: the habit chart; 17q, 17r, 17zb: the free charts' pages; 17s: MTD; 17v: two;
        # 17ze: the page for professionals
        for path, text in self.all_text_files():
            if path.name != GOOGLE_FILE:
                for word in (GOOGLE_FILE, GOOGLE_FILE.removesuffix(".html"), "google-site-verification"):
                    self.assertNotIn(word, text, path.relative_to(self.out))

    def test_every_money_product_card_on_the_money_guide_has_its_listing_numbers(self):
        """17g section 2: the money guide's cards, the Simple Budget straight after the Money Kit, each with the
        listing numbers products.json and links.json give it, in the same order, and the same sentence, button and
        "Also" line as on the home page. The guide's Last reviewed date stays: nothing in its sources changed."""
        listings = self.site.links["listings"]
        by_name = {p["name"]: key for key, p in self.site.products.items()}

        def cards(name):
            return {re.search(r"<h3>(.*?)</h3>", c).group(1): c
                    for c in re.findall(r'<article class="card card-\w+">\n.*?</article>', self.raw[name], re.S)}

        guide, home = cards("money/index.html"), cards("index.html")
        self.assertEqual(list(guide), ["Money Kit", "Simple Budget", "Savings Challenge Tracker"])
        for name, card in guide.items():
            p = self.site.products[by_name[name]]
            self.assertEqual(p["family"], "money", name)
            want = [f"https://brewandpaper.etsy.com/listing/{listings[link['key']]}" for link in p["links"]]
            self.assertEqual(re.findall(r'href="(https://brewandpaper\.etsy\.com[^"]*)"', card), want, name)
            if p["guide"] == "/money/":
                self.assertNotIn("card-guide", card, f"{name}: no link to the page it's on")
            else:       # 17i: the Savings Challenge Tracker reads the savings guide
                self.assertIn(f'<p class="card-guide"><a href="{p["guide"]}" ', card, name)

            def words(c):     # its picture's words, kicker, name, format, sentence, button and "Also" line
                return (re.search(r'alt="[^"]*"', c).group(0), c[c.index('<div class="card-text">'):c.index(
                    '<div class="card-below">')], re.findall(r'<p class="card-also">.*?</p>', c))

            self.assertEqual(words(card), words(home[name]), f"{name}: the same card as on the home page")
        budget = guide["Simple Budget"]
        self.assertIn("https://brewandpaper.etsy.com/listing/4631734994", budget.split("card-also")[0])
        self.assertIn('Also: <a href="https://brewandpaper.etsy.com/listing/4631736840"', budget)
        self.assertNotRegex(self.pages["money/index.html"].visible, r"[£$€]\s?\d", "no prices")
        money = next(g for g in self.site.guides if g["path"] == "/money/")
        self.assertEqual(money["reviewed"], "2026-12-02")

    def test_the_money_guide_says_what_the_colouring_pack_holds(self):
        """The fact HQ corrected on the pack's card in 17e: four trackers and a payments log, not five trackers."""
        text = self.pages["money/index.html"].visible
        self.assertIn("Debt Payoff Colouring Pack has four trackers to colour in and a payments log.", text)
        for name, page in self.pages.items():
            self.assertNotIn("five trackers", page.visible.lower(), name)

    def test_a_web_address_in_questions_and_answers_is_a_link(self):
        """17e: "gov.uk/make-will" in an answer is a link, as it is in Sources, and the page it goes to is one of
        the guide's sources."""
        address = re.compile(r"\b[\w-]+(?:\.[\w-]+)*\.(?:uk|com|org|gov|net|us)/[\w./-]*\w")
        links = {}
        for name in GUIDES:
            raw = self.raw[name]
            faq = raw[raw.index('<section class="faq" id="questions">'):]
            faq = faq[:faq.index("</section>")]
            self.assertEqual(address.findall(re.sub(r"<a [^>]*>.*?</a>", "", faq, flags=re.S)), [],
                             f"{name}: an address that isn't a link")
            self.assertNotIn("](", faq, f"{name}: a link left as it was typed")
            sources = raw[raw.index('<section class="sources" id="sources">'):]
            for href, words in re.findall(r'<a href="([^"]+)" rel="noopener">([^<]+)</a>', faq):
                if (words, href) not in LINKS_17Z.get(name, []) + LINKS_17ZH.get(name, []):
                    self.assertEqual(href, f"https://www.{words}", f"{name}: the words are the address they go to")
                self.assertIn(f'<li><a href="{href}" rel="noopener">', sources, f"{name}: {href} is in Sources")
                links.setdefault(name, []).append(href)
        new = {name: [url for _, url in found] for name, found in LINKS_17Z.items()}
        zh = {name: [url for _, url in found] for name, found in LINKS_17ZH.items()}        # first, last and the only ones
        self.assertEqual(links, new | {EW_PAGE: [
            *zh[EW_PAGE], "https://www.gov.uk/make-will", "https://www.gov.uk/power-of-attorney",
            "https://www.gov.uk/inherits-someone-dies-without-will", *new[EW_PAGE]],
            DEBT_PAGE: new[DEBT_PAGE] + zh[DEBT_PAGE],
            **{name: zh[name] for name in ("moving-in-later-life/index.html", "what-exists-register/index.html")}})
        for g in self.site.guides:                       # the same answers for a search engine, as plain words
            for q in g["faq"]:
                plain = build.LINK.sub(r"\1", q["a"])
                self.assertNotRegex(plain, r"[\[\]]|https?://", g["path"])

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

    # 17h: two new guides, savings challenges and snowball vs avalanche ---------------------------------------
    NEW_GUIDES = {SAVINGS_PAGE: "/savings-challenges/", DEBT_PAGE: "/debt-snowball-vs-avalanche/"}

    def new_guide(self, path: str) -> dict:
        return next(g for g in self.site.guides if g["path"] == path)

    def test_both_new_guides_build_with_one_canonical_address_and_no_noindex(self):
        """17h: each has an h1, a description, an answer and one canonical URL, and neither has noindex."""
        for name, path in self.NEW_GUIDES.items():
            page, raw = self.pages[name], self.raw[name]
            self.assertEqual(page.headings["h1"], [self.new_guide(path)["h1"]], name)
            self.assertTrue(page.meta("description"), name)
            self.assertEqual(raw.count('<p class="answer">'), 1, name)
            canonical = [a["href"] for tag, a in page.tags if tag == "link" and a.get("rel") == "canonical"]
            self.assertEqual(canonical, ["https://brewandpaper.co.uk" + path], name)
            self.assertNotIn("noindex", raw, name)
            self.assertEqual(self.new_guide(path)["published"], "2026-12-04", name)
            self.assertEqual(self.new_guide(path)["reviewed"], "2026-12-30" if name == SAVINGS_PAGE else "2026-12-28", name)   # 17zj

    def test_the_new_guides_come_straight_after_the_money_guide_everywhere(self):
        """17h: in the sitemap, llms.txt, the home page's guide list and About's, and among the money guide's related
        links."""
        want = ["/money/", "/savings-challenges/", "/debt-snowball-vs-avalanche/", "/us/emergency-binder/"]
        base = "https://brewandpaper.co.uk"

        def in_order(found):
            return [p for p in found if p in want]

        sitemap = (self.out / "sitemap.xml").read_text(encoding="utf-8")
        self.assertEqual(in_order(re.findall(rf"<loc>{base}(/[^<]*)</loc>", sitemap)), want)
        llms = (self.out / "llms.txt").read_text(encoding="utf-8")
        self.assertEqual(in_order(re.findall(rf"\]\({base}(/[^)]*)\)", llms)), want)
        home = self.raw["index.html"]
        guide_list = home[home.index('<ul class="guide-list">'):]
        self.assertEqual(in_order(re.findall(r'<a href="(/[^"#]*)"', guide_list[:guide_list.index("</ul>")])), want)
        about = self.raw["about/index.html"]
        self.assertEqual(in_order(re.findall(r'<a href="(/[^"#]*)"', about[about.index('<section id="guides">'):])), want)
        money = self.new_guide("/money/")
        self.assertEqual(money["related"], ["/what-exists-register/", "/savings-challenges/",
                                            "/debt-snowball-vs-avalanche/", "/first-budget/"])     # 17o: and the last
        more = self.raw["money/index.html"]
        more = more[more.index('id="more-guides"'):]
        for path in ("/savings-challenges/", "/debt-snowball-vs-avalanche/"):
            self.assertIn(f'<li><a href="{path}">{build.esc(self.new_guide(path)["h1"])}</a></li>', more, path)

    def test_every_source_in_the_debt_guide_is_an_absolute_https_address(self):
        """17h: five sources, each https with a host, checked by HQ on 4 December 2026; the two advice links in the
        text go to two of them. 17w: and HQ's three on how an APR is worked out, checked on 17 December 2026."""
        g = self.new_guide("/debt-snowball-vs-avalanche/")
        self.assertEqual(len(g["sources"]), 16)          # 17z: and six for its three new questions; 17zh: two more
        urls = [s["url"] for s in g["sources"]]
        for s in g["sources"]:
            parts = urlsplit(s["url"])
            self.assertEqual((parts.scheme, bool(parts.netloc)), ("https", True), s["text"])
            at = urls.index(s["url"])
            self.assertEqual(s["checked"], "2026-12-04" if at < 5 else "2026-12-17" if at < 8 else
                             "2026-12-22" if at < 14 else "2026-12-28", s["text"])
        self.assertEqual(urls[5:8], ["https://handbook.fca.org.uk/handbook/concapp1/concapp1s2",
                                    "https://www.consumerfinance.gov/rules-policy/regulations/1026/14/",
                                    "https://www.consumerfinance.gov/ask-cfpb/what-is-a-daily-periodic-rate-on-a-credit-"
                                    "card-en-46/"])
        raw = self.raw[DEBT_PAGE]
        for words, url in (("GOV.UK", urls[2]), ("MoneyHelper&#x27;s debt advice locator", urls[3])):
            self.assertIn(f'<a href="{url}" rel="noopener">{words}</a>', raw)
        self.assertIn("This guide is arithmetic and a routine", self.pages[SAVINGS_PAGE].visible)
        self.assertEqual(self.new_guide("/savings-challenges/")["sources"], [])

    def test_each_new_guides_files_are_in_products_json(self):
        """17h: the Savings Challenge Tracker and the 2027 pack (UK first, the US edition as its "Also" link), and the
        Debt Payoff Tracker and the colouring pack, each card as on the home page."""
        for path, keys in (("/savings-challenges/", ["savings-challenge-tracker", "savings-challenge-pack"]),
                           ("/debt-snowball-vs-avalanche/", ["debt-payoff-tracker", "debt-payoff-colouring-pack"])):
            self.assertEqual(self.new_guide(path)["help"]["products"], keys, path)
            for key in keys:
                self.assertIn(key, self.site.products, path)
        pack = self.site.products["savings-challenge-pack"]["links"]
        self.assertEqual([link["key"] for link in pack], ["savings-challenge-pack-uk", "savings-challenge-pack-us"])
        listings = self.site.links["listings"]
        raw = self.raw[SAVINGS_PAGE]
        self.assertLess(raw.index(f'/listing/{listings["savings-challenge-pack-uk"]}"'),
                        raw.index(f'Also: <a href="https://brewandpaper.etsy.com/listing/'
                                  f'{listings["savings-challenge-pack-us"]}"'))

    def test_the_worked_example_is_hqs_to_the_month_and_the_pound(self):
        """17h: three debts and 300 a month; minimums fixed, the rest on one debt at a time. The guide's months and
        interest are what this works out. 17w: a month's interest by UK rules for APR, (1 + APR)^(1/12) - 1, worked
        here without rounding to the penny, gives HQ's figures to the penny."""
        debts = {"store card": (500, 0.199, 20), "card A": (2000, 0.299, 60), "card B": (3500, 0.249, 90)}

        def pay_off(order):
            owed = {k: float(d[0]) for k, d in debts.items()}
            interest, month, first = 0.0, 0, None
            while any(v > 0.005 for v in owed.values()):
                month += 1
                for k in owed:                              # a month's interest
                    added = owed[k] * ((1 + debts[k][1]) ** (1 / 12) - 1)
                    owed[k] += added
                    interest += added
                left = 300.0
                for k in owed:                              # every minimum
                    pay = min(owed[k], debts[k][2])
                    owed[k] -= pay
                    left -= pay
                for k in order:                             # the rest, one debt at a time
                    pay = min(owed[k], left)
                    owed[k] -= pay
                    left -= pay
                if first is None and any(v <= 0.005 for v in owed.values()):
                    first = month
            return month, interest, first

        avalanche = pay_off(["card A", "card B", "store card"])
        snowball = pay_off(["store card", "card A", "card B"])
        self.assertEqual((avalanche[0], round(avalanche[1], 2), avalanche[2]), (26, 1613.92, 13))
        self.assertEqual((snowball[0], round(snowball[1], 2), snowball[2]), (26, 1668.54, 4))
        text = self.pages[DEBT_PAGE].visible
        self.assertIn("debt-free in 26 months, with about £1,614 in interest. The first debt clears in month 13.", text)
        self.assertIn("debt-free in 26 months, with about £1,669 in interest. The first debt clears in month 4.", text)
        self.assertEqual(round(snowball[1]) - round(avalanche[1]), 55)
        self.assertIn("The avalanche saved about £55. The snowball cleared its first debt nine months sooner.", text)
        self.assertIn("We worked this out with UK rules for APR: a UK APR already includes compounding, so a month's "
                      "interest is a little under the APR divided by 12. The minimum payments stay fixed. Real cards "
                      "add interest daily, so a lender's own figures will differ a little.", text)
        self.assertIn("in our example, both took 26 months.", text)
        for old in ("1,873", "1,946", "£73", "27 months", "divided by 12, and"):
            self.assertNotIn(old, self.raw[DEBT_PAGE], old)
        self.assertEqual(avalanche[2] - snowball[2], 9)

    def test_the_savings_totals_are_the_arithmetic(self):
        """17h: "We worked out every total ourselves": each figure the savings guide gives, worked out here."""
        weeks = range(1, 53)
        days_2027 = 365
        figures = {"£1,378": sum(weeks), "£10 across the first four weeks": sum(weeks[:4]),
                   "£202 across the last four": sum(weeks[-4:]), "£5,050": sum(range(1, 101)),
                   "saves £1,275": sum(range(1, 51)), "up to £3.65 on 31 December": days_2027 / 100,
                   "£667.95": days_2027 * (days_2027 + 1) / 2 / 100, "about £101 a week": sum(range(1, 101)) / 50,
                   "about £12.80 a week": round(days_2027 * (days_2027 + 1) / 2 / 100 / (days_2027 / 7), 1),
                   "which saves £689": sum(weeks) / 2}
        text = self.pages[SAVINGS_PAGE].visible
        for words, value in figures.items():
            self.assertIn(words, text)
            shown = float(re.search(r"£([\d,.]+)", words).group(1).replace(",", ""))
            self.assertAlmostEqual(shown, value, places=2, msg=words)

    # 17i: HQ's answers on the two new guides -----------------------------------------------------------------
    BULLETS = {SAVINGS_PAGE: ["The three challenges, side by side", "A monthly savings challenge",          # 17zg
                              "Small challenges to join in January",                                    # 17zh
                              "Making the 100 envelope challenge fit", "Which one to pick"],
               DEBT_PAGE: ["How each method works", "A worked example"],
               PENSIONS_PAGE: ["What changes on 6 April 2027"],          # 17j: its other list keeps its tick boxes
               BUDGET_PAGE: ["What comes off your pay (2026 to 2027)", "Everyday spending",
                             "A simple order for your money"],                # 17o: Bills to plan for keeps them
               MTD_PAGE: ["Who needs to use it, and when", "What you'll need to do",     # 17s: plain bullets
                          "Who doesn't have to use it"],
               MONEY_FOUND_PAGE: ["If someone has died: free services that help"],             # 17v
               PENSION_TAX_PAGE: ["What changes in April 2027", "How the Pension Tax Allowance works",
                                  "Who may still pay tax"]}
    EXPLAINERS = (SAVINGS_PAGE, DEBT_PAGE)

    def test_hqs_explainer_lists_are_plain_bullets_and_nothing_else_changes(self):
        """17i: a section's `style` may be "bullets" (tick boxes stay the default). HQ named five lists, the worked
        example's two results among them; every other list on every guide keeps its tick boxes, and the routines stay
        numbered steps."""
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            raw = self.raw[name]
            bullets = [s["h2"] for s in g["sections"] if s.get("style") == "bullets"]
            self.assertEqual(bullets, self.BULLETS.get(name, []), name)
            self.assertEqual({s.get("style", "checklist") for s in g["sections"]} - {"checklist", "bullets"}, set())
            blocks = re.findall(r'<ul class="bullets">\n(.*?)</ul>', raw, re.S)
            lists = [items for s in g["sections"] for items in             # 17s: and short lists under an h3
                     ([s["list"]] if s.get("style") == "bullets" else []) + [sub["list"] for sub in s.get("sublists", [])]]
            self.assertEqual(len(blocks), len(lists), name)
            for block, items in zip(blocks, lists):
                self.assertEqual(block, "".join(f"<li>{self.site.inline(i)}</li>\n" for i in items), name)
            ritual = raw[raw.index('<section class="ritual"'):]
            ritual = ritual[:ritual.index("</section>")]
            self.assertEqual(ritual.count("<li>"), len(g["ritual"]["steps"]), name)
            self.assertIn("<ol>", ritual, name)
            self.assertNotIn("<input", ritual, name)
        debt = self.raw[DEBT_PAGE]
        for result in ("<li>Avalanche, card A first: debt-free in 26 months", "<li>Snowball, store card first: "):
            self.assertIn(result, debt)
        for name in self.EXPLAINERS:
            self.assertNotIn('type="checkbox"', self.raw[name], f"{name}: every list on it is bullets")
        g = json.loads(json.dumps(self.new_guide("/savings-challenges/")))
        g["sections"][0]["style"] = "stars"
        with self.assertRaises(ValueError):
            self.site.guide(g)

    def test_the_explainer_guides_print_and_short_of_time_lines(self):
        """17i: on the two explainer guides only, "… does the working out for you"; the checklist guides keep their
        lines, but for 17j's, whose "Short of time?" line says "this list". 17n: every guide has the same print line,
        now that its checklist has a PDF of its own."""
        explainers = {SAVINGS_PAGE: "Savings Challenge Tracker", DEBT_PAGE: "Debt Payoff Tracker"}
        for g in self.site.guides:
            name = g["path"].lstrip("/") + "index.html"
            text = self.pages[name].visible
            if name in explainers:
                self.assertEqual(g["kind"], "explainer", name)
                self.assertIn(PRINT_TIP, text)
                self.assertIn(f"Short of time? Our {explainers[name]} does the working out for you. See it on Etsy",
                              text)
                self.assertNotIn("this checklist", text.lower(), name)
            elif name in NO_CHECKLIST:                  # 17s: HQ's print line, and no "Short of time?" line
                self.assertNotIn(PRINT_TIP, text)
                self.assertNotIn("Short of time?", text)
                self.assertEqual(self.raw[name].count('<p class="print-line">'), 2 if name in OWN_PRINTABLE else 0, name)
            else:
                self.assertNotIn("kind", g, name)
                self.assertIn(PRINT_TIP, text)
                own = {PENSIONS_PAGE: "has this list already laid out.",                       # 17j
                       FUNERAL_PAGE: "has space for your wishes already laid out.",            # 17o
                       BUDGET_PAGE: "has these categories ready to fill in.",
                       MONEY_FOUND_PAGE: "has this list already laid out."}.get(name, "has this checklist already laid out.")
                self.assertIn(own, text)
                self.assertNotIn("does the working out for you", text)
        self.assertEqual(len(explainers) + 9 + len(NO_CHECKLIST), len(self.site.guides))      # 17v: nine checklists
        g = json.loads(json.dumps(self.new_guide("/savings-challenges/")))
        g["kind"] = "essay"
        with self.assertRaises(ValueError):
            self.site.guide(g)

    def test_the_savings_guide_counts_the_packs_challenges_as_its_card_does(self):
        """17i: eight savings challenges on 12 pages, as the pack's card and listing say; never "12 trackers"."""
        intro = self.new_guide("/savings-challenges/")["help"]["intro"]
        self.assertTrue(intro.endswith("Prefer paper? The 2027 Savings Challenge pack has eight savings challenges to "
                                       "colour in, on 12 pages."), intro)
        self.assertIn("Eight savings challenges", self.site.products["savings-challenge-pack"]["outcome"])
        self.assertNotIn("12 trackers", self.raw[SAVINGS_PAGE])

    def test_four_cards_read_the_guide_that_fits_them(self):
        """17i: the Savings Challenge Tracker and the 2027 pack link to the savings guide, the Debt Payoff Tracker and
        the colouring pack to snowball vs avalanche; every other card is as it was. A card on its own guide's page
        has no "Read the guide" line."""
        want = {"savings-challenge-tracker": "/savings-challenges/", "savings-challenge-pack": "/savings-challenges/",
                "debt-payoff-tracker": "/debt-snowball-vs-avalanche/",
                "debt-payoff-colouring-pack": "/debt-snowball-vs-avalanche/"}
        was = {"what-exists-register": "/what-exists-register/", "if-anything-happens-file":
               "/getting-your-affairs-in-order/", "register-and-file-set": "/getting-your-affairs-in-order/",
               "if-anything-happens-file-us": "/us/emergency-binder/", "money-kit": "/money/", "simple-budget": "/money/",
               "subscription-sort-out": "/money/", "later-life-move-planner": "/moving-in-later-life/",
               "emergency-information-card": "", "medication-tracker": "", "book-tracker": "",
               "paycheck-budget": "", "meal-planner": "",                                               # 17zl, 17zm
               "habit-tracker": "/habit-tracker/", "wedding-planner": ""}                                # 17zj: its free chart
        self.assertEqual({k: p["guide"] for k, p in self.site.products.items()}, want | was)
        home = self.raw["index.html"]
        for key, path in want.items():
            name = build.esc(self.site.products[key]["name"])
            line = f'<a href="{path}" aria-label="Read the guide: {name}">Read the guide</a>'
            self.assertEqual(home.count(line), 1, key)
            own = self.raw[path.lstrip("/") + "index.html"]
            self.assertNotIn(f'aria-label="Read the guide: {name}"', own, f"{key} on its own guide")

    # 17j: the pensions and inheritance tax guide, structured data on every page --------------------------------
    def pensions(self) -> dict:
        return next(g for g in self.site.guides if g["path"] == "/pensions-and-inheritance-tax/")

    # 17o: two new guides, the share line and the celebrant's quote -----------------------------------------------
    def test_the_two_17o_guides_are_built_with_hqs_words(self):
        """17o: the schema every guide has, HQ's words as written (8 December 2026), published and reviewed the day
        they were built, each in its place in the home page's list, with its related links, its products, its own
        "Short of time?" line, its sources as HQ checked them, the "guidance, not advice" note and one canonical
        address."""
        want = {
            FUNERAL_PAGE: dict(
                path="/funeral-wishes-checklist/",
                title="Funeral wishes checklist: what to write down for your family",
                h1="Funeral wishes checklist: what would you want your family to know?",
                crumb="Funeral wishes checklist",
                sections=[("The big choices", "checklist", 6), ("The personal touches", "checklist", 6),
                          ("The people", "checklist", 3), ("Donating your organs or your body", None, 0),
                          ("If you have a pre-paid funeral plan", None, 0), ("Where to keep your wishes", None, 0)],
                ritual="The routine: a 20-minute first draft", faq=4,
                products=["if-anything-happens-file", "what-exists-register"],
                related=["/getting-your-affairs-in-order/", "/what-exists-register/", "/pensions-and-inheritance-tax/"],
                callout="Short of time? Our If Anything Happens File has space for your wishes already laid out. "
                        "See it on Etsy.",
                sources=7, after="/pensions-and-inheritance-tax/"),
            BUDGET_PAGE: dict(
                path="/first-budget/",
                title="Your first budget in the UK: a simple way to start",
                h1="How do you make your first budget in the UK?",
                crumb="Your first budget",
                sections=[("What comes off your pay (2026 to 2027)", "bullets", 5), ("Bills to plan for", "checklist", 9),
                          ("Everyday spending", "bullets", 4), ("A simple order for your money", "bullets", 4),
                          ("Starting your savings", None, 0)],
                ritual="The routine: a 15-minute payday check-in", faq=4,
                products=["simple-budget", "money-kit"],
                related=["/money/", "/savings-challenges/", "/debt-snowball-vs-avalanche/"],
                callout="Short of time? Our Simple Budget has these categories ready to fill in. See the UK edition on "
                        "Etsy",
                sources=9, before="/debt-snowball-vs-avalanche/"),      # 17za: and MoneyHelper's locator
        }
        order = [g["path"] for g in self.site.guides]
        home = self.raw["index.html"]
        guide_list = home[home.index('<ul class="guide-list">'):]
        listed = re.findall(r'<a href="(/[^"#]*)"', guide_list[:guide_list.index("</ul>")])
        self.assertEqual(listed, order)
        for name, w in want.items():
            g = next(x for x in self.site.guides if x["path"] == w["path"])
            page, raw = self.pages[name], self.raw[name]
            self.assertEqual((g["title"], g["h1"], g["crumb"], g["eyebrow"]),
                             (w["title"], w["h1"], w["crumb"], "A guide for the UK"))
            self.assertEqual(page.headings["h1"], [w["h1"]])
            self.assertEqual((g["published"], g["reviewed"]),                       # 17z: the budget guide again
                             ("2026-12-09", "2026-12-22" if name == BUDGET_PAGE else "2026-12-09"))
            self.assertNotIn("kind", g, "a checklist guide, with the checklist guides' lines")
            self.assertEqual([(s["h2"], s.get("style", "checklist") if s.get("list") else None, len(s.get("list", [])))
                              for s in g["sections"]], w["sections"])
            ticks = sum(n for _, style, n in w["sections"] if style == "checklist")
            self.assertEqual(raw.count('type="checkbox"'), ticks, name)
            self.assertEqual((g["ritual"]["h2"], len(g["ritual"]["steps"]), len(g["faq"])), (w["ritual"], 4, w["faq"]))
            self.assertEqual(g["help"]["products"], w["products"])
            self.assertEqual(g["related"], w["related"])
            callout = re.search(r'<p class="callout">(.*?)</p>', raw, re.S).group(1)
            self.assertTrue(html.unescape(re.sub(r"<[^>]+>", "", callout)).startswith(w["callout"]), callout)
            self.assertEqual(len(g["sources"]), w["sources"])
            for s in g["sources"]:
                new = s["url"].endswith("/debt-advice-locator")                                    # 17za
                self.assertEqual(s["checked"], "2026-12-22" if new else "2026-12-08", s["text"])
                # 17p: the other guides' style, a colon after the publisher, the notes in brackets kept
                publisher, _, title = s["text"].partition(": ")
                self.assertTrue(title and "," not in publisher, s["text"])
                self.assertTrue(s["url"].startswith("https://"), s["url"])
                self.assertIn(f'{build.esc(s["text"])}</a>, checked {"22" if new else "8"} December 2026', raw)
            self.assertIn(build.GUIDANCE, page.visible)
            self.assertIn(PRINT_TIP, page.visible)
            self.assertNotIn("noindex", raw)
            canonical = [a["href"] for tag, a in page.tags if tag == "link" and a.get("rel") == "canonical"]
            self.assertEqual(canonical, [f"https://brewandpaper.co.uk{w['path']}"])
            if "after" in w:
                self.assertEqual(order[order.index(w["after"]) + 1], w["path"])
            else:
                self.assertEqual(order[order.index(w["before"]) - 1], w["path"])
            for where in ("sitemap.xml", "llms.txt"):
                self.assertIn(f"https://brewandpaper.co.uk{w['path']}", (self.out / where).read_text(encoding="utf-8"))
        self.assertIn("/funeral-wishes-checklist/", self.new_guide("/getting-your-affairs-in-order/")["related"])
        for path in ("/money/", "/savings-challenges/"):
            self.assertIn("/first-budget/", self.new_guide(path)["related"], path)
        self.assertIn("£180 a year in 2026 to 2027", self.pages[BUDGET_PAGE].visible)

    def test_the_two_17o_guides_articles_are_in_their_structured_data(self):
        """17o: 17j's Article picks up both guides: headline, description, language, dates, address and author."""
        for name in (FUNERAL_PAGE, BUDGET_PAGE):
            g = next(x for x in self.site.guides if x["path"].lstrip("/") + "index.html" == name)
            graph = [item for _, b in self.pages[name].jsonld for item in json.loads(b)["@graph"]]
            article = next(i for i in graph if i["@type"] == "Article")
            url = f"https://brewandpaper.co.uk{g['path']}"
            self.assertEqual((article["headline"], article["description"], article["inLanguage"]),
                             (g["h1"], g["description"], "en-GB"), name)
            self.assertEqual((article["datePublished"], article["dateModified"], article["url"]),
                             ("2026-12-09", "2026-12-22" if name == BUDGET_PAGE else "2026-12-09", url), name)
            self.assertEqual(article["author"]["name"], OWNER)
            self.assertEqual(len(next(i for i in graph if i["@type"] == "FAQPage")["mainEntity"]), len(g["faq"]))

    def test_every_guide_has_the_share_line_once_just_above_its_related_links(self):
        """17o, and on every guide since 17p (HQ): "Know someone who'd find this useful? Send them this page.", plain
        words with no button and no script, once, just above the related links. It isn't in the print layout or the
        checklist PDFs, and no other page has it."""
        line = f'<p class="share">{build.esc(SHARE)}</p>'
        self.assertEqual(build.SHARE_LINE, SHARE)
        css = (self.out / "assets" / "site.css").read_text(encoding="utf-8")
        for name in PAGES:
            raw = self.raw[name]
            self.assertEqual(raw.count(line), 1 if name in GUIDES else 0, name)
            self.assertEqual(raw.count(SHARE.replace("'", "&#x27;")), 1 if name in GUIDES else 0, name)
            if name in GUIDES:
                # where the related links start; the US guide has none, so where they would be, above its sources
                after = ('\n<section class="related" id="more-guides">' if '<section class="related"' in raw
                         else '\n<section class="sources" id="sources">')
                self.assertIn(line + after, raw, name)
                self.assertLess(raw.index('<section class="faq"'), raw.index(line), name)
                self.assertEqual(self.pages[name].visible.count(SHARE), 1, name)
        hidden = [sel for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css[css.index("@media print"):])
                  if re.search(r"display:\s*none", body)]
        self.assertTrue(any(".share" in {s.strip() for s in sel.split(",")} for sel in hidden), "not printed")
        tools = "".join((ROOT / "tools" / f).read_text(encoding="utf-8") for f in ("make_checklists.py",
                                                                                    "checklist_words.py"))
        self.assertNotIn("Know someone", tools, "not in the checklist PDFs")
        for g in self.site.guides:
            self.assertNotIn("share", g, f"{g['path']}: the build adds the line, so no guide has its own")

    def test_a_checklist_named_for_a_guide_ending_in_checklist_says_it_once(self):
        """17p: the funeral wishes guide's PDF is brew-and-paper_funeral-wishes-checklist.pdf; every other guide's is
        brew-and-paper_<guide>_checklist.pdf. Nothing in the built site points at the old name, and it isn't there."""
        g = self.new_guide("/funeral-wishes-checklist/")
        self.assertEqual(self.site.checklist_path(g), f"/assets/checklists/{FUNERAL_PDF}")
        self.assertEqual(self.site.checklist_path({"slug": "money"}), "/assets/checklists/brew-and-paper_money_checklist.pdf")
        old = "funeral-wishes-checklist_checklist"
        self.assertFalse((self.out / "assets" / "checklists" / f"brew-and-paper_{old}.pdf").exists())
        self.assertFalse((ROOT / "assets" / "checklists" / f"brew-and-paper_{old}.pdf").exists())
        self.assertTrue((self.out / "assets" / "checklists" / FUNERAL_PDF).exists())
        for path, text in self.all_text_files():
            self.assertNotIn(old, text, path.relative_to(self.out))
        self.assertEqual(self.raw[FUNERAL_PAGE].count(f'href="/assets/checklists/{FUNERAL_PDF}"'), 2)

    def test_felicitys_quote_is_on_its_two_guides_and_the_professionals_page_only_as_a_plain_quote(self):
        """17o section 3: the celebrant's words exactly, with her name and the line saying we sent her a copy, under
        "What a celebrant said", in the help box just above the product cards of the funeral wishes guide and the
        England and Wales guide; 17ze: and, the same block, on the page for professionals. A plain quote: no stars, no rating and no review in the structured data. Her name is
        nowhere else in the built site."""
        heading, words, by = CELEBRANT
        block = (f'<h3 class="quote-heading">{build.esc(heading)}</h3>\n<figure class="quote">\n'
                 f'<blockquote><p>\u201c{build.esc(words)}\u201d</p></blockquote>\n'
                 f'<figcaption>{build.esc(by)}</figcaption>\n</figure>\n<div class="cards">')
        for name in QUOTED:
            raw = self.raw[name]
            self.assertEqual(raw.count(block), 1, name)
            help_section = raw[raw.index('<section class="help" id="help">'):]
            help_section = help_section[:help_section.index("</section>")]
            self.assertIn(block, help_section, f"{name}: in the help box, just above the cards")
            self.assertEqual(next(g for g in self.site.guides if g["path"].lstrip("/") + "index.html" == name)
                             ["help"]["quote"], dict(zip(("heading", "words", "by"), CELEBRANT)))
            ld = " ".join(b for _, b in self.pages[name].jsonld)
            self.assertNotIn("Felicity", ld, name)
            for word in ('"Review"', "reviewRating", "aggregateRating", '"Rating"'):
                self.assertNotIn(word, ld, name)
            self.assertNotRegex(self.pages[name].visible, r"★|☆|\bstars?\b|\brating", name)
        for path, text in self.all_text_files():
            where = path.relative_to(self.out).as_posix()
            self.assertEqual(text.count("Felicity Harvest"), 1 if where in (*QUOTED, PRO_PAGE) else 0, where)
            self.assertEqual(text.count("Felicity"), 2 if where in (*QUOTED, PRO_PAGE) else 0, where)

    def test_the_pensions_guide_builds_as_a_guide_with_hqs_words(self):
        """17j: the schema every guide has, HQ's words as written, published and reviewed the day it was built,
        indexed, with one canonical address and the standard "guidance, not advice" note."""
        g, page, raw = self.pensions(), self.pages[PENSIONS_PAGE], self.raw[PENSIONS_PAGE]
        self.assertEqual((g["published"], g["reviewed"]), ("2026-12-06", "2026-12-06"))
        self.assertEqual(page.headings["h1"], [PENSIONS_H1])
        self.assertEqual(g["eyebrow"], "A guide for the UK")
        self.assertEqual(g["crumb"], "Pensions and inheritance tax")
        self.assertEqual(g["description"], "From 6 April 2027 most unused pensions count towards inheritance tax, and "
                                           "executors must find every one. What changes, and the list to make now.")
        self.assertEqual(g["summary"], "What changes for pensions in April 2027, and the simple list that will help "
                                       "your family.")
        self.assertTrue(g["answer"].startswith("From 6 April 2027, most pensions left unused when someone dies will "
                                               "count towards their estate for inheritance tax,"), g["answer"])
        self.assertEqual([s["h2"] for s in g["sections"]],
                         ["What changes on 6 April 2027", "Why a list of your pensions matters",
                          "What to write down for each pension", "Check your nomination forms"])
        self.assertEqual(raw.count('type="checkbox"'), 7, "What to write down keeps its tick boxes")
        self.assertEqual(raw.count('<ul class="bullets">'), 1, "the other list is plain bullets")
        self.assertEqual(g["ritual"]["h2"], "The routine: a 20-minute pension round-up")
        self.assertEqual(len(g["ritual"]["steps"]), 4)
        self.assertEqual([q["q"] for q in g["faq"]],
                         ["Will my family pay tax on my pension?", "Does this apply in Scotland and Northern Ireland?",
                          "Is there anything to do before April 2027?", "Where can I read the official rules?"])
        self.assertEqual(g["help"]["products"], ["what-exists-register", "if-anything-happens-file"])
        self.assertEqual(g["related"], ["/what-exists-register/", "/getting-your-affairs-in-order/"])
        self.assertIn(build.GUIDANCE, page.visible)
        self.assertNotIn("noindex", raw)
        canonical = [a["href"] for tag, a in page.tags if tag == "link" and a.get("rel") == "canonical"]
        self.assertEqual(canonical, ["https://brewandpaper.co.uk/pensions-and-inheritance-tax/"])
        self.assertIn(PRINT_TIP, page.visible)
        self.assertNotIn("prints neatly", page.visible)
        self.assertIn("Short of time? Our What Exists Register has this list already laid out. See it on Etsy",
                      page.visible)
        self.assertEqual(g["title"], "Pensions and inheritance tax from April 2027: a checklist")          # 17k
        self.assertLessEqual(len(g["title"]), 60)
        self.assertFalse(hasattr(build, "LONG_TITLES"), "17k: no title is let past 60 characters")
        g = json.loads(json.dumps(g))
        g["title"] = "Pensions and inheritance tax from April 2027: what your family will need"
        with self.assertRaises(ValueError):
            self.site.guide(g)

    def test_the_pensions_guide_comes_straight_after_the_register_everywhere(self):
        """17j: in the sitemap, llms.txt, the home page's guide list and About's, after /what-exists-register/; and
        among the related links of the register's guide and the England and Wales one."""
        base, new = "https://brewandpaper.co.uk", "/pensions-and-inheritance-tax/"
        order = [g["path"] for g in self.site.guides]
        self.assertEqual(order[order.index("/what-exists-register/") + 1], new)
        sitemap = re.findall(rf"<loc>{base}(/[^<]*)</loc>", (self.out / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertEqual(sitemap[sitemap.index("/what-exists-register/") + 1], new)
        llms = re.findall(rf"\]\({base}(/[^)]*)\)", (self.out / "llms.txt").read_text(encoding="utf-8"))
        self.assertEqual(llms[llms.index("/what-exists-register/") + 1], new)
        self.assertIn(f"- [{PENSIONS_H1}]({base}{new}): {self.pensions()['summary']}",
                      (self.out / "llms.txt").read_text(encoding="utf-8"))
        home = self.raw["index.html"]
        listed = re.findall(r'<a href="(/[^"#]*)"', home[home.index('<ul class="guide-list">'):][:4000])
        self.assertEqual(listed[listed.index("/what-exists-register/") + 1], new)
        about = self.raw["about/index.html"]
        listed = re.findall(r'<a href="(/[^"#]*)"', about[about.index('<section id="guides">'):])
        self.assertEqual(listed[listed.index("/what-exists-register/") + 1], new)
        for name, path in ((EW_PAGE, "/getting-your-affairs-in-order/"), ("what-exists-register/index.html",
                                                                          "/what-exists-register/")):
            g = next(x for x in self.site.guides if x["path"] == path)
            self.assertIn(new, g["related"], path)
            more = self.raw[name][self.raw[name].index('id="more-guides"'):]
            self.assertIn(f'<li><a href="{new}">{build.esc(PENSIONS_H1)}</a></li>', more, name)

    def test_every_guides_sources_are_publisher_colon_title(self):
        """20f (HQ, answer 6): every guide's sources in one style, "Publisher: Title", the publisher before the first
        colon with no comma in it, and any notes in brackets after the title. A source whose page is its publisher's
        own home page may be named alone ("My Lost Account"), and the debt guide's journal paper keeps its citation."""
        citations = ("Gal, D. and McShane, B. (2012)",)
        seen = 0
        for g in self.site.guides:
            for s in g.get("sources") or []:
                seen += 1
                text = s["text"]
                if s.get("home_page_is_source") and ": " not in text:
                    continue
                if text.startswith(citations):
                    continue
                publisher, _, title = text.partition(": ")
                self.assertTrue(title and publisher and "," not in publisher, f"{g['path']}: {text}")
        self.assertGreater(seen, 50)

    def test_the_pensions_guides_six_sources_are_hqs(self):
        """17j: six exact https addresses, checked by HQ on 6 December 2026, each shown with its date."""
        g = self.pensions()
        self.assertEqual([s["url"] for s in g["sources"]], [
            "https://www.gov.uk/government/publications/inheritance-tax-unused-pension-funds-and-death-benefits/"
            "inheritance-tax-unused-pension-funds-and-death-benefits",
            "https://www.gov.uk/government/consultations/inheritance-tax-on-pensions-liability-reporting-and-payment/"
            "outcome/inheritance-tax-on-pensions-liability-reporting-and-payment-summary-of-responses",
            "https://www.gov.uk/government/publications/inheritance-tax-on-pensions-technical-note/"
            "technical-note-inheritance-tax-on-pensions",
            "https://www.thegazette.co.uk/all-notices/content/inheritance-tax-changes-pensions-april-2027",
            "https://www.ajbell.co.uk/news/six-pension-inheritance-tax-issues-families-should-plan-now",
            "https://www.ajbell.co.uk/pensions/inheritance-tax"])
        for s in g["sources"]:
            self.assertEqual(s["checked"], "2026-12-06", s["text"])
            self.assertIn(f'{build.esc(s["text"])}</a>, checked 6 December 2026', self.raw[PENSIONS_PAGE])
        self.assertEqual(build.sources_to_do(self.site), [])

    def test_every_pages_structured_data_parses_and_matches_the_page(self):
        """17j: one JSON-LD block on every page, which parses; its graph starts with the Organization (name, site,
        logo and HQ's three sameAs links), and every other item points to it. A guide's Article has its h1 as the
        headline, its canonical address, and its published and reviewed dates, as the page shows them; its
        breadcrumb is the page's. Home's WebSite and About's AboutPage are their own addresses."""
        base = "https://brewandpaper.co.uk"
        guides = {g["path"].lstrip("/") + "index.html": g for g in self.site.guides}
        self.assertTrue((self.out / "assets" / "logo-512.png").is_file())
        for name, page in self.pages.items():
            self.assertEqual(len(page.jsonld), 1, name)
            kind, block = page.jsonld[0]
            self.assertEqual(kind, "application/ld+json", name)
            data = json.loads(block)
            self.assertEqual(data["@context"], "https://schema.org", name)
            graph = data["@graph"]
            self.assertEqual(graph[0], ORGANIZATION, name)
            self.assertEqual([i["@type"] for i in graph].count("Organization"), 1, name)
            for item in graph[1:]:
                for key in ("author", "publisher", "about"):
                    if key in item and not (key == "author" and item["@type"] == "Article"):
                        self.assertEqual(item[key], {"@id": ORGANIZATION["@id"]}, f"{name}: {key}")
            canonical = page.link("canonical")
            types = sorted(i["@type"] for i in graph)
            if name in guides:
                g = guides[name]
                article = next(i for i in graph if i["@type"] == "Article")
                self.assertEqual(article["headline"], page.headings["h1"][0], name)
                self.assertEqual(article["headline"], g["h1"], name)
                self.assertEqual((article["datePublished"], article["dateModified"]), (g["published"], g["reviewed"]))
                self.assertIn(f'<time datetime="{article["dateModified"]}">', self.raw[name], name)
                self.assertEqual((article["url"], article["mainEntityOfPage"]), (canonical, canonical), name)
                self.assertEqual(article["inLanguage"], g["lang"], name)
                self.assertEqual(article["description"], page.meta("description"), name)
                # 17l: the guide's author is the person in its byline, with About as his page; the shop publishes it
                self.assertEqual(article["author"], {"@type": "Person", "name": OWNER, "url": base + "/about/"}, name)
                self.assertEqual(article["publisher"], {"@id": ORGANIZATION["@id"]}, name)
                crumbs = next(i for i in graph if i["@type"] == "BreadcrumbList")["itemListElement"]
                self.assertEqual([(c["name"], c["item"]) for c in crumbs], [("Home", base + "/"), (g["crumb"], canonical)])
                self.assertEqual(types, ["Article", "BreadcrumbList", "FAQPage", "Organization"]
                                 + (["VideoObject"] if name in VIDEO_PAGES else []), name)      # 17x
            elif name == "index.html":
                self.assertEqual(types, ["Organization", "WebSite"])
                self.assertEqual(next(i for i in graph if i["@type"] == "WebSite")["url"], canonical)
            elif name in CHART_PAGES:           # 17q: an Article, published by the shop, and its breadcrumb
                c = self.site.pages[name.removesuffix("/index.html")]
                article = next(i for i in graph if i["@type"] == "Article")
                self.assertEqual(article["headline"], page.headings["h1"][0], name)
                self.assertEqual((article["datePublished"], article["dateModified"]), (c["published"], c["reviewed"]))
                self.assertIn(f'<time datetime="{article["dateModified"]}">', self.raw[name], name)
                self.assertEqual((article["url"], article["mainEntityOfPage"]), (canonical, canonical), name)
                self.assertEqual(article["description"], page.meta("description"), name)
                self.assertEqual(article["author"], {"@id": ORGANIZATION["@id"]}, name)
                self.assertEqual(article["image"], [base + c["share"]["picture"],                       # 17zk: and the chart
                                                    f"{base}/assets/img/charts/{c['picture']['file']}-3x.webp"], name)
                crumbs = next(i for i in graph if i["@type"] == "BreadcrumbList")["itemListElement"]
                self.assertEqual([(c["name"], c["item"]) for c in crumbs], [("Home", base + "/"), (c["crumb"], canonical)])
                self.assertEqual(types, ["Article", "BreadcrumbList", "FAQPage", "Organization"], name)   # 17r
            elif name == PRO_PAGE:              # 17ze
                self.assertEqual(types, ["FAQPage", "Organization", "WebPage"])
                self.assertEqual(next(i for i in graph if i["@type"] == "WebPage")["url"], canonical)
            elif name == "about/index.html":
                self.assertEqual(types, ["AboutPage", "Organization"])
                self.assertEqual(next(i for i in graph if i["@type"] == "AboutPage")["url"], canonical)
            else:
                self.assertEqual(types, ["Organization"], name)

    def test_robots_txt_lets_every_search_and_ai_crawler_in(self):
        """17j: one rule, for every crawler, allowing the whole site, and nothing that turns any one away."""
        robots = (self.out / "robots.txt").read_text(encoding="utf-8")
        lines = [line for line in robots.splitlines() if line and not line.startswith("#")]
        self.assertEqual(lines, ["User-agent: *", "Allow: /", "Sitemap: https://brewandpaper.co.uk/sitemap.xml"])
        for name, raw in self.raw.items():
            if name != "404.html":
                self.assertEqual(re.findall(r'name="(robots|googlebot|bingbot|GPTBot|CCBot)" content="([^"]*)"', raw),
                                 [("robots", "max-image-preview:large")], f"{name}: 17zk, and nothing else")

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
                 ("green", "paper"), ("green", "white"), ("brew-dark", "paper"), ("brew-dark", "white"),
                 ("white", "green")]
        for text, background in pairs:
            self.assertGreaterEqual(ratio(text, background), 4.5, f"{text} on {background}")
        for edge, background in (("green", "white"), ("green", "paper"), ("slate", "paper"), ("slate", "white")):
            self.assertGreaterEqual(ratio(edge, background), 3, f"a {edge} box or outline on {background}")


class Launch(unittest.TestCase):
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
        self.assertEqual(build.Site(ROOT).config["launched"], LAUNCHED,
                         "17e: `launched` in site.json is what was asked for")

    def test_the_published_pages_are_as_launched_as_was_asked(self):
        """17e: what's in docs/, which is what GitHub Pages serves."""
        docs = ROOT / "docs"
        for name in PAGES:
            raw = (docs / name).read_text(encoding="utf-8")
            noindex = not LAUNCHED or name == "404.html"
            self.assertEqual('<meta name="robots" content="noindex">' in raw, noindex, name)
        robots = (docs / "robots.txt").read_text(encoding="utf-8")
        if LAUNCHED:
            self.assertEqual(robots, "# Everyone is welcome, AI crawlers included.\nUser-agent: *\nAllow: /\n\n"
                                     "Sitemap: https://brewandpaper.co.uk/sitemap.xml\n")
        else:
            self.assertEqual(robots, "# Not launched yet: please don't index this site.\nUser-agent: *\nDisallow: /\n")
        self.assertEqual(build.launch_problems(build.Site(ROOT)), [], "nothing stops the launch")

    def test_the_sitemap_lists_every_page_that_returns_200_and_no_page_with_noindex(self):
        """17f: in docs/, as GitHub Pages serves it. Every HTML page there returns 200 but 404.html, which Pages sends
        with a 404 for any address it hasn't got. The sitemap lists exactly the pages that return 200, and none of
        them has noindex; the not-found page has it, and isn't listed."""
        import xml.etree.ElementTree as ET

        docs, base = ROOT / "docs", "https://brewandpaper.co.uk"
        pages = sorted(p.relative_to(docs).as_posix() for p in docs.rglob("*.html") if p.name != GOOGLE_FILE)
        self.assertTrue((docs / GOOGLE_FILE).is_file(), "17g: Google's file is served, but isn't a page")
        served = [p for p in pages if p != "404.html"]
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        listed = [u.text for u in ET.parse(docs / "sitemap.xml").getroot().findall("s:url/s:loc", ns)]
        self.assertEqual(sorted(listed), sorted(f"{base}/{p.removesuffix('index.html')}" for p in served))
        self.assertEqual(len(listed), len(set(listed)), "each once")
        noindex = [p for p in pages if 'name="robots" content="noindex"' in (docs / p).read_text(encoding="utf-8")]
        self.assertEqual(noindex, ["404.html"])
        self.assertEqual(len(served), 20, "home, the guides (13 since 17v), the four free charts' pages (17zb, 17zj), the page "
                                          "for professionals (17ze) and About")

    def test_an_empty_trader_detail_drops_out_and_a_full_one_shows(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = build_into(Path(tmp), {"trader_name": "", "address": "", "contact_email": ""})
            about = (out / "about/index.html").read_text(encoding="utf-8")
            self.assertNotIn("Trader details", about)
            self.assertNotIn("Saddleworth, England</p>", about, "and the footer's line goes with them")
            self.assertNotIn("mailto:", about)
        with tempfile.TemporaryDirectory() as tmp:
            out = build_into(Path(tmp), {"trader_name": "Test Name", "address": "", "contact_email": ""})
            about = (out / "about/index.html").read_text(encoding="utf-8")
            self.assertIn('<p class="trader">Test Name. For anything about an order', about)
            self.assertIn('<p class="small">Test Name</p>', about)
            self.assertNotIn("Instagram</a>.", about, "the social links are in the footer's row, not this block")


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

    def test_docs_cname_is_the_one_github_wrote(self):
        """17a: GitHub adds docs/CNAME when HQ sets the domain, and we never create one. 17d: HQ has set it, so it's
        there, it names the site's own address, and nothing here has changed it."""
        self.assertFalse((ROOT / "CNAME").exists())
        self.assertEqual((ROOT / "docs" / "CNAME").read_bytes(), b"brewandpaper.co.uk")


class Sources(unittest.TestCase):
    """17b: a source that links to a site's home page, or says which page to search for, still needs its exact
    address. The site doesn't launch until none is left."""

    def test_the_site_can_launch_because_every_source_has_its_exact_address(self):
        """17c: with launched set to true in a copy of the repo, nothing stops the launch. A new source that links to a
        home page, or says to search, fails this test."""
        with tempfile.TemporaryDirectory() as tmp:
            build_into(Path(tmp), {"launched": True})
            launched = build.Site(Path(tmp) / "src")
            self.assertTrue(launched.config["launched"])
            self.assertEqual(build.launch_problems(launched), [])
            self.assertEqual(build.sources_to_do(launched), [])

    def test_confirmed_addresses_are_recorded_but_not_shown(self):
        """17c: HQ opened each exact address on 2 December 2026. `checked` stays the day the fact was read and is what
        the page shows; `address_confirmed` and `home_page_is_source` stay in the guide's file."""
        site = build.Site(ROOT)
        sources = [(g, s) for g in site.guides for s in g["sources"]]
        confirmed = [s for _, s in sources if "address_confirmed" in s]
        home = [s for _, s in sources if s.get("home_page_is_source")]
        self.assertEqual(len(confirmed), 15)
        self.assertEqual({s["url"] for s in home},
                         {"https://register.fca.org.uk/", "https://www.organdonation.nhs.uk/",
                          "https://www.mylostaccount.org.uk/", "https://lostandfound.dol.gov/",
                          "https://unclaimed.org/"})
        for s in confirmed:
            self.assertEqual(s["address_confirmed"], "2026-12-02", s["text"])
            self.assertFalse(build.is_home_page(s["url"]), s["text"])
            self.assertLessEqual(s["checked"], s["address_confirmed"], s["text"])
        for _, s in sources:
            self.assertNotIn("needs", s, s["text"])
            self.assertNotIn("(search", s["text"])
            self.assertTrue(build.is_home_page(s["url"]) == bool(s.get("home_page_is_source")), s["text"])
        with tempfile.TemporaryDirectory() as tmp:
            out = build_into(Path(tmp))
            for path in out.rglob("*"):
                if path.is_file() and path.suffix in (".html", ".txt", ".xml"):
                    text = path.read_text(encoding="utf-8")
                    self.assertNotIn("address_confirmed", text, path.name)
                    self.assertNotIn("home_page_is_source", text, path.name)
            ew = (out / EW_PAGE).read_text(encoding="utf-8")
            us = (out / US_PAGE).read_text(encoding="utf-8")
        self.assertIn('advance-decision-to-refuse-treatment/" rel="noopener">NHS: advance decision to refuse treatment '
                      '(living will)</a>, checked 1 October 2026', ew)
        self.assertIn('<a href="https://www.va.gov/burials-memorials/pre-need-eligibility/" rel="noopener">VA: pre-need '
                      'eligibility for burial in a VA cemetery</a>, checked December 2, 2026', us)
        self.assertIn("Veterans&#x27; burial. You can apply in advance to find out whether you&#x27;re eligible for "
                      "burial in a VA national cemetery. This is called a pre-need determination of eligibility. Have "
                      "proof of service, such as a DD Form 214, if you can.", us)
        self.assertNotIn("spouses", us)
        self.assertEqual(us.count("consumerfinance.gov/ask-cfpb/"), 3, "each CFPB page is a source of its own")
        self.assertEqual(us.count("nia.nih.gov/health/advance-care-planning/"), 2, "and each NIA page")

    def test_the_check_finds_home_pages_and_search_notes(self):
        def source(text, url, **more):
            return {"text": text, "url": url, "checked": "2026-12-02"} | more

        guide = {"path": "/a/", "crumb": "A", "sources": [
            source("Exact", "https://www.gov.uk/make-will"),
            source("Home page", "https://www.nhs.uk/"),
            source("Home page, no slash", "https://www.nhs.uk"),
            source("Search (search nhs.uk)", "https://www.nhs.uk/conditions/"),
            source("Needs", "https://www.facebook.com/help/", needs=["A page"]),
            source("The site is the source", "https://register.fca.org.uk/", home_page_is_source=True),
            source("A page with a query", "https://example.org/?page=2")]}
        site = SimpleNamespace(guides=[guide], config={"launched": True})
        found = {t["source"]["text"]: t["why"] for t in build.sources_to_do(site)}
        self.assertEqual(found, {"Home page": "home", "Home page, no slash": "home",
                                 "Search (search nhs.uk)": "search", "Needs": "search"})
        self.assertEqual(len(build.launch_problems(site)), 4)
        site.config["launched"] = False
        self.assertEqual(build.launch_problems(site), [])
        self.assertIn("| A (`/a/`) | Needs | https://www.facebook.com/help/ | A page |", build.sources_todo_md(site))
        site.guides = [{"path": "/a/", "crumb": "A", "sources": guide["sources"][:1]}]
        self.assertIn("Nothing to do", build.sources_todo_md(site))

    def test_sources_todo_md_is_what_the_build_writes(self):
        site = build.Site(ROOT)
        have = (ROOT / "SOURCES-TODO.md").read_text(encoding="utf-8")
        self.assertEqual(have, build.sources_todo_md(site), "run python build.py and commit SOURCES-TODO.md")
        for t in build.sources_to_do(site):
            self.assertIn(t["source"]["text"], have)
        self.assertIn("Nothing to do: every source has its exact address.", have, "17c cleared the list")
        self.assertFalse((ROOT / "robots.txt").exists(), "one robots file: the one the build writes into docs/")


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
