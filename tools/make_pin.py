"""Pin 2b (prompt 17x): the State Pension guide's Pinterest pin, 1000 x 1500, drawn in the site's own fonts by the
headless browser the site's tests use (tests/browser.py), with the standard library only.

    python tools/make_pin.py --out "<a folder for the picture>"

17v's pin was held by HQ: its words were too small to read on a phone, and its line didn't say who it's for. This one:
- the headline's capital letters at least 90 px tall, and every other line's type at least 40 px;
- the line starts "Over State Pension age:", so it isn't read as being for everyone;
- every figure on it is on the live /state-pension-tax-2027/ page: the tool reads the guide's own words and stops if
  one isn't (cut words to make it fit, never the type size).

It writes pin-2b_over-state-pension-age_1000x1500.png and prints each line's type size and capital height.
"""

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from browser import Browser  # noqa: E402

GUIDE = ROOT / "content" / "guides" / "state-pension-tax-2027.json"
NAME = "pin-2b_over-state-pension-age_1000x1500.png"
HEADLINE = "£13,036.40"
LINE = "Over State Pension age: total income up to this? You'll usually pay no income tax in 2027 to 2028."
BOX_HEADING = "How the Pension Tax Allowance works"
BULLETS = ["£12,570 or less: no income tax anyway.",
           "Up to £13,036.40: usually no tax.",
           "£13,037 to £13,319: a little tax.",
           "£13,319 or more: tax as normal."]
BOX_LEAD = "Your total income in 2027 to 2028:"
SITE = "brewandpaper.co.uk · free guide"
HEADLINE_CAP = 90          # px, the least
OTHER_SIZE = 40            # px, the least type size of every other line

PAGE = """<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><title>Pin 2b</title>
<style>
@font-face { font-family: "Fraunces"; src: url("fonts/fraunces-600.woff2") format("woff2"); font-weight: 600; }
@font-face { font-family: "Atkinson"; src: url("fonts/atkinson-hyperlegible-400.woff2") format("woff2"); font-weight: 400; }
@font-face { font-family: "Atkinson"; src: url("fonts/atkinson-hyperlegible-700.woff2") format("woff2"); font-weight: 700; }
@font-face { font-family: "Atkinson"; src: url("fonts/arimo-digits-400.woff2") format("woff2"); font-weight: 400;
  unicode-range: U+0030-0039; size-adjust: 97.1%; }
@font-face { font-family: "Atkinson"; src: url("fonts/arimo-digits-700.woff2") format("woff2"); font-weight: 700;
  unicode-range: U+0030-0039; size-adjust: 97.1%; }
* { box-sizing: border-box; margin: 0; }
html, body { width: 1000px; height: 1500px; overflow: hidden; }
body { background: #F6F1E7; color: #22303A; font-family: "Atkinson", sans-serif; display: flex; flex-direction: column; }
.band { background: #2F5D50; color: #FFFFFF; text-align: center; padding: 70px 60px 64px; }
.headline { font-family: "Fraunces", serif; font-weight: 600; font-size: 136px; line-height: 1.05; letter-spacing: -1px; }
.line { font-size: 46px; line-height: 1.3; margin-top: 30px; text-wrap: balance; }
.line strong { font-weight: 700; }
.box { margin: 52px 56px 0; padding: 40px 44px 44px; background: #FFFFFF; border: 2px solid #DCD3C3;
  border-radius: 24px; }
.box h2 { font-family: "Fraunces", serif; font-weight: 600; font-size: 50px; line-height: 1.15; color: #2F5D50;
  text-wrap: balance; }
.lead { font-size: 40px; line-height: 1.3; margin-top: 22px; }
ul { list-style: none; padding: 0; margin-top: 14px; }
li { font-size: 42px; line-height: 1.3; padding: 12px 0 12px 44px; position: relative; border-top: 2px solid #EFE8DB; }
li:first-child { border-top: 0; }
li::before { content: ""; position: absolute; left: 4px; top: 32px; width: 16px; height: 16px; border-radius: 50%;
  background: #B07A45; }
li strong { font-weight: 700; }
.foot { margin-top: auto; padding: 0 0 56px; text-align: center; }
.pill { display: inline-block; background: #2F5D50; color: #FFFFFF; font-weight: 700; font-size: 44px;
  padding: 18px 44px 20px; border-radius: 999px; }
.logo { display: block; height: 78px; margin: 26px auto 0; }
</style></head>
<body>
<div class="band"><p class="headline">$HEADLINE</p><p class="line">$LINE</p></div>
<div class="box"><h2>$BOX_HEADING</h2><p class="lead">$BOX_LEAD</p><ul>$BULLETS</ul></div>
<div class="foot"><p class="pill">$SITE</p><img class="logo" src="logo.svg" alt="Brew &amp; Paper"></div>
</body></html>
"""


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def check_figures() -> None:
    """Every figure on the pin is in the guide's own words."""
    guide = GUIDE.read_text(encoding="utf-8")
    words = " ".join([HEADLINE, LINE, BOX_HEADING, BOX_LEAD, *BULLETS])
    for figure in re.findall(r"£?\d[\d,.]*\d|\d", words):
        if figure not in guide:
            raise SystemExit(f"{figure} isn't on /state-pension-tax-2027/: cut it")


