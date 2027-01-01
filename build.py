"""Build the Brew & Paper website (prompts 17a to 17e) from the templates and content files into docs/, which GitHub
Pages serves from main. Python's standard library only.

    python build.py            # writes docs/ and SOURCES-TODO.md
    python build.py --out DIR  # writes the site somewhere else (the tests do)

- site.json: the address, whether the site is launched (until then every page says noindex and robots.txt shuts the
  door), the trader details for About and the footer, the owner's name for the guides' bylines (17l), About's photo
  and the social links for the footer (an empty value hides its line, picture or link).
- links.json: every Etsy address, by key. Pages name a link by key, never by a typed address.
- content/products.json: the product list, one entry per live product (its own first lines say what an entry
  needs). content/guides/*.json: one guide each. content/pages/*.json: Home, About and the not-found page.
  content/sale.json: the January Sale's strip and its line in llms.txt (17zl); with no such file there's no strip.
  content/prices.json: each home section's "From" price (17l), and under `products` the prices of single listings
  (17q, 17ze): the only prices on the site.
- content/pages/for-professionals.json (17ze): the page for people who give our files to their clients, with the line
  that links to it from the home page and two guides (`link_line`).
- assets/checklists/: each guide's free printable checklist (17l), made by tools/make_checklists.py; the build links
  each guide to its own (`checklist_path`).
- content/pages/52-week-savings-challenge.json (17q) and content/pages/1p-savings-challenge.json (17r): the free
  savings charts' pages, in a guide's layout (`CHART_PAGES`). Their PDFs are in assets/charts/, made by
  tools/make_chart.py, and their words and arithmetic are in tools/chart_words.py, which the pages read for their
  tables, so a page and its PDFs can't disagree.
- content/pages/100-day-savings-challenge.json (17zb): the 1 to 100 chart's page, the same way; and the savings
  challenge calculator on the 1p and 52-week pages (assets/savings-calculator.js, `savings_calculator`).
- content/pages/habit-tracker.json (17zj): the free monthly habit chart's page, the same way; its words and the sum
  behind its table are in tools/habit_words.py, and tools/make_habit_chart.py makes its PDFs.
- Inline links in the content: [words](/path/) for our pages, [words](etsy:key) for Etsy, [words](https://...) for an
  official source.
- SOURCES-TODO.md: the sources that still need an exact address, written from the guides. The site doesn't launch
  until it's empty (`launch_problems`).
- site-root/: files served at the site's root exactly as they are, copied byte for byte (17g: Google Search Console's
  verification file). They aren't pages, so the sitemap, llms.txt and the page lists leave them out.

The build never touches docs/CNAME: GitHub writes it when the custom domain is set.
"""

import argparse
import html
import json
import re
import shutil
import string
import struct
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
from tools import chart_words, habit_words  # noqa: E402  (17q, 17zj: standard library only, like this file)
DOCS = ROOT / "docs"
KEEP = {"CNAME"}                   # written by GitHub Pages for the custom domain: never deleted or changed
AS_THEY_ARE = "site-root"          # files copied to the site's root byte for byte, with nothing added (17g)
GUIDANCE = "This is general guidance, not financial, legal, tax or medical advice."
AI_LINE = ("We use AI tools to help draft and build our files and this website. Dom checks and tests everything by "
           "hand before it goes on sale.")
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
SOCIAL = (("instagram_url", "Instagram"), ("pinterest_url", "Pinterest"))     # the footer's links, in this order
# a guide's kind (17i): a checklist guide, the default, is mostly tick boxes; an explainer is mostly explanation, so its
# print line and its "Short of time?" line say what it is
KINDS = ("checklist", "explainer")
# 17n: under each guide's introduction, now that the printable checklist PDF has its own button
PRINT_TIP = "Or print this whole page: use Print in your browser's menu."
BOLD = re.compile(r"\*\*(.+?)\*\*")       # 17v: a service's name in bold at the start of a line
CALLOUT = {"checklist": "has this checklist already laid out.", "explainer": "does the working out for you."}
# a section's list style (17i): tick boxes, the default, or plain bullets for a list that explains rather than asks
STYLES = ("checklist", "bullets")
NOT_A_WILL = "It isn't a will and has no legal force. It helps your family find the documents that do."
QUOTE_KEYS = {"heading", "words", "by"}   # 17o: a person's own words in a help box, with who said them
# 17o, and on every guide since 17p: the line asking the reader to pass the page on, just above the related links
SHARE_LINE = "Know someone who'd find this useful? Send them this page."
# the debt calculator (17j): our only JavaScript, on the one page that has a calculator section. The page's
# Content-Security-Policy lets it load nothing but this site's own files and send nothing: no form sent, so the figures
# typed in never leave the browser. 17m: Cloudflare Web Analytics' beacon, on every page, is the one exception: its
# script from static.cloudflareinsights.com, and its count of the visit to cloudflareinsights.com
CALCULATOR_JS = "/assets/debt-calculator.js"
# 17s: the Making Tax Digital checker, the second page with JavaScript, under the same policy: nothing sent or saved
CHECKER_JS = "/assets/mtd-checker.js"
# 17zb: the savings challenge calculator, on the 1p and 52-week chart pages, under the same policy
SAVINGS_JS = "/assets/savings-calculator.js"
CALCULATOR_CSP = ("default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; "
                  "connect-src https://cloudflareinsights.com; form-action 'none'; base-uri 'none'; object-src 'none'; "
                  "frame-src 'none'")
# 17x: a guide's walkthrough video, in a player that loads nothing from YouTube until it's pressed: our own cover and a
# play button, then, on a press, an iframe from youtube-nocookie.com, which only a page with a video lets in
VIDEO_JS = "/assets/video.js"
# 17zl: takes the January Sale's strip off once its last day is over; under the same policy as the calculator
SALE_JS = "/assets/sale.js"
# what puts the strip on a page: a product's card, a chart page's strip, or a price from content/prices.json
SELLS = re.compile(r'class="(?:card card-|next-step strip|from"|edition-price)')
VIDEO_CSP = CALCULATOR_CSP.replace("frame-src 'none'", "frame-src https://www.youtube-nocookie.com")
VIDEO_HEADING = "Watch it in two minutes"
VIDEO_NOTE = ("A short walkthrough with voice-over. The player comes from YouTube and only loads when you press play.")
VIDEO_EMBED = "https://www.youtube-nocookie.com/embed/"
VIDEO_WATCH = "https://www.youtube.com/watch?v="
VIDEO_KEYS = {"id", "title", "duration", "uploaded", "cover"}
# 17y: when YouTube Studio says it went up, with its time zone (Google's video guide; Search Console warns without one)
UPLOAD_DATE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2})")
VIDEO_SIZES = "(min-width: 36rem) 34rem, calc(100vw - 2rem)"     # the guide's column (--words), or the phone's width
PLAY = ('<svg viewBox="0 0 68 48" width="68" height="48" aria-hidden="true" focusable="false">'
        '<rect width="68" height="48" rx="12"/><path d="M27 14v20l18-10z"/></svg>')
GUIDE_WORDS = "Read the guide"           # 17zk: unless a product has `guide_words` of its own
CARD_SIZE = (280, 210)       # assets/img/cards/<key>.webp, with <key>-2x.webp and <key>-3x.webp (17l) at two and three
                             # times each way (tools/prepare_assets.py)
HERO_SIZE = (560, 440)       # assets/img/hero.webp, with hero-2x.webp and hero-3x.webp (17l)
SCALES = (1, 2, 3)           # 17l: every card and the hero at 1x, 2x and 3x, so a phone's sharp screen gets a sharp picture
CHECKLISTS = "/assets/checklists"        # 17l: each guide's free printable checklist (tools/make_checklists.py)
PRINT_CHECKLIST = "Print the free checklist (PDF)"
# 17l: the picture a page shows when it's shared (1200 x 630, tools/prepare_assets.py): the home page's is its hero
SHARE = {"default": ("/assets/og.png", "The Brew & Paper logo with the words Life admin, one brew at a time."),
         "home": ("/assets/og-home.png", "The What Exists Register's Summary on a laptop, with two pages of the If "
                                         "Anything Happens File behind it, beside the Brew & Paper logo.")}
# 17q, 17r: the free savings charts' pages (content/pages/<name>.json), after the guides in the sitemap and llms.txt;
# each names its share picture, a render of its UK chart (tools/make_chart.py)
CHART_PAGES = ("52-week-savings-challenge", "1p-savings-challenge", "100-day-savings-challenge",       # 17zb: the third
               habit_words.CHART)                                                                      # 17zj: a habit chart
PROFESSIONALS = "for-professionals"        # 17ze: content/pages/for-professionals.json, a page and not a guide
COVER_SIZE = (264, 373)      # 17ze: assets/img/covers/<name>.webp, at 1x, 2x and 3x (tools/prepare_assets.py --covers)
COVER_SIZES = "(min-width: 37rem) 16.5rem, calc(50vw - 1.5rem)"       # two side by side at every width
CHART_PICTURE = (180, 255)   # 17zb: assets/img/charts/<chart>.webp, with -2x.webp (tools/make_chart.py)
# 17zk: how wide a chart's picture is shown on its own page: an upright one, then a sideways one (.chart-picture)
OWN_PICTURE_SIZES = ("(min-width: 28rem) 26rem, calc(100vw - 2rem)", "(min-width: 36rem) 34rem, calc(100vw - 2rem)")
# how wide a card's picture is shown, so a browser picks the right file: four across, two across, then, below PHONE,
# one card to a row with its picture the card's full width (17e). A guide's column is narrower, so its cards are never
# more than two across. PHONE is the same width in assets/site.css.
PHONE = "32.5rem"            # 520 px
CARD_SIZES = {"home": f"(min-width: 75rem) 280px, (min-width: 62rem) 23vw, (min-width: {PHONE}) 46vw, "
                      f"calc(100vw - 2rem)",
              "guide": f"(min-width: {PHONE}) 19rem, calc(100vw - 2rem)"}
