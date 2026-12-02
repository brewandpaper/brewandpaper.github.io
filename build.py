"""Build the Brew & Paper website (prompts 17a to 17c) from the templates and content files into docs/, which GitHub
Pages serves from main. Python's standard library only.

    python build.py            # writes docs/ and SOURCES-TODO.md
    python build.py --out DIR  # writes the site somewhere else (the tests do)

- site.json: the address, whether the site is launched (until then every page says noindex and robots.txt shuts the
  door), the trader details for About and the social links for the footer (an empty value hides its line or link).
- links.json: every Etsy address, by key. Pages name a link by key, never by a typed address.
- content/products.json: one entry per live product. content/guides/*.json: one guide each. content/pages/*.json:
  Home, About and the not-found page.
- Inline links in the content: [words](/path/) for our pages, [words](etsy:key) for Etsy, [words](https://...) for an
  official source.
- SOURCES-TODO.md: the sources that still need an exact address, written from the guides. The site doesn't launch
  until it's empty (`launch_problems`).

The build never touches docs/CNAME: GitHub writes it when the custom domain is set.
"""

import argparse
import html
import json
import re
import shutil
import string
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
KEEP = {"CNAME"}                   # written by GitHub Pages for the custom domain: never deleted or changed
GUIDANCE = "This is general guidance, not financial, legal, tax or medical advice."
AI_LINE = ("We use AI tools to help draft and build our files and this website. Dom checks and tests everything by "
           "hand before it goes on sale.")
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
SOCIAL = (("instagram_url", "Instagram"), ("pinterest_url", "Pinterest"))     # the footer's links, in this order
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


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


