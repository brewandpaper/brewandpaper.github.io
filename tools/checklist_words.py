"""What goes into each guide's free printable checklist (prompt 17l), with the standard library only, so the site's
tests can check the PDFs without reportlab: the product line, the footer, the AI sentence and the fingerprint that
tools/make_checklists.py writes into each file's keywords.
"""

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOOTER = ("brewandpaper.co.uk · © 2026 Brew & Paper · General guidance, not financial, legal, tax or medical "
          "advice.")
# what the fingerprint covers besides the guide's words: this file and the tool that draws the pages
TOOLS = (ROOT / "tools" / "checklist_words.py", ROOT / "tools" / "make_checklists.py")


def ai_sentence() -> str:
    """The site footer's AI sentence, exactly as templates/base.html has it, without its link."""
    template = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
    return re.search(r'<p class="ai-line">(.*?) <a ', template).group(1)


def product_line(site, g: dict) -> tuple[str, str]:
    """The guide's "Short of time?" line, in its own words, and the product's Share & Save link."""
    import build
    p = site.products[g["help"]["products"][0]]
    url = site.etsy(p["links"][0]["key"])
    said = g.get("callout", build.CALLOUT[site.kind(g)])
    return f"Short of time? Our {p['name']} {said.rstrip('.')}:", url


def paper_list(section: dict) -> list[str]:
    """A section's list as its checklist prints it (17zh): the guide's own words but for the pieces in the section's
    `on_paper`, where a link's words lead nowhere on paper and the address takes their place."""
    items = list(section["list"])
    for words, paper in section.get("on_paper", {}).items():
        if sum(item.count(words) for item in items) != 1:
            raise ValueError(f"{section['h2']!r}: on_paper's {words!r} isn't in its list once")
        items = [item.replace(words, paper) for item in items]
    return items


def fingerprint(site, g: dict) -> str:
    """What a checklist is made from, as one short code: the guide's words that go in it, the product line, the
    footer, the AI sentence and the tools' own source (the look), so a change to any of them shows."""
    parts = [g["h1"], g["path"], g["lang"], *product_line(site, g), FOOTER, ai_sentence()]
    parts += [str(g["checklist_pages"])] if g.get("checklist_pages") else []          # 17zh
    for s in g["sections"]:
        if s.get("list"):
            parts += [s["h2"], s.get("style", "checklist"), *paper_list(s)]
        if s.get("calculator"):
            parts += [s["h2"], *s["calculator"]["fields"].values()]
    r = g["ritual"]
    parts += [r["h2"], r["intro"], *r["steps"], r["after"]]
    parts += [path.read_text(encoding="utf-8") for path in TOOLS]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]