def bullet(text: str) -> str:
    figure, _, rest = text.partition(":")
    return f"<li><strong>{esc(figure)}:</strong>{esc(rest)}</li>"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    check_figures()
    line = LINE.replace("Over State Pension age:", "<strong>Over State Pension age:</strong>", 1)
    page = (PAGE.replace("$HEADLINE", esc(HEADLINE)).replace("$LINE", line.replace("'", "’"))
            .replace("$BOX_HEADING", esc(BOX_HEADING)).replace("$BOX_LEAD", esc(BOX_LEAD))
            .replace("$BULLETS", "".join(bullet(b) for b in BULLETS)).replace("$SITE", esc(SITE)))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copytree(ROOT / "assets" / "fonts", folder / "fonts")
        shutil.copyfile(ROOT / "assets" / "logo.svg", folder / "logo.svg")
        (folder / "pin.html").write_text(page, encoding="utf-8")
        with Browser(folder) as b:
            b.open("/pin.html", width=1000, height=1500)
            b.js("document.fonts.ready.then(() => true)")
            sizes = b.js("""(() => {
                const c = document.createElement('canvas').getContext('2d');
                const cap = e => { const s = getComputedStyle(e); c.font = s.fontWeight + ' ' + s.fontSize + ' ' +
                    s.fontFamily; return c.measureText('H').actualBoundingBoxAscent; };
                const all = [...document.querySelectorAll('.headline, .line, h2, .lead, li, .pill')];
                return {lines: all.map(e => [e.className || e.tagName, parseFloat(getComputedStyle(e).fontSize),
                                             Math.round(cap(e))]),
                        bottom: Math.round(document.querySelector('.logo').getBoundingClientRect().bottom),
                        box: Math.round(document.querySelector('.box').getBoundingClientRect().bottom),
                        foot: Math.round(document.querySelector('.foot').getBoundingClientRect().top)};
            })()""")
            for kind, size, cap in sizes["lines"]:
                print(f"{kind:<10} type {size:g} px, capitals {cap} px")
            headline_cap = sizes["lines"][0][2]
            if headline_cap < HEADLINE_CAP:
                raise SystemExit(f"the headline's capitals are {headline_cap} px, under {HEADLINE_CAP}")
            if min(size for _, size, _ in sizes["lines"][1:]) < OTHER_SIZE:
                raise SystemExit(f"a line is under {OTHER_SIZE} px")
            if sizes["box"] > sizes["foot"] or sizes["bottom"] > 1500:
                raise SystemExit(f"it doesn't fit: {sizes}")
            args.out.mkdir(parents=True, exist_ok=True)
            b.screenshot(args.out / NAME)
    print(f"{NAME} written to {args.out}")


if __name__ == "__main__":
    main()