class Site:
    def __init__(self, root: Path = ROOT):
        self.root = root
        self.config = read_json(root / "site.json")
        self.links = read_json(root / "links.json")
        catalogue = read_json(root / "content" / "products.json")
        self.families = catalogue["families"]
        self.products = {p["key"]: p for p in catalogue["products"]}
        self.guides = [read_json(p) for p in sorted((root / "content" / "guides").glob("*.json"))]
        self.guides.sort(key=lambda g: g["order"])
        self.pages = {p.stem: read_json(p) for p in (root / "content" / "pages").glob("*.json")}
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
        if target.startswith("/") or target.startswith("https://"):
            return target
        raise ValueError(f"A link must be /our-page/, etsy:key or https://: {target!r}")

    def inline(self, text: str) -> str:
        """Text with its [words](target) links as HTML, everything else escaped."""
        out, at = [], 0
        for m in LINK.finditer(text):
            out.append(esc(text[at:m.start()]))
            label, target = m.group(1), m.group(2)
            rel = "" if target.startswith("/") else ' rel="noopener"'
            out.append(f'<a href="{esc(self.href(target))}"{rel}>{esc(label)}</a>')
            at = m.end()
        out.append(esc(text[at:]))
        return "".join(out)

    # ---- pieces ----------------------------------------------------------------------------------------------------
    def card(self, key: str, heading: str = "h3", current: str = "", eager: bool = False) -> str:
        """A product's card. Several cards on a page say "See it on Etsy", so each link's accessible name adds the
        product ("See it on Etsy: Money Kit"). The card links to its guide, unless that's the page it's on (`current`).
        `eager` is for pictures in the first screen; the rest load as they're scrolled to."""
        p = self.products[key]
        name = esc(p["name"])

        def etsy(link: dict, css: str = "") -> str:
            return (f'<a{css} href="{esc(self.etsy(link["key"]))}" rel="noopener" '
                    f'aria-label="{esc(link["label"])}: {name}">{esc(link["label"])}</a>')

        first, *more = p["links"]
        button = etsy(first, ' class="button"')
        extra = "".join(f"<li>{etsy(link)}</li>" for link in more)
        guide = (f'<p class="card-guide"><a href="{esc(p["guide"])}" aria-label="Read the guide: {name}">Read the guide'
                 f'</a></p>\n' if p["guide"] and p["guide"] != current else "")
        loading = "" if eager else 'loading="lazy" '
        return (f'<article class="card card-{p["colour"]}">\n'
                f'<img src="/assets/img/products/{esc(p["image"])}" alt="{esc(p["alt"])}" width="400" height="400" '
                f'{loading}decoding="async">\n'
                f'<div class="card-body">\n<{heading}>{name}</{heading}>\n'
                f'<p class="card-format">{esc(p["format"])}</p>\n<p>{esc(p["outcome"])}</p>\n'
                f'<p class="card-action">{button}</p>\n'
                + (f'<ul class="card-more">{extra}</ul>\n' if extra else "")
                + guide + "</div>\n</article>")

    def cards(self, keys: list[str], heading: str = "h3", current: str = "", eager: int = 0) -> str:
        return ('<div class="cards">\n' + "\n".join(self.card(k, heading, current, i < eager)
                                                    for i, k in enumerate(keys)) + "\n</div>")

    def jsonld(self, data: dict) -> str:
        text = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
        return f'<script type="application/ld+json">\n{text}\n</script>\n'

    def organization(self) -> dict:
        same = [self.links["shop"]] + [self.config[k] for k in ("pinterest_url", "instagram_url") if self.config[k]]
        org = {"@type": "Organization", "@id": f"{self.base}/#organization", "name": "Brew & Paper",
               "url": f"{self.base}/", "logo": f"{self.base}/assets/logo-512.png",
               "slogan": "Life admin, one brew at a time.", "sameAs": same}
        if self.config["contact_email"]:
            org["email"] = self.config["contact_email"]
        return org

    def page(self, path: str, title: str, description: str, body: str, lang: str = "en-GB", jsonld: str = "",
             og_type: str = "website", index: bool = True) -> str:
        """A whole page. Until the site is launched every page says noindex; the not-found page always does."""
        if len(title) > 60 or len(description) > 155:
            raise ValueError(f"{path}: the title ({len(title)}) or description ({len(description)}) is too long")
        robots = "" if self.config["launched"] and index else '<meta name="robots" content="noindex">\n'
        canonical = f"{self.base}{path}"
        social = "".join(f' <span aria-hidden="true">·</span> <a href="{esc(self.config[key])}" rel="noopener">'
                         f'{label}</a>' for key, label in SOCIAL if self.config[key])    # ordinary links, same tab
        return self.template.substitute(
            lang=lang, title=esc(title), description=esc(description), robots=robots, canonical=esc(canonical),
            og_type=og_type, og_locale="en_US" if lang == "en-US" else "en_GB", og_image=f"{self.base}/assets/og.png",
            jsonld=jsonld, shop=esc(self.links["shop"]), social=social, body=body)

    # ---- pages -----------------------------------------------------------------------------------------------------
    def home(self) -> str:
        c = self.pages["home"]
        parts = [f'<section class="hero">\n<div class="wrap">\n<h1>Brew &amp; Paper</h1>\n'
                 f'<p class="tagline">{esc(c["tagline"])}</p>\n'
                 f'<p><a class="button button-large" href="{esc(self.etsy("shop"))}" rel="noopener">'
                 f'{esc(c["button"])}</a></p>\n<p class="lead">{self.inline(c["lead"])}</p>\n</div>\n</section>']
        for family in self.families:
            keys = [k for k, p in self.products.items() if p["family"] == family["key"]]
            parts.append(f'<section class="family" id="{family["key"]}">\n<div class="wrap">\n'
                         f'<h2>{esc(family["heading"])}</h2>\n<p class="lead">{esc(family["line"])}</p>\n'
                         f'{self.cards(keys, eager=4 if family is self.families[0] else 0)}\n</div>\n</section>')
        items = "\n".join(f'<li><a href="{g["path"]}">{esc(g["h1"])}</a><br><span>{esc(g["summary"])}</span></li>'
                          for g in self.guides)
        parts.append(f'<section class="guides" id="guides">\n<div class="wrap">\n<h2>{esc(c["guides_heading"])}</h2>\n'
                     f'<p class="lead">{esc(c["guides_line"])}</p>\n<ul class="guide-list">\n{items}\n</ul>\n'
                     f'<p>{self.inline(c["files_line"])}</p>\n</div>\n</section>')
        website = {"@type": "WebSite", "@id": f"{self.base}/#website", "name": "Brew & Paper", "url": f"{self.base}/",
                   "inLanguage": "en-GB", "publisher": {"@id": f"{self.base}/#organization"}}
        ld = self.jsonld({"@context": "https://schema.org", "@graph": [self.organization(), website]})
        return self.page("/", c["title"], c["description"], "\n".join(parts), jsonld=ld)

    def guide(self, g: dict) -> str:
        us = g["lang"] == "en-US"
        when = us_date if us else long_date
        url = f"{self.base}{g['path']}"
        toc = "\n".join(f'<li><a href="#{slug(s["h2"])}">{esc(s["h2"])}</a></li>' for s in g["sections"])
        parts = [f'<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span aria-hidden="true">›'
                 f'</span> {esc(g["crumb"])}</nav>',
                 f'<p class="eyebrow">{esc(g["eyebrow"])}</p>', f'<h1>{esc(g["h1"])}</h1>',
                 f'<p class="answer">{self.inline(g["answer"])}</p>',
                 f'<nav class="toc" aria-label="On this page">\n<h2 class="toc-heading">On this page</h2>\n<ul>\n{toc}\n'
                 f'<li><a href="#questions">Questions and answers</a></li>\n</ul>\n</nav>']
        for s in g["sections"]:
            body = "".join(f"<p>{self.inline(p)}</p>\n" for p in s.get("paras", []))
            if s.get("list"):
                body += '<ul class="checklist">\n' + "".join(f"<li>{self.inline(i)}</li>\n" for i in s["list"]) \
                        + "</ul>\n"
            body += "".join(f"<p>{self.inline(p)}</p>\n" for p in s.get("after", []))
            parts.append(f'<section id="{slug(s["h2"])}">\n<h2>{esc(s["h2"])}</h2>\n{body}</section>')
        r = g["ritual"]
        steps = "".join(f"<li>{self.inline(s)}</li>\n" for s in r["steps"])
        parts.append(f'<section class="ritual" id="{slug(r["h2"])}">\n<h2>{esc(r["h2"])}</h2>\n'
                     f'<p>{self.inline(r["intro"])}</p>\n<ol>\n{steps}</ol>\n<p>{self.inline(r["after"])}</p>\n</section>')
        parts.append(f'<section class="help" id="help">\n<h2>How Brew &amp; Paper can help</h2>\n'
                     f'<p>{self.inline(g["help"]["intro"])}</p>\n'
                     f'{self.cards(g["help"]["products"], current=g["path"])}\n</section>')
        faq = "".join(f'<h3>{esc(q["q"])}</h3>\n<p>{esc(q["a"])}</p>\n' for q in g["faq"])
        parts.append(f'<section class="faq" id="questions">\n<h2>Questions and answers</h2>\n{faq}</section>')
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
                     f'<p class="reviewed">Last reviewed: <time datetime="{g["reviewed"]}">{when(g["reviewed"])}</time>'
                     f'</p>\n</section>')
        parts.append(f'<p class="guidance">{GUIDANCE}</p>')
        body = '<article class="guide wrap narrow">\n' + "\n".join(parts) + "\n</article>"
        article = {"@type": "Article", "headline": g["h1"], "description": g["description"], "inLanguage": g["lang"],
                   "datePublished": g["published"], "dateModified": g["reviewed"], "url": url,
                   "mainEntityOfPage": url, "image": f"{self.base}/assets/og.png",
                   "author": {"@id": f"{self.base}/#organization"}, "publisher": self.organization()}
        crumbs = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{self.base}/"},
            {"@type": "ListItem", "position": 2, "name": g["crumb"], "item": url}]}
        faq_ld = {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}}
            for q in g["faq"]]}
        ld = self.jsonld({"@context": "https://schema.org", "@graph": [article, crumbs, faq_ld]})
        return self.page(g["path"], g["title"], g["description"], body, lang=g["lang"], jsonld=ld, og_type="article")

    def about(self) -> str:
        c = self.pages["about"]
        parts = [f'<h1>{esc(c["h1"])}</h1>', f'<p class="answer">{self.inline(c["intro"])}</p>']
        for s in c["sections"]:
            body = "".join(f"<p>{self.inline(p)}</p>\n" for p in s.get("paras", []))
            if s.get("list"):
                body += "<ul>\n" + "".join(f"<li>{self.inline(i)}</li>\n" for i in s["list"]) + "</ul>\n"
            if s.get("ai"):
                body += f'<p class="ai-statement">{esc(AI_LINE)}</p>\n'
            parts.append(f'<section id="{s["id"]}">\n<h2>{esc(s["h2"])}</h2>\n{body}</section>')
        lines = [(label, self.config[key]) for key, label in (
            ("trader_name", "Trading name"), ("address", "Address"), ("contact_email", "Email")) if self.config[key]]
        if lines:   # an empty value hides its line; with none set, the block isn't shown (social links: the footer)
            rows = []
            for label, value in lines:
                if "@" in value:
                    value_html = f'<a href="mailto:{esc(value)}">{esc(value)}</a>'
                else:
                    value_html = esc(value)
                rows.append(f"<dt>{label}</dt><dd>{value_html}</dd>")
            parts.append(f'<section id="trader">\n<h2>Trader details</h2>\n<dl class="trader">{"".join(rows)}</dl>\n'
                         f'</section>')
        items = "".join(f'<li><a href="{g["path"]}">{esc(g["h1"])}</a></li>' for g in self.guides)
        parts.append(f'<section id="guides">\n<h2>Our guides</h2>\n<ul>{items}</ul>\n</section>')
        body = '<article class="wrap narrow about">\n' + "\n".join(parts) + "\n</article>"
        ld = self.jsonld({"@context": "https://schema.org", "@graph": [
            {"@type": "AboutPage", "url": f"{self.base}/about/", "name": c["title"],
             "about": {"@id": f"{self.base}/#organization"}}, self.organization()]})
        return self.page("/about/", c["title"], c["description"], body, jsonld=ld)

    def not_found(self) -> str:
        c = self.pages["404"]
        body = (f'<article class="wrap narrow not-found">\n<h1>{esc(c["h1"])}</h1>\n<p>{self.inline(c["line"])}</p>\n'
                f'<p><a class="button" href="/">Go to the home page</a> '
                f'<a class="button button-quiet" href="{esc(self.etsy("shop"))}" rel="noopener">Visit the shop on Etsy'
                f'</a></p>\n</article>')
        return self.page("/404.html", c["title"], c["description"], body, index=False)

    # ---- the other files -------------------------------------------------------------------------------------------
    def pages_with_dates(self) -> list[tuple[str, str]]:
        return ([("/", self.pages["home"]["updated"])] + [(g["path"], g["reviewed"]) for g in self.guides]
                + [("/about/", self.pages["about"]["updated"])])

    def sitemap(self) -> str:
        urls = "".join(f"<url><loc>{self.base}{path}</loc><lastmod>{day}</lastmod></url>\n"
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
        products = "\n".join(f"- {p['name']} ({p['format']}): {p['outcome']}" for p in self.products.values())
        return (f"# Brew & Paper\n\n> {c['llms_summary']}\n\n## Guides\n\n{guides}\n\n## Our files\n\n{products}\n\n"
                f"Every file is on our Etsy shop: {self.etsy('shop')}\n\n## About\n\n"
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
    write(out, "/about/", site.about())
    write(out, "/404.html", site.not_found())
    write(out, "/sitemap.xml", site.sitemap())
    write(out, "/robots.txt", site.robots())
    write(out, "/llms.txt", site.llms())
    (out / ".nojekyll").write_text("", encoding="utf-8")
    shutil.copytree(root / "assets", out / "assets")
    shutil.copyfile(root / "assets" / "favicon.ico", out / "favicon.ico")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the Brew & Paper website into docs/.")
    parser.add_argument("--out", type=Path, default=DOCS)
    args = parser.parse_args()
    print(f"built {build(args.out)}")
    (ROOT / "SOURCES-TODO.md").write_text(sources_todo_md(Site(ROOT)), encoding="utf-8", newline="\n")
    print(f"sources still to do: {len(sources_to_do(Site(ROOT)))} (SOURCES-TODO.md)")