HERO_SIZES = "(min-width: 62rem) 30rem, (min-width: 37rem) 35rem, calc(100vw - 2rem)"
SEPARATORS = "·,;|/-–—"       # an "Also" item never starts with one of these: each comma stays with the item before it
ICONS = {   # the home page's three facts: small line drawings, drawn here so nothing is fetched
    "download": '<path d="M12 3.5v11"/><path d="M7.5 10.5 12 15l4.5-4.5"/><path d="M4.5 20h15"/>',
    "files": '<rect x="4" y="3.5" width="16" height="17" rx="2"/><path d="M4 9.5h16M4 15h16M10 9.5v11"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


# 17x: a heading never breaks a word at its hyphen ("20-" at a line's end, "minute" on the next): each hyphenated word
# in a heading goes in a span that keeps it whole. The words stay exactly as they are. 17zf1: "check-in" in a table's
# cell too, and no other word there
HYPHENATED = re.compile(r"(?<![\w&#;-])(\w+(?:-\w+)+)")
HEADING_TAG = re.compile(r"<(h[1-4])\b[^>]*>.*?</\1>", re.S)
CHECK_IN = re.compile(r"(?<![\w&#;-])(check-ins?)(?![\w-])", re.I)
CELL_TAG = re.compile(r"<(t[hd])\b[^>]*>.*?</\1>", re.S)


def keep_hyphenated_words(body: str) -> str:
    """Every hyphenated word in the body's headings, and "check-in" in its tables' cells, in <span class="nobr">, outside
    any tag."""
    def keep(words: re.Pattern):
        return lambda m: re.sub(r">([^<]+)<", lambda t: ">" + words.sub(r'<span class="nobr">\1</span>', t.group(1)) + "<",
                                m.group(0))
    return CELL_TAG.sub(keep(CHECK_IN), HEADING_TAG.sub(keep(HYPHENATED), body))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def long_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def us_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def icon(name: str) -> str:
    return (f'<svg class="icon" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
            f'{ICONS[name]}</svg>')


def srcset(picture: str, width: int) -> str:
    """A picture's files at each scale (17l: 1x, 2x and 3x), for its srcset: name.webp, name-2x.webp, name-3x.webp."""
    return ", ".join(f"{picture}{'' if k == 1 else f'-{k}x'}.webp {k * width}w" for k in SCALES)


def image_size(path: Path) -> tuple[int, int]:
    """A PNG, JPEG or WebP picture's width and height, read from its first bytes, so a picture's size is in the page
    and nothing jumps as it loads."""
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        kind = data[12:16]
        if kind == b"VP8X":
            return int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1
        if kind == b"VP8 ":
            width, height = struct.unpack("<HH", data[26:30])
            return width & 0x3FFF, height & 0x3FFF
        if kind == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 < len(data):
            marker, length = data[at + 1], struct.unpack(">H", data[at + 2:at + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[at + 5:at + 9])
                return width, height
            at += 2 + length
    raise ValueError(f"{path.name}: not a PNG, JPEG or WebP picture")


class Site:
    def __init__(self, root: Path = ROOT):
        self.root = root
        self.config = read_json(root / "site.json")
        self.links = read_json(root / "links.json")
        catalogue = read_json(root / "content" / "products.json")
        self.families = catalogue["families"]
        self.products = {p["key"]: p for p in catalogue["products"]}
        # each guide knows its file's name (17l): its checklist is brew-and-paper_<name>_checklist.pdf
        self.guides = [read_json(p) | {"slug": p.stem} for p in sorted((root / "content" / "guides").glob("*.json"))]
        self.guides.sort(key=lambda g: g["order"])
        self.pages = {p.stem: read_json(p) for p in (root / "content" / "pages").glob("*.json")}
        self.prices = read_json(root / "content" / "prices.json")      # 17l: each section's "From" line
        sale = root / "content" / "sale.json"                          # 17zl: delete the file and the strip goes
        self.sale = read_json(sale) if sale.is_file() else None
        self.on_sale: set[str] = set()                                 # the pages it's on, for the sitemap's dates
        self.base = self.config["base_url"].rstrip("/")
        self.template = string.Template((root / "templates" / "base.html").read_text(encoding="utf-8"))

    # ---- links ---------------------------------------------------------------------------------------------------
    def etsy(self, key: str) -> str:
        """An Etsy address by its key: the shop, or a listing in the Share & Save format."""
        if key == "shop":
            return self.links["shop"]
        if key not in self.links["listings"]:
            raise KeyError(f"No Etsy link called {key!r} in links.json")
        return f"{self.links['shop']}/listing/{self.links['listings'][key]}"

    def href(self, target: str) -> str:
        if target.startswith("etsy:"):
            return self.etsy(target[5:])
        if target.startswith(("/", "#", "https://")):        # 17z: "#" for a place on the same page
            return target
        raise ValueError(f"A link must be /our-page/, #a-place, etsy:key or https://: {target!r}")

    def inline(self, text: str) -> str:
        """Text with its [words](target) links as HTML, and (17v) its **words** in bold, everything else escaped."""
        def plain(part: str) -> str:
            return BOLD.sub(r"<strong>\1</strong>", esc(part))
        out, at = [], 0
        for m in LINK.finditer(text):
            out.append(plain(text[at:m.start()]))
            label, target = m.group(1), m.group(2)
            rel = "" if target.startswith(("/", "#")) else ' rel="noopener"'
            out.append(f'<a href="{esc(self.href(target))}"{rel}>{esc(label)}</a>')
            at = m.end()
        out.append(plain(text[at:]))
        return "".join(out)

    def questions(self, faq: list[dict]) -> str:
        """A page's questions and answers. 17z: a blank line in an answer starts a new paragraph, and a question with
        an `id` can be linked to from elsewhere on its page."""
        return "".join(
            (f'<h3 id="{esc(q["id"])}">' if q.get("id") else "<h3>") + f'{esc(q["q"])}</h3>\n'
            + "".join(f"<p>{self.inline(p)}</p>\n" for p in q["a"].split("\n\n")) for q in faq)

    @staticmethod
    def faq_page(faq: list[dict]) -> dict:
        """The same questions and answers as structured data: the words, without links, an answer's paragraphs run on."""
        return {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["q"], "acceptedAnswer": {
                "@type": "Answer", "text": LINK.sub(r"\1", q["a"]).replace("\n\n", " ")}} for q in faq]}

    # ---- pieces ----------------------------------------------------------------------------------------------------
    def card(self, key: str, heading: str = "h3", current: str = "", eager: bool = False, sizes: str = "home") -> str:
        """A product's card (17d): its picture, a kicker saying what it is, its name, format and outcome, then one
        button, one small line for its other editions and, on a line of its own, a link to its guide, unless that's
        the page it's on (`current`). The parts sit in the same order in every card, so a row of cards lines them up;
        a product with no outcome sentence yet goes without that part. Several cards say "See it on Etsy", so each
        link's accessible name adds the product ("See it on Etsy: Money Kit"). `eager` is for pictures in the first
        screen; the rest load as they're scrolled to. 17zi: a link that says `"only_on": "guide"` is on its guide's
        card and not on the home page's."""
        p = self.products[key]
        name = esc(p["name"])
        first, *more = [link for link in p["links"] if link.get("only_on", sizes) == sizes]
        button = (f'<a class="button" href="{esc(self.etsy(first["key"]))}" rel="noopener" '
                  f'aria-label="{esc(first["label"])}: {name}">{esc(first["label"])}</a>')
        # the other editions, as one tidy block (17e): "Also:" stays with the first, each comma stays with the edition
        # before it, and an edition's words stay together, so a line never starts with a separator
        items = [("Also: " if i == 0 else "") + self.edition(p, link) + ("," if i < len(more) - 1 else "")
                 for i, link in enumerate(more)]
        also = " ".join(f'<span class="also-item">{item}</span>' for item in items)
        below = f'<p class="card-also">{also}</p>\n' if also else ""
        if p["guide"] and p["guide"] != current:
            words = esc(p.get("guide_words", GUIDE_WORDS))                              # 17zk
            below += (f'<p class="card-guide"><a href="{esc(p["guide"])}" aria-label="{words}: {name}">'
                      f'{words}</a></p>\n')
        outcome = f'<p class="card-outcome">{esc(p["outcome"])}</p>\n' if p["outcome"] else ""
        picture = f"/assets/img/cards/{key}"
        width, height = CARD_SIZE
        loading = "" if eager else 'loading="lazy" '
        return (f'<article class="card card-{p["colour"]}">\n'
                f'<img src="{picture}.webp" srcset="{srcset(picture, width)}" '
                f'sizes="{CARD_SIZES[sizes]}" alt="{esc(p["alt"])}" width="{width}" height="{height}" '
                f'{loading}decoding="async">\n'
                f'<div class="card-text">\n<p class="card-kicker">{esc(p["kicker"])}</p>\n'
                f'<{heading}>{name}</{heading}>\n'
                f'<p class="card-format">{esc(p["format"])}</p>\n{outcome}</div>\n'
                f'<p class="card-action">{button}</p>\n'
                f'<div class="card-below">\n{below}</div>\n</article>')

    def edition(self, p: dict, link: dict) -> str:
        """A link to one of a product's other editions, by its short name ("family edition")."""
        return (f'<a href="{esc(self.etsy(link["key"]))}" rel="noopener" '
                f'aria-label="{esc(link["short"])}: {esc(p["name"])}, on Etsy">{esc(link["short"])}</a>')

    def cards(self, keys: list[str], heading: str = "h3", current: str = "", eager: int = 0,
              sizes: str = "home") -> str:
        css = "cards cards-4" if sizes == "home" else "cards"
        return (f'<div class="{css}">\n' + "\n".join(self.card(k, heading, current, i < eager, sizes)
                                                      for i, k in enumerate(keys)) + "\n</div>")

    def jsonld(self, *items: dict) -> str:
        """A page's structured data: one graph, which starts with the Organization (17j: on every page), then the
        page's own items, which point to it by its @id."""
        data = {"@context": "https://schema.org", "@graph": [self.organization(), *items]}
        text = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
        return f'<script type="application/ld+json">\n{text}\n</script>\n'

    def organization(self) -> dict:
        """Who we are, for search engines (17j): the name, the site, the logo, and sameAs the shop on Etsy and the
        Instagram and Pinterest accounts in site.json (an empty one drops out)."""
        same = [self.links["shop"]] + [self.config[k] for k in ("instagram_url", "pinterest_url") if self.config[k]]
        org = {"@type": "Organization", "@id": f"{self.base}/#organization", "name": "Brew & Paper",
               "url": f"{self.base}/", "logo": f"{self.base}/assets/logo-512.png",
               "slogan": "Life admin, one brew at a time.", "sameAs": same}
        if self.config["contact_email"]:
            org["email"] = self.config["contact_email"]
        return org

    def page(self, path: str, title: str, description: str, body: str, lang: str = "en-GB", jsonld: str = "",
             og_type: str = "website", index: bool = True, current: str = "", script: bool | str = False,
             share: str | tuple = "default", video: bool = False) -> str:
        """A whole page. Until the site is launched every page says noindex; the not-found page always does.
        `current` marks where the reader is in the header: "home", "guide", "professionals" (17ze) or "about". `script` is for the page with
        the debt calculator (17j): its script, and the policy that keeps it to this site and sends nothing. 17x: a page
        with a `video` has the player's script too, under the same policy but for the one place its player comes from."""
        if len(title) > 60 or len(description) > 155:          # 17a; 17k: no page is let past
            raise ValueError(f"{path}: the title ({len(title)}) or description ({len(description)}) is too long")
        script = CALCULATOR_JS if script is True else script        # 17s: or the checker's
        sale = self.sale_strip(path, body, lang)
        scripts = ([script] if script else []) + ([VIDEO_JS] if video else []) + ([SALE_JS] if sale else [])   # 17zl
        head = (f'<meta http-equiv="Content-Security-Policy" content="{VIDEO_CSP if video else CALCULATOR_CSP}">\n'
                + "".join(f'<script src="{s}" defer></script>\n' for s in scripts)) if scripts else ""
        robots = "" if self.config["launched"] and index else '<meta name="robots" content="noindex">\n'
        canonical = f"{self.base}{path}"
        social = "".join(f' <span aria-hidden="true">·</span> <a href="{esc(self.config[key])}" rel="noopener">'
                         f'{label}</a>' for key, label in SOCIAL if self.config[key])    # ordinary links, same tab
        guides = ' aria-current="true"' if current == "guide" else ""        # a guide is in the Guides part of the site
        about = ' aria-current="page"' if current == "about" else ""
        pros = ' aria-current="page"' if current == "professionals" else ""
        nav = (f'<a href="/#guides"{guides}>Guides</a>\n<a href="/for-professionals/"{pros}>For professionals</a>\n'
               f'<a href="/about/"{about}>About</a>\n'
               f'<a class="button button-small" href="{esc(self.links["shop"])}" rel="noopener">Shop on Etsy</a>')
        where = ", ".join(self.config[key] for key in ("trader_name", "address") if self.config[key])
        trader = f'<p class="small">{esc(where)}</p>\n' if where else ""
        picture, picture_alt = share if isinstance(share, tuple) else SHARE[share]      # 17q: a page's own
        return self.template.substitute(
            lang=lang, title=esc(title), description=esc(description), robots=robots, canonical=esc(canonical), head=head,
            og_type=og_type, og_locale="en_US" if lang == "en-US" else "en_GB", og_image=f"{self.base}{picture}",
            og_image_alt=esc(picture_alt), jsonld=jsonld, shop=esc(self.links["shop"]), social=social, body=keep_hyphenated_words(body), nav=nav, trader=trader, sale=sale,
            home_current=' aria-current="page"' if current == "home" else "")

    def sale_strip(self, path: str, body: str, lang: str) -> str:
        """17zl: the January Sale's strip, straight under the header on every page that sells something (SELLS) but the
        ones in `not_on`: its line, with the link Etsy gives for the code, and a small line. In the page's own flow, so
        it's read out as ordinary text and nothing follows the reader. Its end date is in its words and in data-until,
        which assets/sale.js reads. The US guide has the small line in US spelling (17a). 17zm: a phone has a shorter
        small line; the stylesheet shows one of the two, so a screen reader reads only that one."""
        s = self.sale
        if not s or path in s["not_on"] or not SELLS.search(body):
            return ""
        if long_date(s["until"]) not in s["line"] or s["code"] not in s["line"]:
            raise ValueError("content/sale.json: the line must show the code and the date the sale ends")
        self.on_sale.add(path)
        us = "_us" if lang == "en-US" else ""
        phone = HYPHENATED.sub(r'<span class="nobr">\1</span>', esc(s["small_phone" + us]))      # "own-name" kept whole
        return (f'<aside class="sale" aria-label="{esc(s["name"])}" data-until="{s["until"]}">\n<div class="wrap">\n'
                f'<p>{self.inline(s["line"])} <a href="{esc(self.etsy("shop"))}?coupon={s["code"]}" rel="noopener">'
                f'{esc(s["link"])}</a></p>\n<p class="sale-small sale-wide">{esc(s["small" + us])}</p>\n'
                f'<p class="sale-small sale-phone">{phone}</p>\n</div>\n</aside>\n')

    # ---- pages -----------------------------------------------------------------------------------------------------
    def home(self) -> str:
        c = self.pages["home"]
        width, height = HERO_SIZE
        # the picture sits beside the words on a wide screen and under the buttons on a narrow one (17e). It is in
        # the first screen either way, so it loads at once
        parts = [f'<section class="hero">\n<div class="wrap hero-grid">\n<div class="hero-text">\n'
                 f'<p class="hero-label">{esc(c["label"])}</p>\n'
                 f'<h1>{esc(c["h1"])}</h1>\n<p class="hero-intro">{esc(c["intro"])}</p>\n'
                 f'<p class="hero-actions"><a class="button button-large" href="{esc(self.etsy("shop"))}" '
                 f'rel="noopener">{esc(c["button"])}</a> <a class="button button-large button-outline" '
                 f'href="/#guides">{esc(c["guides_button"])}</a></p>\n</div>\n'
                 f'<img class="hero-picture" src="/assets/img/hero.webp" srcset="{srcset("/assets/img/hero", width)}" '
                 f'sizes="{HERO_SIZES}" '
                 f'alt="{esc(c["hero_alt"])}" width="{width}" height="{height}" fetchpriority="high" '
                 f'decoding="async">\n'
                 f'</div>\n</section>']
        facts = "".join(f'<li>{icon(f["icon"])}<span>{esc(f["text"])}</span></li>\n' for f in c["facts"])
        parts.append(f'<div class="facts">\n<div class="wrap">\n<ul>\n{facts}</ul>\n</div>\n</div>')
        if c.get("new_year"):                   # 17zg: take the key out of home.json and the line goes
            parts.append(f'<div class="new-year">\n<p class="wrap">{self.inline(c["new_year"])}</p>\n</div>')
        parts.append(self.story(c["story"]))
        places = [(f["key"], f["heading"]) for f in self.families] + [("guides", c["guides_heading"])]
        jump = '\n<span aria-hidden="true">·</span>\n'.join(f'<a href="/#{key}">{esc(text)}</a>'
                                                           for key, text in places)
        parts.append(f'<nav class="jump" aria-label="On this page">\n<div class="wrap">\n{jump}\n</div>\n</nav>')
        for n, family in enumerate(self.families):
            keys = [k for k, p in self.products.items() if p["family"] == family["key"]]
            which = "".join(self.which(w) for w in c["which"] if w["after"] == family["key"])
            which += "".join(f'<p class="free-line">{self.inline(f["line"])}</p>\n'      # 17q: the free chart
                             for f in c.get("free", []) if f["after"] == family["key"])
            if n == 0:                                                      # 17ze: the end of "If anything happens"
                which += self.professionals_line()
            parts.append(f'<section class="family" id="{family["key"]}">\n<div class="wrap">\n'
                         f'<h2>{esc(family["heading"])}</h2>\n{self.from_line(family["key"], note=n == 0)}'
                         f'{self.cards(keys)}\n{which}</div>\n</section>')
        items = "\n".join(f'<li><a href="{g["path"]}">{esc(g["h1"])}</a><br><span>{esc(g["summary"])}</span></li>'
                          for g in self.guides)
        parts.append(f'<section class="guides" id="guides">\n<div class="wrap">\n<h2>{esc(c["guides_heading"])}</h2>\n'
                     f'<p class="lead">{esc(c["guides_line"])}</p>\n<ul class="guide-list">\n{items}\n</ul>\n'
                     f'<p>{self.inline(c["files_line"])}</p>\n</div>\n</section>')
        website = {"@type": "WebSite", "@id": f"{self.base}/#website", "name": "Brew & Paper", "url": f"{self.base}/",
                   "inLanguage": "en-GB", "publisher": {"@id": f"{self.base}/#organization"}}
        return self.page("/", c["title"], c["description"], "\n".join(parts), jsonld=self.jsonld(website),
                         current="home", share="home")

    def story(self, s: dict) -> str:
        """Why Brew & Paper (17l): Dom's own words under the three facts, signed. The words sit in a grid of their own
        so a photo can go beside them later; until there is one there's no empty box."""
        paras = "".join(f"<p>{self.inline(p)}</p>\n" for p in s["paras"])
        return (f'<section class="story" id="why">\n<div class="wrap story-grid">\n<div class="story-text">\n'
                f'<h2>{esc(s["heading"])}</h2>\n{paras}<p class="signature">{esc(s["signature"])}</p>\n'
                f'</div>\n</div>\n</section>')

    def from_line(self, family: str, note: bool = False) -> str:
        """A section's "From" price (17l), from content/prices.json, and under the first one the line saying they're UK
        prices as Etsy shows them. The only prices on the site."""
        extra = f' <span class="from-note">{esc(self.prices["note"])}</span>' if note else ""
        return f'<p class="from"><strong>From {esc(self.prices["from"][family])}</strong>{extra}</p>\n'

    def which(self, w: dict) -> str:
        """A "Which one do I need?" table under its section (17l: life admin, then Money): a real table, read out row by
        row. A product named in the Choose column may link to its listing."""
        ident = f'which-{w["after"]}'
        rows = "".join(f'<tr><th scope="row">{esc(want)}</th><td>{self.inline(choose)}</td></tr>\n'
                       for want, choose in w["rows"])
        head = "".join(f'<th scope="col">{esc(text)}</th>' for text in w["columns"])
        line = f'<p>{esc(w["line"])}</p>\n' if w["line"] else ""
        return (f'<div class="which">\n<h3 id="{ident}">{esc(w["heading"])}</h3>\n'
                f'<table aria-labelledby="{ident}">\n<thead>\n<tr>{head}</tr>\n</thead>\n<tbody>\n{rows}</tbody>\n'
                f'</table>\n{line}</div>\n')

    def callout(self, g: dict) -> str:
        """The slim line near the top of a guide for someone short of time: the guide's first product and its link.
        A product sold as two editions names both. 17s: a guide with no product block has none; 17v: nor one whose
        `short_of_time` is false."""
        if not g.get("help") or g.get("short_of_time", True) is False:
            return ""
        p = self.products[g["help"]["products"][0]]
        name = esc(p["name"]) + ("," if "," in p["name"] else "")
        first, *more = p["links"]
        link = (f'<a href="{esc(self.etsy(first["key"]))}" rel="noopener" '
                f'aria-label="{esc(first["label"])}: {esc(p["name"])}">{esc(first["label"])}</a>')
        if first["label"] != "See it on Etsy":
            link += "".join(f", or the {self.edition(p, other)}" for other in more)
        words = g.get("callout", CALLOUT[self.kind(g)])       # 17j: a guide may say it its own way
        return f'<p class="callout"><strong>Short of time?</strong> Our {name} {esc(words)} {link}.</p>'

    @staticmethod
    def checklist_path(g: dict) -> str:
        """Where a guide's free printable checklist is (17l): brew-and-paper_<guide>_checklist.pdf, or
        brew-and-paper_<guide>.pdf when the guide's name already ends in "checklist" (17p)."""
        name = g["slug"] if g["slug"].endswith("checklist") else f"{g['slug']}_checklist"
        return f"{CHECKLISTS}/brew-and-paper_{name}.pdf"

    @staticmethod
    def has_checklist(g: dict) -> bool:
        """17s: a guide with its own print line (and its own printable) has no checklist PDF from
        tools/make_checklists.py; 17v: nor one whose `checklist` is false (all plain bullets, no print line)."""
        return not g.get("print_line") and g.get("checklist", True) is not False

    def checklist_button(self, g: dict) -> str:
        if g.get("print_line"):                 # 17s: the guide's own print line, linking its own printable
            return f'<p class="print-line">{self.inline(g["print_line"])}</p>'
        if not self.has_checklist(g):           # 17v: no checklist and no print line
            return ""
        return (f'<p class="checklist-pdf"><a class="button button-outline" href="{self.checklist_path(g)}">'
                f'{PRINT_CHECKLIST}</a></p>')

    @staticmethod
    def kind(g: dict) -> str:
        kind = g.get("kind", "checklist")
        if kind not in KINDS:
            raise ValueError(f"{g['path']}: kind {kind!r} isn't one of {KINDS}")
        return kind

    def guide(self, g: dict) -> str:
        us = g["lang"] == "en-US"
        when = us_date if us else long_date
        url = f"{self.base}{g['path']}"
        toc = "\n".join(f'<li><a href="#{slug(s["h2"])}">{esc(s["h2"])}</a></li>' for s in g["sections"])
        reviewed = f'<time datetime="{g["reviewed"]}">{when(g["reviewed"])}</time>'
        # 17l: who wrote it and when it was last checked, under the heading, the name linking to About; then the free
        # printable checklist, which comes again in the routine's box
        owner = self.config["owner"]
        byline = (f'<p class="byline">Written by <a href="/about/#who-we-are">{owner}</a> '
                  f'<span aria-hidden="true">·</span> Last reviewed {reviewed}</p>')
        parts = [f'<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span aria-hidden="true">›'
                 f'</span> {esc(g["crumb"])}</nav>',
                 f'<p class="eyebrow">{esc(g["eyebrow"])}</p>', f'<h1>{esc(g["h1"])}</h1>', byline,
                 self.checklist_button(g),
                 f'<p class="answer">{self.inline(g["answer"])}</p>',
                 *([f'<p class="top-line">{self.inline(g["top_line"])}</p>'] if g.get("top_line") else []),  # 17q
                 *([self.free_charts(g["free_charts"])] if g.get("free_charts") else []),                  # 17zb
                 *([self.video(g["video"])] if g.get("video") else []),                                     # 17x
                 *([f'<p class="print-tip">{esc(PRINT_TIP)}</p>'] if self.has_checklist(g) else []),
                 f'<nav class="toc" aria-label="On this page">\n<h2 class="toc-heading">On this page</h2>\n<ul>\n{toc}\n'
                 f'<li><a href="#questions">Questions and answers</a></li>\n</ul>\n</nav>',
                 self.callout(g)]
        for s in g["sections"]:
            body = "".join(f"<p>{self.inline(p)}</p>\n" for p in s.get("paras", []))
            style = s.get("style", "checklist")
            if style not in STYLES:
                raise ValueError(f"{g['path']}: {s['h2']!r} has style {style!r}, not one of {STYLES}")
            if s.get("list") and style == "bullets":
                items = "".join(f"<li>{self.inline(i)}</li>\n" for i in s["list"])
                body += f'<ul class="bullets">\n{items}</ul>\n'
            elif s.get("list"):
                # real tick boxes (17d): each item is its own label, so the whole line is the place to tap. Nothing
                # is saved, and nothing needs JavaScript
                body += '<ul class="checklist">\n' + "".join(
                    f'<li><label><input type="checkbox"> <span>{self.inline(i)}</span></label></li>\n'
                    for i in s["list"]) + "</ul>\n"
            for sub in s.get("sublists", []):          # 17s: short lists under their own small headings
                items = "".join(f"<li>{self.inline(i)}</li>\n" for i in sub["list"])
                body += f'<h3>{esc(sub["h3"])}</h3>\n<ul class="bullets">\n{items}</ul>\n'
            if s.get("table"):                        # 17zg: before the section's last words
                body += self.guide_table(s["table"], f'{slug(s["h2"])}-heading')
            body += "".join(f"<p>{self.inline(p)}</p>\n" for p in s.get("after", []))
            if s.get("checker"):                      # 17s
                body += self.checker(s["checker"], when(g["reviewed"]))
                parts.append(f'<section class="checker" id="{slug(s["h2"])}">\n<h2>{esc(s["h2"])}</h2>\n{body}'
                             f'</section>')
                continue
            if s.get("calculator"):
                body += self.calculator(s["calculator"])
                parts.append(f'<section class="calculator" id="{slug(s["h2"])}">\n<h2>{esc(s["h2"])}</h2>\n{body}'
                             f'</section>')
                continue
            ident = slug(s["h2"])
            css, named = (f' class="{s["table"]["kind"]}"', f' id="{ident}-heading"') if s.get("table") else ("", "")
            parts.append(f'<section{css} id="{ident}">\n<h2{named}>{esc(s["h2"])}</h2>\n{body}</section>')
        r = g["ritual"]
        steps = "".join(f"<li>{self.inline(s)}</li>\n" for s in r["steps"])
        parts.append(f'<section class="ritual" id="{slug(r["h2"])}">\n<h2>{esc(r["h2"])}</h2>\n'
                     f'<p>{self.inline(r["intro"])}</p>\n<ol>\n{steps}</ol>\n<p>{self.inline(r["after"])}</p>\n'
                     + (f'{self.checklist_button(g)}\n' if self.checklist_button(g) else "") + '</section>')
        not_a_will = f'<p class="not-a-will">{esc(NOT_A_WILL)}</p>\n' if g.get("not_a_will") else ""
        if g.get("help"):           # 17s: a guide may have no product block
            parts.append(f'<section class="help" id="help">\n<h2>How Brew &amp; Paper can help</h2>\n'
                     f'<p>{self.inline(g["help"]["intro"])}</p>\n{not_a_will}{self.quote(g)}'
                     f'{self.cards(g["help"]["products"], current=g["path"], sizes="guide")}\n'
                     + (f'<p class="pack-line">{self.inline(g["help"]["after"])}</p>\n' if g["help"].get("after") else "")  # 17zf
                     + (self.professionals_line() if g["help"].get("professionals") else "") + '</section>')    # 17ze
        # an answer's web addresses are links (17e), written [words](https://...) like any other
        faq = self.questions(g["faq"])
        parts.append(f'<section class="faq" id="questions">\n<h2>Questions and answers</h2>\n{faq}</section>')
        parts.append(f'<p class="share">{esc(SHARE_LINE)}</p>')     # 17p: every guide; not printed, not in the PDF
        if g.get("related"):
            titles = {x["path"]: x["h1"] for x in self.guides}
            related = "".join(f'<li><a href="{p}">{esc(titles[p])}</a></li>' for p in g["related"])
            parts.append(f'<section class="related" id="more-guides">\n<h2>More guides</h2>\n<ul>{related}</ul>\n'
                         f'</section>')
        if g["sources"]:
            sources = "".join(f'<li><a href="{esc(s["url"])}" rel="noopener">{esc(s["text"])}</a>, checked '
                              f'{when(s["checked"])}</li>\n' for s in g["sources"])
            sources = f'<ul>\n{sources}</ul>\n'
        else:
            sources = f'<p>{esc(g["no_sources"])}</p>\n'
        parts.append(f'<section class="sources" id="sources">\n<h2>Sources</h2>\n{sources}'
                     f'<p class="reviewed">Last reviewed: {reviewed}</p>\n</section>')
        if g.get("notice"):                     # 17t: on the pages that have one
            parts.append(self.notice(g))
        parts.append(f'<p class="guidance">{GUIDANCE}</p>')
        body = '<article class="guide wrap narrow">\n' + "\n".join(parts) + "\n</article>"
        org = {"@id": f"{self.base}/#organization"}
        author = {"@type": "Person", "name": self.config["owner"], "url": f"{self.base}/about/"}            # 17l
        article = {"@type": "Article", "headline": g["h1"], "description": g["description"], "inLanguage": g["lang"],
                   "datePublished": g["published"], "dateModified": g["reviewed"], "url": url,
                   "mainEntityOfPage": url, "image": f"{self.base}/assets/og.png", "author": author, "publisher": org}
        crumbs = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{self.base}/"},
            {"@type": "ListItem", "position": 2, "name": g["crumb"], "item": url}]}
        faq_ld = self.faq_page(g["faq"])
        items = [article, crumbs, faq_ld]
        if g.get("video"):                      # 17x
            v = g["video"]
            items.append({"@type": "VideoObject", "name": v["title"], "description": g["description"],
                          "thumbnailUrl": f"{self.base}/assets/img/video/{v['cover']}.webp",
                          "uploadDate": v["uploaded"], "duration": v["duration"], "embedUrl": VIDEO_EMBED + v["id"]})
        return self.page(g["path"], g["title"], g["description"], body, lang=g["lang"],
                         jsonld=self.jsonld(*items), og_type="article", current="guide", video=bool(g.get("video")),
                         script=(CALCULATOR_JS if any(s.get("calculator") for s in g["sections"]) else
                                 CHECKER_JS if any(s.get("checker") for s in g["sections"]) else False))

    def video(self, v: dict) -> str:
        """17x: a walkthrough under its own heading, straight after the guide's answer. On load there's only our cover
        (its width and height set, so nothing jumps) and, once assets/video.js has run, the play button over it; a
        press swaps in YouTube's player. The plain link under it works without JavaScript."""
        if set(v) != VIDEO_KEYS or not re.fullmatch(r"[\w-]{11}", v["id"]):
            raise ValueError(f"a video needs {sorted(VIDEO_KEYS)} and an 11-character YouTube id: {v}")
        if not isinstance(v["uploaded"], str) or not UPLOAD_DATE.fullmatch(v["uploaded"]):
            raise ValueError(f"{v['id']}: uploaded needs a date, a time and a time zone, such as "
                             f"2026-12-14T20:53:00+00:00, not {v['uploaded']!r}")
        datetime.fromisoformat(v["uploaded"].replace("Z", "+00:00"))       # a real date and time
        cover = f"/assets/img/video/{v['cover']}"
        for name in (f"{cover}.webp", f"{cover}-640.webp"):
            if image_size(self.root / name.lstrip("/")) != ((1280, 720) if "-640" not in name else (640, 360)):
                raise ValueError(f"{name}: not the size it should be (tools/prepare_assets.py --videos)")
        title = esc(v["title"])
        return (f'<section class="video" id="{slug(VIDEO_HEADING)}">\n<h2>{VIDEO_HEADING}</h2>\n'
                f'<div class="video-player" data-video="{v["id"]}" data-title="{title}">\n'
                f'<img src="{cover}-640.webp" srcset="{cover}-640.webp 640w, {cover}.webp 1280w" '
                f'sizes="{VIDEO_SIZES}" width="1280" height="720" alt="" decoding="async">\n'
                f'<button type="button" class="video-play" aria-label="Play video: {title}" hidden>{PLAY}</button>\n'
                f'</div>\n<p class="video-note">{esc(VIDEO_NOTE)}</p>\n'
                f'<p class="video-link"><a href="{VIDEO_WATCH}{v["id"]}" rel="noopener">Watch on YouTube</a></p>\n'
                f'</section>')

    def free_charts(self, f: dict) -> str:
        """17zb: the savings guide's "Free savings charts to print", near its top: a sentence, then a picture link to
        each chart's page. The picture is the whole chart, small; the words under it name the challenge."""
        width, height = CHART_PICTURE
        items = "".join(
            f'<li><a href="{esc(c["page"])}"><img src="/assets/img/charts/{c["chart"]}.webp" '
            f'srcset="/assets/img/charts/{c["chart"]}.webp {width}w, /assets/img/charts/{c["chart"]}-2x.webp '
            f'{2 * width}w" sizes="(min-width: {PHONE}) 11rem, 30vw" alt="{esc(c["alt"])}" width="{width}" '
            f'height="{height}" decoding="async"><span>{esc(c["words"])}</span></a></li>\n' for c in f["charts"])
        return (f'<section class="free-charts" id="{slug(f["h2"])}">\n<h2>{esc(f["h2"])}</h2>\n'
                f'<p>{self.inline(f["line"])}</p>\n<ul class="chart-pictures">\n{items}</ul>\n</section>')

    def notice(self, g: dict) -> str:
        """17t: "About this guide": a small heading and HQ's paragraphs, directly above the standard guidance line."""
        n = g.get("notice")
        if not n:
            return ""
        paras = "".join(f"<p>{self.inline(p)}</p>\n" for p in n["paras"])
        return (f'<section class="notice" id="about-this-guide">\n<h2 class="notice-heading">{esc(n["heading"])}</h2>\n'
                f'{paras}</section>')

    def checker(self, c: dict, reviewed: str) -> str:
        """The Making Tax Digital checker (17s, with 17t's notices), from a section's `checker`: its words, as HQ wrote
        them. assets/mtd-checker.js shows the form, the years once the first answer is Yes, and the result in the
        live region; "What to do next" and "Could you be exempt?" after a start date; and "Print my result". Written
        hidden, so without JavaScript there's only the line saying to turn it on. The amounts have labels but no
        names, and the page's policy refuses to send anything."""
        if set(c["fields"]) != {"self_employment", "property"} or len(c["years"]) != 3:
            raise ValueError("a checker needs its two fields and three tax years")
        choices = "".join(f'<label class="checker-choice"><input type="radio" name="mtd-income" value="{value}"> '
                          f'{esc(c[value])}</label>\n' for value in ("yes", "no"))
        # 17u: no pattern and no browser checking (the form's novalidate): a box the script can't read gets HQ's
        # line in the results, the focus and aria-invalid
        amount = 'type="text" inputmode="decimal" autocomplete="off" aria-describedby="mtd-hint"'
        years = "".join(
            f'<fieldset class="checker-year">\n<legend>{esc(year)}</legend>\n<div class="calc-fields">\n'
            + "".join(f'<p class="calc-field checker-field"><label for="mtd-{n}-{key}">{esc(label)}</label>'
                      f'<input id="mtd-{n}-{key}" {amount} data-field="{key}"></p>\n'
                      for key, label in c["fields"].items())
            + "</div>\n</fieldset>\n" for n, year in enumerate(c["years"], start=1))
        lines = "".join(f"<li>{self.inline(line)}</li>\n" for line in c["next"]["lines"])
        boxes = "".join(
            f'<li><label><input type="checkbox" aria-controls="mtd-exempt-{n}"> <span>{esc(b["label"])}</span></label>\n'
            f'<p class="checker-exempt-line" id="mtd-exempt-{n}" hidden><a href="{esc(c["exempt"]["link"])}" '
            f'rel="noopener">{esc(b["line"])}</a></p></li>\n' for n, b in enumerate(c["exempt"]["boxes"], start=1))
        return (f'<p>{esc(c["intro"])}</p>\n'
                f'<noscript><p class="calc-no-script">{esc(c["no_script"])}</p></noscript>\n'
                f'<form class="calc checker-form" id="mtd-checker" novalidate hidden>\n'
                f'<fieldset class="checker-question">\n<legend>{esc(c["question"])}</legend>\n'
                f'<div class="checker-choices">\n{choices}</div>\n</fieldset>\n'
                f'<div class="checker-years" hidden>\n{years}'
                f'<p class="checker-hint" id="mtd-hint">{esc(c["hint"])}</p>\n</div>\n'
                f'<p class="checker-notice">{esc(c["notice"])}</p>\n'
                f'<p class="calc-go checker-go" hidden><button type="submit" class="button">{esc(c["button"])}'
                f'</button></p>\n'
                f'<div class="calc-results checker-results" aria-live="polite"></div>\n'
                f'<div class="checker-after" hidden>\n'
                f'<h3 class="checker-next-heading">{esc(c["next"]["heading"])}</h3>\n'
                f'<ul class="checker-next">\n{lines}</ul>\n'
                f'<fieldset class="checker-exempt">\n<legend>{esc(c["exempt"]["heading"])}</legend>\n'
                f'<ul class="checker-boxes">\n{boxes}</ul>\n</fieldset>\n</div>\n'
                f'<p class="checker-print-action" hidden><button type="button" class="button button-outline">'
                f'{esc(c["print"])}</button></p>\n'
                f'<p class="calc-note checker-note">{esc(c["note"].format(reviewed=reviewed))}</p>\n</form>\n'
                f'<div class="checker-print" id="checker-print"></div>\n')

    @staticmethod
    def quote(g: dict) -> str:
        """17o: a plain quote in a guide's help box, above the product cards, under its own heading: the person's words
        as they gave them, then their name and what we sent them. No stars, no rating and nothing in the structured
        data: it's a quote, not a review."""
        q = g["help"].get("quote")
        if not q:
            return ""
        if set(q) != QUOTE_KEYS:
            raise ValueError(f"{g['path']}: a quote has {sorted(q)}, not {sorted(QUOTE_KEYS)}")
        return (f'<h3 class="quote-heading">{esc(q["heading"])}</h3>\n<figure class="quote">\n'
                f'<blockquote><p>“{esc(q["words"])}”</p></blockquote>\n'
                f'<figcaption>{esc(q["by"])}</figcaption>\n</figure>\n')

    def calculator(self, c: dict) -> str:
        """The debt calculator (17j), from a section's `calculator`: its words, how many debts it starts with (`rows`)
        and how many it takes (`most`). assets/debt-calculator.js shows the form, adds a debt at a time and answers
        Compare in the live region under it. The form is written hidden, so without JavaScript there's only the line
        saying to turn it on. Its fields have labels but no names, so nothing typed would go anywhere even if the form
        were sent, and the page's policy refuses to send it."""
        if not c["debt"].endswith("{n}") or set(c["fields"]) != {"name", "balance", "apr", "minimum"}:
            raise ValueError("a calculator needs its four fields, and its debts named with the number last")
        money = 'type="number" inputmode="decimal" min="0" step="0.01" autocomplete="off"'
        kinds = {"name": 'type="text" autocomplete="off"', "balance": money, "minimum": money,
                 "apr": 'type="number" inputmode="decimal" min="0" step="any" autocomplete="off"'}

        def field(ident: str, key: str, label: str, css: str = "calc-field") -> str:
            words = esc(label).replace(" %", "&nbsp;%")      # "APR %" stays together on a phone
            return (f'<p class="{css}"><label for="{ident}">{words}</label>'
                    f'<input id="{ident}" {kinds.get(key, money)} data-field="{key}"></p>\n')

        rows = "".join(f'<fieldset>\n<legend>{esc(c["debt"].format(n=n))}</legend>\n<div class="calc-fields">\n'
                       + "".join(field(f"debt-{n}-{key}", key, label) for key, label in c["fields"].items())
                       + "</div>\n</fieldset>\n" for n in range(1, c["rows"] + 1))
        return (f'<noscript><p class="calc-no-script">{esc(c["no_script"])}</p></noscript>\n'
                f'<form class="calc" id="debt-calculator" data-most="{c["most"]}" hidden>\n'
                f'<div class="calc-debts">\n{rows}</div>\n'
                f'<p class="calc-more"><button type="button" class="button button-outline">'
                f'{esc(c["add"])}</button></p>\n'
                + field("debt-extra", "extra", c["extra"], "calc-field calc-extra")
                + f'<p class="calc-go"><button type="submit" class="button">{esc(c["compare"])}</button></p>\n'
                f'<div class="calc-results" aria-live="polite"></div>\n'
                f'<p class="calc-note">{esc(c["note"])}</p>\n'
                + "".join(f'<p class="calc-note">{self.inline(p)}</p>\n' for p in c.get("after_note", []))   # 17t
                + '</form>\n')

    def savings_calculator(self, c: dict) -> str:
        """17zb: the savings challenge calculator on a chart's page, from its `calculator`: its words, which challenge
        it's for (`kind`) and, for the 52-week one, its steps. assets/savings-calculator.js fills in the answers and
        the plan as the reader chooses. The form is on the page from the start, with its answers' places, so nothing
        below it jumps when the script runs; without JavaScript the stylesheet leaves it out (`scripting: none`) and
        there's the line saying so. Its fields have labels but no names, and the page's policy sends nothing."""
        if c["kind"] not in ("1p", "52-week") or list(c["views"]) not in (["month", "week", "day"], ["month", "week"]):
            raise ValueError("a savings calculator is for the 1p or the 52-week challenge, by month, week or day")

        def choice(ident: str, label: str, options: dict, chosen: str) -> str:
            items = "".join(f'<option value="{esc(v)}"{" selected" if v == chosen else ""}>{esc(text)}</option>'
                            for v, text in options.items())
            return (f'<p class="calc-field"><label for="{ident}">{esc(label)}</label>'
                    f'<select id="{ident}" autocomplete="off">{items}</select></p>\n')

        fields = (f'<p class="calc-field"><label for="plan-start">{esc(c["start"])}</label><input type="date" '
                  f'id="plan-start" value="{c["opens"]}" min="2020-01-01" max="2099-12-31" autocomplete="off" '
                  f'aria-describedby="plan-line"></p>\n')
        if c.get("steps"):
            fields += choice("plan-step", c["step"], c["steps"], "100")
        fields += choice("plan-order", c["order"], c["orders"], "up")
        answers = "".join(f'<div><dt>{esc(c["answers"][key])}</dt><dd data-answer="{key}">–</dd></div>\n'
                          for key in ("now", "saved", "finish", "total"))
        views = "".join(f'<button type="button" class="button button-outline" value="{key}" '
                        f'aria-pressed="{"true" if key == "month" else "false"}">{esc(text)}</button>\n'
                        for key, text in c["views"].items())
        return (f'<section class="calculator" id="{slug(c["h2"])}">\n<h2>{esc(c["h2"])}</h2>\n<p>{esc(c["line"])}</p>\n'
                f'<noscript><p class="calc-no-script">{esc(c["no_script"])}</p></noscript>\n'
                f'<form class="calc plan" id="savings-calculator" data-kind="{c["kind"]}" novalidate>\n'
                f'<div class="calc-fields plan-fields">\n{fields}</div>\n'
                f'<div class="calc-results plan-results" aria-live="polite">\n<dl class="plan-answers">\n{answers}</dl>\n'
                f'<p class="plan-line" id="plan-line"></p>\n</div>\n'
                f'<div class="plan-views" role="group" aria-label="{esc(c["show"])}">\n{views}</div>\n'
                f'<p class="plan-note"></p>\n<div class="plan-tables" data-view="month"></div>\n'
                f'<p class="calc-go plan-go"><button type="button" class="button">{esc(c["print"])}</button></p>\n'
                f'<p class="calc-note">{esc(c["note"])}</p>\n</form>\n</section>')

    def about(self) -> str:
        c = self.pages["about"]
        parts = [f'<h1>{esc(c["h1"])}</h1>', f'<p class="answer">{self.inline(c["intro"])}</p>']
        for s in c["sections"]:
            body = self.about_photo() if s["id"] == "who-we-are" else ""
            body += "".join(f"<p>{self.inline(p)}</p>\n" for p in s.get("paras", []))
            if s.get("signature"):         # 17l: Dom's story, signed, then the rest of "Who we are"
                body += f'<p class="signature">{esc(s["signature"])}</p>\n'
            body += "".join(f"<p>{self.inline(p)}</p>\n" for p in s.get("after", []))
            if s.get("list"):
                body += "<ul>\n" + "".join(f"<li>{self.inline(i)}</li>\n" for i in s["list"]) + "</ul>\n"
            if s.get("ai"):
                body += f'<p class="ai-statement">{esc(AI_LINE)}</p>\n'
            parts.append(f'<section id="{s["id"]}">\n<h2>{esc(s["h2"])}</h2>\n{body}</section>')
        shown = [f'<a href="mailto:{esc(v)}">{esc(v)}</a>' if "@" in v else esc(v)
                 for v in (self.config[key] for key in ("trader_name", "address", "contact_email")) if v]
        if shown:   # an empty value drops out of the line; with none set, the block isn't shown
            line = ' <span aria-hidden="true">·</span> '.join(shown)
            parts.append(f'<section id="trader">\n<h2>Trader details</h2>\n'
                         f'<p class="trader">{line}. {self.inline(c["trader_note"])}</p>\n</section>')
        items = "".join(f'<li><a href="{g["path"]}">{esc(g["h1"])}</a></li>' for g in self.guides)
        parts.append(f'<section id="guides">\n<h2>Our guides</h2>\n<ul>{items}</ul>\n</section>')
        body = '<article class="wrap narrow about">\n' + "\n".join(parts) + "\n</article>"
        ld = self.jsonld({"@type": "AboutPage", "url": f"{self.base}/about/", "name": c["title"],
                          "about": {"@id": f"{self.base}/#organization"}})
        return self.page("/about/", c["title"], c["description"], body, jsonld=ld, current="about")

    def professionals_line(self) -> str:
        """17ze: the one line that leads to the page for professionals, in the same words wherever it's shown."""
        return f'<p class="professionals-line">{self.inline(self.pages[PROFESSIONALS]["link_line"])}</p>\n'

    def professionals(self) -> str:
        """The page for professionals (17ze): the answer, two example covers side by side, a card for each edition with
        its price from content/prices.json, how an edition with a practice's name on it is made, what clients get, the
        celebrant's quote as it stands on the guide named by `quote_from`, and the questions."""
        c = self.pages[PROFESSIONALS]
        width, height = COVER_SIZE
        covers = "".join(
            f'<img src="/assets/img/covers/{p["file"]}.webp" srcset="{srcset("/assets/img/covers/" + p["file"], width)}" '
            f'sizes="{COVER_SIZES}" alt="{esc(p["alt"])}" width="{width}" height="{height}" decoding="async">\n'
            for p in c["covers"]["pictures"])
        w = c["which"]
        editions = "".join(
            f'<article class="edition card-{e["colour"]}">\n<h3>{esc(e["name"])}</h3>\n<p>{esc(e["line"])}</p>\n'
            f'<p class="edition-price">{esc(self.prices["products"][e["key"]])}</p>\n'
            f'<p class="edition-action"><a class="button" href="{esc(self.etsy(e["key"]))}" rel="noopener" '
            f'aria-label="{esc(w["button"])}: {esc(e["name"])}">{esc(w["button"])}</a></p>\n</article>\n'
            for e in w["editions"])
        steps = "".join(f"<li>{self.inline(s)}</li>\n" for s in c["how"]["steps"])
        gets = "".join(f"<li>{self.inline(i)}</li>\n" for i in c["what"]["list"])
        quoted = next(g for g in self.guides if g["path"] == c["quote_from"])
        parts = [f'<p class="eyebrow">{esc(c["eyebrow"])}</p>', f'<h1>{esc(c["h1"])}</h1>',
                 f'<p class="answer">{self.inline(c["answer"])}</p>',
                 f'<figure class="covers">\n<div class="cover-pair">\n{covers}</div>\n'
                 f'<figcaption>{esc(c["covers"]["caption"])}</figcaption>\n</figure>',
                 f'<section id="{slug(w["h2"])}">\n<h2>{esc(w["h2"])}</h2>\n'
                 f'<p class="edition-note">{esc(self.prices["note"])}</p>\n<div class="editions">\n{editions}</div>\n'
                 f'</section>',
                 f'<section id="{slug(c["how"]["h2"])}">\n<h2>{esc(c["how"]["h2"])}</h2>\n<ol class="steps">\n{steps}</ol>\n'
                 f'</section>',
                 f'<section id="{slug(c["what"]["h2"])}">\n<h2>{esc(c["what"]["h2"])}</h2>\n<ul class="bullets">\n{gets}</ul>\n'
                 f'{self.quote(quoted)}</section>',
                 f'<section class="faq" id="questions">\n<h2>Questions and answers</h2>\n{self.questions(c["faq"])}</section>',
                 f'<p class="closing">{self.inline(c["closing"])}</p>']
        body = '<article class="wrap narrow professionals">\n' + "\n".join(parts) + "\n</article>"
        url = f"{self.base}{c['path']}"
        web = {"@type": "WebPage", "url": url, "name": c["title"], "description": c["description"],
               "inLanguage": c["lang"], "publisher": {"@id": f"{self.base}/#organization"}}
        return self.page(c["path"], c["title"], c["description"], body, lang=c["lang"],
                         jsonld=self.jsonld(web, self.faq_page(c["faq"])), current="professionals",
                         share=(c["share"]["picture"], c["share"]["alt"]))

    def chart_page(self, key: str) -> str:
        """A free savings chart's page (17q, 17r), in a guide's layout and with its parts: the breadcrumb, the
        eyebrow, the h1, then straight under it the "In short" answer with the figures in it (17r), when it was last
        reviewed, the download buttons, a few lines on the chart, how it adds up (a real table, its figures from
        tools/chart_words.py), its `tables` to look things up in (17zf: by week, by month or by step), the catch and
        the ways round it (one may link to another chart), the Savings Challenge Tracker's card under its "From" price (shown as the home page shows
        prices, from content/prices.json) and a line for the 2027 pack, the questions (the guides' own component and
        FAQPage markup), the related pages and the guidance line. The footer's AI line is the template's, as on every
        page. No byline: Dom's name is only where it already was. The PDFs are plain links, so they open in the
        browser's own viewer, with nothing to sign up for. 17zb: a page may have a `calculator`, straight after its
        buttons, with the lines on the chart under a heading of their own (`about_heading`); a `next_step` (17zh); a `how`; and a catch that's only words, or a help box with no pack line.
        17zj: the habit chart's page has its own words for its PDFs and its table, and `savings` in place of a catch."""
        c = self.pages[key]
        url = f"{self.base}{c['path']}"
        reviewed = f'<time datetime="{c["reviewed"]}">{long_date(c["reviewed"])}</time>'
        path = habit_words.path if c["chart"] == habit_words.CHART else chart_words.path                 # 17zj
        buttons = " ".join(
            f'<a class="button{"" if n == 0 else " button-outline"}" href="{path(c["chart"], ed)}" '
            f'type="application/pdf">{esc(c["buttons"][ed])}</a>' for n, ed in enumerate(chart_words.EDITIONS))
        parts = [f'<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span aria-hidden="true">›'
                 f'</span> {esc(c["crumb"])}</nav>',
                 f'<p class="eyebrow">{esc(c["eyebrow"])}</p>', f'<h1>{esc(c["h1"])}</h1>',
                 f'<p class="answer in-short"><strong>In short:</strong> {self.inline(c["in_short"])}</p>',
                 f'<p class="byline">Last reviewed {reviewed}</p>',
                 f'<p class="downloads">{buttons}</p>',
                 f'<p class="download-note">{esc(c["download_note"])}</p>',
                 *([self.savings_calculator(c["calculator"]),
                    *self.next_step(c),
                    f'<h2 id="{slug(c["about_heading"])}">{esc(c["about_heading"])}</h2>'] if c.get("calculator")
                   else self.next_step(c)),
                 self.chart_picture(c, path(c["chart"], "uk")),
                 "".join(f"<p>{self.inline(p)}</p>\n" for p in c["about_chart"]).rstrip("\n")]
        if c.get("how"):                        # 17zb
            w = c["how"]
            items = "".join(f"<li>{self.inline(i)}</li>\n" for i in w["list"])
            parts.append(f'<section id="{slug(w["h2"])}">\n<h2>{esc(w["h2"])}</h2>\n<p>{self.inline(w["intro"])}</p>\n'
                         f'<ul class="bullets">\n{items}</ul>\n<p>{self.inline(w["after"])}</p>\n</section>')
        a = c["adds_up"]
        ident = slug(a["h2"])
        parts.append(f'<section id="{ident}">\n<h2 id="{ident}-heading">{esc(a["h2"])}</h2>\n'
                     f'<p>{self.inline(a["intro"])}</p>\n'
                     + self.chart_table(a["columns"], self.adds_up_rows(c), f"{ident}-heading")
                     + f'<p>{self.inline(a["after"])}</p>\n</section>')
        parts += [self.look_up(c, t) for t in c.get("tables", [])]                  # 17zf
        k = c.get("catch") or c["savings"]                                          # 17zj: a habit has no catch
        paras = "".join(f"<p>{self.inline(p)}</p>\n" for p in k["paras"])
        items = "".join(f"<li>{self.catch_item(i)}</li>\n" for i in k.get("list", []))
        parts.append(f'<section id="{slug(k["h2"])}">\n<h2>{esc(k["h2"])}</h2>\n{paras}'
                     + (f'<ul class="bullets">\n{items}</ul>\n' if items else "") + '</section>')
        h = c["help"]
        price = self.prices["products"][h["product"]]
        pack = f'\n<p class="pack-line">{self.inline(h["pack"])}</p>' if h.get("pack") else ""
        parts.append(f'<section class="help" id="help">\n<h2>{esc(h["h2"])}</h2>\n<p>{self.inline(h["intro"])}</p>\n'
                     f'<p class="from"><strong>From {esc(price)}</strong> '
                     f'<span class="from-note">{esc(self.prices["note"])}</span></p>\n'
                     f'{self.cards([h["product"]], current=c["path"], sizes="guide")}{pack}\n</section>')
        faq = self.questions(c["faq"])        # 17r
        parts.append(f'<section class="faq" id="questions">\n<h2>Questions and answers</h2>\n{faq}</section>')
        m = c["more"]
        titles = {g["path"]: g["h1"] for g in self.guides} | {self.pages[p]["path"]: self.pages[p]["h1"]
                                                              for p in CHART_PAGES}
        line = f'<p class="more-line">{self.inline(m["line"])}</p>\n' if m.get("line") else ""
        more = "".join(f'<li><a href="{p}">{esc(titles[p])}</a></li>' for p in m["pages"])
        parts.append(f'<section class="related" id="{slug(m["h2"])}">\n<h2>{esc(m["h2"])}</h2>\n{line}'
                     f'<ul>{more}</ul>\n</section>')
        parts.append(f'<p class="guidance">{GUIDANCE}</p>')
        body = '<article class="guide chart wrap narrow">\n' + "\n".join(parts) + "\n</article>"
        org = {"@id": f"{self.base}/#organization"}
        article = {"@type": "Article", "headline": c["h1"], "description": c["description"], "inLanguage": c["lang"],
                   "datePublished": c["published"], "dateModified": c["reviewed"], "url": url,
                   "mainEntityOfPage": url, "author": org,
                   "image": [f"{self.base}{c['share']['picture']}", f"{self.base}{self.own_picture(c)}-3x.webp"],     # 17zk
                   "publisher": org}
        crumbs = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{self.base}/"},
            {"@type": "ListItem", "position": 2, "name": c["crumb"], "item": url}]}
        faq_ld = self.faq_page(c["faq"])
        return self.page(c["path"], c["title"], c["description"], body, lang=c["lang"],
                         jsonld=self.jsonld(article, crumbs, faq_ld), og_type="article", current="guide",
                         share=(c["share"]["picture"], c["share"]["alt"]),
                         script=SAVINGS_JS if c.get("calculator") else False)                      # 17zb

    @staticmethod
    def own_picture(c: dict) -> str:
        return f"/assets/img/charts/{c['picture']['file']}"

    def chart_picture(self, c: dict, pdf: str) -> str:
        """17zk: the whole blank UK chart on its own page, just before the lines about it, made from the PDF by
        tools/make_chart_pictures.py. It opens the PDF, as the first button does. It's below the first screen, so it
        loads as it's scrolled to, and its size is set, so nothing moves. A browser picks its file from the srcset; the
        src is the biggest one, as that's the one a search engine reads."""
        picture, alt = self.own_picture(c), esc(c["picture"]["alt"])
        width, height = image_size(self.root / f"{picture.lstrip('/')}.webp")
        sideways = width > height
        return (f'<p class="chart-picture{" sideways" if sideways else ""}"><a href="{pdf}" type="application/pdf" '
                f'aria-label="{alt} Open the UK chart (PDF)."><img src="{picture}-3x.webp" srcset="{srcset(picture, width)}" '
                f'sizes="{OWN_PICTURE_SIZES[sideways]}" alt="{alt}" width="{width}" height="{height}" loading="lazy" '
                f'decoding="async"></a></p>')

    def next_step(self, c: dict) -> list[str]:
        """17zh: a chart page's one line to the tracker, from its optional `next_step`: straight after the calculator, or
        after the download note on a page without one. {price} is its product's, from content/prices.json. "Print my plan"
        prints only its own sheets, so the line is never on them. 17zj: with `strip`, its button's words, it's a small
        strip: the product's card picture, small (the card's own file, so there's nothing more to fetch than its 1x
        picture), the same words and the button. It stays in its place in the page: nothing pops up or follows."""
        if not c.get("next_step"):
            return []
        key = c["help"]["product"]
        words = self.inline(c["next_step"].replace("{price}", self.prices["products"][key]))
        if not c.get("strip"):
            return [f'<p class="next-step">{words}</p>']
        p, (width, height) = self.products[key], CARD_SIZE
        return [f'<div class="next-step strip">\n<img src="/assets/img/cards/{key}.webp" alt="{esc(p["alt"])}" '
                f'width="{width}" height="{height}" loading="lazy" decoding="async">\n<p>{words}</p>\n'
                f'<p class="strip-action"><a class="button button-small" href="{esc(self.etsy(p["links"][0]["key"]))}" '
                f'rel="noopener" aria-label="{esc(c["strip"])}: {esc(p["name"])}">{esc(c["strip"])}</a></p>\n</div>']

    def look_up(self, c: dict, t: dict) -> str:
        """17zf: a section of a chart's page that's a table to look things up in, by its `kind`, every figure worked out
        from tools/chart_words.py. One with `show`, a long one, is closed on a phone until its words are tapped (its
        rows are in the page all the same); assets/site.css shows it whole on anything wider."""
        css, rows = {"weeks": ("weekly", self.week_rows), "week-months": ("monthly", self.week_month_rows),
                     "steps": ("steps", lambda: self.step_rows(c["calculator"]["steps"])),
                     "penny-weeks": ("weekly", lambda: self.weekly_rows(t["last"])),
                     "penny-months": ("monthly", self.penny_month_rows),
                     "penny-steps": ("daily", lambda: self.penny_step_rows(t["steps"]))}[t["kind"]]      # 17zg
        ident = slug(t["h2"])
        table = self.chart_table(t["columns"], rows(), f"{ident}-heading")
        if t.get("show"):
            table = f'<details class="long-table">\n<summary>{esc(t["show"])}</summary>\n{table}</details>\n'
        line = f'<p>{self.inline(t["line"])}</p>\n' if t.get("line") else ""
        return (f'<section class="{css}" id="{ident}">\n<h2 id="{ident}-heading">{esc(t["h2"])}</h2>\n{line}{table}'
                f'</section>')

    @staticmethod
    def starts(day: int) -> str:
        """The date of a day of the year, short, for a table: 24 Dec."""
        when = chart_words.day_date(day)
        return f"{when.day} {chart_words.MONTHS[when.month - 1][:3]}"

    @classmethod
    def week_rows(cls) -> list[tuple[str, ...]]:
        """17zf: the 52-week challenge's weeks, each with its first day in the chart's year, its amount and the running
        total."""
        return [(str(w), cls.starts(7 * w - 6), chart_words.money("£", chart_words.amount(w)),
                 chart_words.money("£", chart_words.total(w))) for w in range(1, chart_words.WEEKS + 1)]

    @staticmethod
    def week_month_rows() -> list[tuple[str, ...]]:
        """17zf: the 52-week challenge by month: the weeks that start in it, what they come to and the running total."""
        rows = []
        for m, name in enumerate(chart_words.MONTHS, 1):
            weeks = [w for w in range(1, chart_words.WEEKS + 1) if chart_words.day_date(7 * w - 6).month == m]
            rows.append((name, f"{weeks[0]} to {weeks[-1]}",
                         chart_words.money("£", sum(chart_words.amount(w) for w in weeks)),
                         chart_words.money("£", chart_words.total(weeks[-1]))))
        return rows

    @staticmethod
    def step_rows(steps: dict) -> list[tuple[str, ...]]:
        """17zf: the calculator's weekly steps, in pennies: each one's last week and its total."""
        return [(chart_words.short("£", step), chart_words.short("£", step * chart_words.WEEKS),
                 chart_words.short("£", step * chart_words.total(chart_words.WEEKS))) for step in map(int, steps)]

    @staticmethod
    def penny_month_rows() -> list[tuple[str, ...]]:
        """The 1p challenge's month totals (17r) and, since 17zf, the running total."""
        return [(name, chart_words.pounds("£", chart_words.pennies_total(chart_words.month_days(m))),
                 chart_words.pounds("£", chart_words.through_month(m))) for m, name in enumerate(chart_words.MONTHS, 1)]

    @staticmethod
    def penny_step_rows(steps: list[int]) -> list[tuple[str, ...]]:
        """17zg: the 1p challenge in bigger daily steps, in pennies: the first day, the last day and the total."""
        year = chart_words.pennies_total(range(1, chart_words.DAYS + 1))
        return [(f"{step}p a day", *(chart_words.short("£", n) for n in (step, step * chart_words.DAYS, step * year)))
                for step in steps]

    def guide_table(self, t: dict, label: str) -> str:
        """17zg: a table in a guide's section, built as the chart pages' are, by its `kind`: "glance", the savings
        challenges side by side, or "goals", what a year's total takes each week and each month."""
        rows = {"glance": self.glance_rows, "goals": self.goal_rows}[t["kind"]](t)
        return self.chart_table(t["columns"], rows, label)

    @staticmethod
    def glance_rows(t: dict) -> list[tuple[str, ...]]:
        """17zg: each challenge in its own words, then the most it asks for at once and its total, worked out from its
        `sums`: a step more each day or week, a number's worth, or a year's goal in months of whole pounds."""
        def figures(row: dict) -> tuple[int, int]:
            if row["sums"] == "months":         # the same each month, rounded up; December makes up the exact total
                return -(-row["goal"] // 12) * 100, row["goal"] * 100
            count = {"days": chart_words.DAYS, "weeks": chart_words.WEEKS, "numbers": chart_words.NUMBERS}[row["sums"]]
            return row["step"] * count, row["step"] * chart_words.pennies_total(range(1, count + 1))
        return [(row["challenge"], row["how"], *(chart_words.short("£", n) for n in figures(row))) for row in t["rows"]]

    @staticmethod
    def goal_rows(t: dict) -> list[tuple[str, ...]]:
        """17zg: a year's total in 52 or 12 equal payments, each rounded up to the next penny so it gets there."""
        return [(chart_words.money("£", goal), *(chart_words.pounds("£", -(-goal * 100 // n))
                                                for n in (chart_words.WEEKS, 12))) for goal in t["goals"]]

    def chart_table(self, columns: list[str], rows: list[tuple[str, ...]], label: str) -> str:
        """A table of figures on a chart's page or (17zg) in a guide, read out row by row and labelled by its heading's
        id. A cell's words may have links in them."""
        head = "".join(f'<th scope="col">{esc(text)}</th>' for text in columns)
        body = "".join(f'<tr><th scope="row">{self.inline(first)}</th>' + "".join(f"<td>{self.inline(cell)}</td>" for cell in rest)
                       + "</tr>\n" for first, *rest in rows)
        return (f'<table class="adds-up" aria-labelledby="{label}">\n<thead>\n<tr>{head}</tr>\n</thead>\n'
                f'<tbody>\n{body}</tbody>\n</table>\n')

    @classmethod
    def weekly_rows(cls, last: str) -> list[tuple[str, str, str, str]]:
        """17zb: the 1p challenge's 52 weeks, each with its first day (17zc), its amount and the running total, then day 365
        on its own."""
        rows, total = [], 0
        for week in range(1, chart_words.WEEKS + 1):
            amount = chart_words.penny_week(week)
            total += amount
            rows.append((str(week), cls.starts(7 * week - 6), amount, total))
        rows.append((last, cls.starts(chart_words.DAYS), chart_words.DAYS, total + chart_words.DAYS))
        return [(name, day, *(f"{n}p" if n < 100 else chart_words.pounds("£", n) for n in (amount, total)))
                for name, day, amount, total in rows]

    @staticmethod
    def adds_up_rows(c: dict) -> list[tuple[str, ...]]:
        """"How it adds up", worked out from tools/chart_words.py: the 52-week chart's running total after given weeks,
        or the 1p chart's at the end of given months."""
        a = c["adds_up"]
        if a.get("worths"):                     # 17zb: what each number is worth, the total and the dearest day
            return [tuple(chart_words.short("£", n) for n in (w, chart_words.hundred_total(w), w * chart_words.NUMBERS))
                    for w in chart_words.WORTHS]
        if "days" in a:                         # 17zj: a habit's days a week, and its target for a 30-day month
            return [(str(d), str(habit_words.target(d))) for d in a["days"]]
        if "weeks" in a:
            return [(str(w), chart_words.money("£", chart_words.total(w))) for w in a["weeks"]]
        return [(chart_words.MONTHS[m - 1], chart_words.pounds("£", chart_words.through_month(m))) for m in a["months"]]

    def catch_item(self, item) -> str:
        """One way round a chart's catch: its words, then (17r) the links to another chart's PDFs."""
        if isinstance(item, str):
            return self.inline(item)
        out = self.inline(item["text"])
        if "downloads" in item:
            d = item["downloads"]
            out += "".join(f'<br><a class="chart-link" href="{chart_words.path(d["chart"], ed)}" '
                           f'type="application/pdf">{esc(d["links"][ed])}</a>' for ed in chart_words.EDITIONS)
        return out

    def about_photo(self) -> str:
        """About's photo, from `about_photo` in site.json: a file in assets/img/, with its words in `about_photo_alt`.
        Empty until Dom supplies a real one; never a generated picture of a person."""
        name = self.config.get("about_photo", "")
        if not name:
            return ""
        alt = self.config.get("about_photo_alt", "")
        if not alt:
            raise ValueError("site.json: about_photo needs about_photo_alt, the words that describe the photo")
        width, height = image_size(self.root / "assets" / "img" / name)
        return (f'<img class="about-photo" src="/assets/img/{esc(name)}" alt="{esc(alt)}" width="{width}" '
                f'height="{height}" loading="lazy" decoding="async">\n')

    def not_found(self) -> str:
        c = self.pages["404"]
        body = (f'<article class="wrap narrow not-found">\n<h1>{esc(c["h1"])}</h1>\n<p>{self.inline(c["line"])}</p>\n'
                f'<p><a class="button" href="/">Go to the home page</a> '
                f'<a class="button button-outline" href="{esc(self.etsy("shop"))}" rel="noopener">Visit the shop on Etsy'
                f'</a></p>\n</article>')
        return self.page("/404.html", c["title"], c["description"], body, jsonld=self.jsonld(), index=False)

    # ---- the other files -------------------------------------------------------------------------------------------
    def pages_with_dates(self) -> list[tuple[str, str]]:
        return ([("/", self.pages["home"]["updated"])] + [(g["path"], g["reviewed"]) for g in self.guides]
                + [(self.pages[p]["path"], self.pages[p]["reviewed"]) for p in CHART_PAGES]          # 17q, 17r
                + [(self.pages[PROFESSIONALS]["path"], self.pages[PROFESSIONALS]["updated"])]        # 17ze
                + [("/about/", self.pages["about"]["updated"])])

    def sitemap(self) -> str:
        # 17zl: a page changed the day its strip did; its own "Last reviewed" is still when its facts were checked
        urls = "".join(f"<url><loc>{self.base}{path}</loc><lastmod>"
                       f"{max(day, self.sale['changed']) if path in self.on_sale else day}</lastmod></url>\n"
                       for path, day in self.pages_with_dates())
        return ('<?xml version="1.0" encoding="UTF-8"?>\n'
                f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')

    def robots(self) -> str:
        if not self.config["launched"]:
            return "# Not launched yet: please don't index this site.\nUser-agent: *\nDisallow: /\n"
        return f"# Everyone is welcome, AI crawlers included.\nUser-agent: *\nAllow: /\n\nSitemap: {self.base}/sitemap.xml\n"

    def llms(self) -> str:
        c = self.pages["home"]
        guides = "\n".join(f"- [{g['h1']}]({self.base}{g['path']}): {g['summary']}" for g in self.guides)
        products = "\n".join(f"- {p['name']} ({p['format']})" + (f": {p['outcome']}" if p["outcome"] else "")
                             for p in self.products.values())
        free = "\n".join(f"- [{self.pages[p]['h1']}]({self.base}{self.pages[p]['path']}): {self.pages[p]['description']}"
                         for p in CHART_PAGES)               # 17q, 17r: the free charts
        pro = self.pages[PROFESSIONALS]                     # 17ze
        sale = f"{self.sale['llms']}\n\n" if self.sale else ""              # 17zl
        return (f"# Brew & Paper\n\n> {c['llms_summary']}\n\n## Guides\n\n{guides}\n\n## Free printables\n\n{free}\n\n"
                f"## Our files\n\n{products}\n\n"
                f"Every file is on our Etsy shop: {self.etsy('shop')}\n\n{sale}## For professionals\n\n"
                f"- [{pro['h1']}]({self.base}{pro['path']}): {pro['description']}\n\n## About\n\n"
                f"- [About Brew & Paper]({self.base}/about/): who we are, how the files work, how we use AI, and "
                f"privacy.\n\n{AI_LINE}\n")


def is_home_page(url: str) -> bool:
    """True for an address with no page in it, such as https://www.nhs.uk/."""
    parts = urlsplit(url)
    return parts.path in ("", "/") and not parts.query and not parts.fragment


def sources_to_do(site) -> list[dict]:
    """The sources that still need an exact address (17b), as {guide, source, why}:

    - "search": the source names a page to search its site for (it lists the pages it `needs`, or says "(search");
    - "home": it links to a site's home page, and nobody has confirmed that the home page is the source itself
      (`"home_page_is_source": true` on the source).

    A source's `checked` date is when its fact was read, and is shown. `address_confirmed` (17c) is when its exact
    address was opened and its title confirmed; it is kept in the guide's file and not shown.
    """
    out = []
    for g in site.guides:
        for s in g["sources"]:
            if s.get("needs") or "(search" in s["text"]:
                out.append({"guide": g, "source": s, "why": "search"})
            elif is_home_page(s["url"]) and not s.get("home_page_is_source"):
                out.append({"guide": g, "source": s, "why": "home"})
    return out


def launch_problems(site) -> list[str]:
    """What stops the site launching: nothing until `launched` is true, then every source still to do."""
    if not site.config["launched"]:
        return []
    return [f"{t['guide']['path']}: {t['source']['text']}" for t in sources_to_do(site)]


def sources_todo_md(site) -> str:
    """SOURCES-TODO.md: the sources still to do, as a page to work through."""
    todo = sources_to_do(site)
    lines = ["# Sources that still need an exact address", "",
             "`python build.py` writes this file from `content/guides/*.json`, so don't edit it by hand: change the "
             "source in its guide's file and build again.", "",
             "The site doesn't launch until this list is empty. A test fails if `launched` is `true` in `site.json` "
             "while any source is still on it.", ""]
    if not todo:
        lines += ["Nothing to do: every source has its exact address.", ""]
    for why, heading, intro, last in (
            ("search", "Sources that say “search the site”",
             "Each needs the exact address of the page it names. Where one line names several pages, each page "
             "becomes a source of its own, with its own link and date.", "Page needed"),
            ("home", "Sources that link to a site's home page",
             "Each needs either the exact page, or a yes that the home page is the right address because the site "
             "itself is the source. A confirmed one is marked `\"home_page_is_source\": true` in its guide's file "
             "and leaves this list.", "")):
        rows = [t for t in todo if t["why"] == why]
        if not rows:
            continue
        head = ["Guide", "Source, as the page shows it", "Links to now"] + ([last] if last else [])
        lines += [f"## {heading} ({len(rows)})", "", intro, "",
                  "| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
        for t in rows:
            g, s = t["guide"], t["source"]
            cells = [f"{g['crumb']} (`{g['path']}`)", s["text"], s["url"]]
            if last:
                cells.append("; ".join(s.get("needs", [])) or "not named yet")
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    return "\n".join(lines)


def clean(out: Path) -> None:
    """Empty the output folder, keeping docs/CNAME exactly as it is."""
    out.mkdir(parents=True, exist_ok=True)
    for child in out.iterdir():
        if child.name in KEEP:
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def write(out: Path, path: str, text: str) -> None:
    target = out / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")


def build(out: Path = DOCS, root: Path = ROOT) -> Path:
    site = Site(root)
    clean(out)
    write(out, "/", site.home())
    for g in site.guides:
        write(out, g["path"], site.guide(g))
    for key in CHART_PAGES:                                            # 17q, 17r
        write(out, site.pages[key]["path"], site.chart_page(key))
    write(out, site.pages[PROFESSIONALS]["path"], site.professionals())            # 17ze
    write(out, "/about/", site.about())
    write(out, "/404.html", site.not_found())
    write(out, "/sitemap.xml", site.sitemap())
    write(out, "/robots.txt", site.robots())
    write(out, "/llms.txt", site.llms())
    (out / ".nojekyll").write_text("", encoding="utf-8")
    shutil.copytree(root / "assets", out / "assets")
    shutil.copyfile(root / "assets" / "favicon.ico", out / "favicon.ico")
    for path in sorted((root / AS_THEY_ARE).iterdir()):
        shutil.copyfile(path, out / path.name)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the Brew & Paper website into docs/.")
    parser.add_argument("--out", type=Path, default=DOCS)
    args = parser.parse_args()
    print(f"built {build(args.out)}")
    (ROOT / "SOURCES-TODO.md").write_text(sources_todo_md(Site(ROOT)), encoding="utf-8", newline="\n")
    print(f"sources still to do: {len(sources_to_do(Site(ROOT)))} (SOURCES-TODO.md)")
