"""Make the site's fonts from the brand's font files (prompt 17e): run once, and again only if the brand's fonts change.
It needs fontTools and brotli (pip install fonttools brotli); the site build itself (build.py) uses only the standard
library.

    python tools/prepare_fonts.py --brand "<brew-and-paper>/brand"

Writes into assets/fonts/, which the site serves from its own address (nothing is fetched from anyone else):
- fraunces-600.woff2: Fraunces for headings, cut from the variable font the way the products' PDFs cut it (weight 600,
  optical size 36, no softness, no wonk);
- atkinson-hyperlegible-400.woff2 and atkinson-hyperlegible-700.woff2: Atkinson Hyperlegible Regular and Bold for
  everything else;
- arimo-digits-400.woff2 and arimo-digits-700.woff2 (17n): the figures 0 to 9 only, from Arimo at weights 400 and
  700, so the site's figures have a plain zero (Atkinson Hyperlegible's is slashed). The stylesheet adds them to the
  Atkinson Hyperlegible family for U+0030 to U+0039 only, scaled by DIGITS_SIZE_ADJUST so they stand as tall as
  Atkinson Hyperlegible's own figures;
- OFL-Fraunces.txt, OFL-AtkinsonHyperlegible.txt and OFL-Arimo.txt: each font's licence, the SIL Open Font License
  1.1, which allows a font to be cut down, changed in format and served from a website as long as its copyright notice
  and the licence go with it. None of the three reserves its name. The notices are also kept inside each font file.

Each font keeps only the Latin letters, figures and marks the site can show (LATIN below, the set Google Fonts calls
"latin"), and no hinting, so the three files together weigh about as much as three card pictures.

It also writes tools/fonts.json: each font file's size, its SHA-256 and the characters it holds. The tests read it to
check that the fonts in assets/fonts/ are the ones this made, and that every character the site shows is in them.
"""

import argparse
import hashlib
import json
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "assets" / "fonts"
MANIFEST = ROOT / "tools" / "fonts.json"
# Basic Latin and Latin-1, the few extra letters and accents English borrows, the general punctuation block (curly
# quotes, dashes, the ellipsis, the single guillemet of a breadcrumb), the euro, the trade mark sign, two arrows and
# the minus sign
LATIN = ([*range(0x0000, 0x0100), 0x0131, 0x0152, 0x0153, 0x02BB, 0x02BC, 0x02C6, 0x02DA, 0x02DC, 0x0304, 0x0308, 0x0329,
          *range(0x2000, 0x2070), 0x20AC, 0x2122, 0x2191, 0x2193, 0x2212, 0x2215, 0xFEFF, 0xFFFD])
DIGITS = list(range(0x30, 0x3A))       # 17n: 0 to 9, and nothing else
HEADING = {"wght": 600, "opsz": 36, "SOFT": 0, "WONK": 0}
FILES = (("Fraunces-Variable.ttf", "fraunces-600.woff2", HEADING, LATIN),
         ("AtkinsonHyperlegible-Regular.ttf", "atkinson-hyperlegible-400.woff2", None, LATIN),
         ("AtkinsonHyperlegible-Bold.ttf", "atkinson-hyperlegible-700.woff2", None, LATIN),
         ("Arimo-Variable.ttf", "arimo-digits-400.woff2", {"wght": 400}, DIGITS),
         ("Arimo-Variable.ttf", "arimo-digits-700.woff2", {"wght": 700}, DIGITS))
LICENCES = (("Fraunces-OFL.txt", "OFL-Fraunces.txt"), ("AtkinsonHyperlegible-OFL.txt", "OFL-AtkinsonHyperlegible.txt"),
            ("Arimo-OFL.txt", "OFL-Arimo.txt"))
# 17n: Arimo's figures stand 0.688 em tall and Atkinson Hyperlegible's 0.668 em, each as tall as its capitals, so
# Arimo's are drawn at 97.1% to match (the stylesheet's size-adjust, and the checklist PDFs' digit fonts). At that size
# Arimo 400's strokes are as thick as Atkinson Hyperlegible Regular's; Arimo's heaviest, 700, is a little lighter than
# Atkinson Hyperlegible Bold
DIGITS_SIZE_ADJUST = 0.971


def cut(source: Path, target: Path, instance: dict | None, unicodes: list[int]) -> int:
    font = TTFont(source)
    if instance:
        font = instancer.instantiateVariableFont(font, instance)
    options = Options()
    options.hinting = False
    options.desubroutinize = True
    options.name_IDs = ["*"]           # the copyright notice and the licence stay in the file
    options.name_languages = [0x409]
    options.notdef_outline = True
    options.flavor = "woff2"
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    font.flavor = "woff2"
    font.recalcTimestamp = False       # keep the brand file's own date, so making the fonts again gives the same bytes
    font.save(target)
    return target.stat().st_size


def ranges(codes: list[int]) -> list[list[int]]:
    """Sorted code points as [first, last] runs."""
    out: list[list[int]] = []
    for code in sorted(codes):
        if out and code == out[-1][1] + 1:
            out[-1][1] = code
        else:
            out.append([code, code])
    return out


def size_adjust(fonts: Path) -> float:
    """How much smaller Arimo's figures must be drawn to stand as tall as Atkinson Hyperlegible's, to 0.1%."""
    def height(font: TTFont) -> float:
        return font["OS/2"].sCapHeight / font["head"].unitsPerEm
    return round(height(TTFont(fonts / "AtkinsonHyperlegible-Regular.ttf")) / height(TTFont(fonts / "Arimo-Variable.ttf")), 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    fonts = args.brand / "fonts"
    FONTS.mkdir(parents=True, exist_ok=True)
    made = {}
    if size_adjust(fonts) != DIGITS_SIZE_ADJUST:
        raise SystemExit(f"Arimo's figures now want {size_adjust(fonts):.1%}, not {DIGITS_SIZE_ADJUST:.1%}: change "
                         "DIGITS_SIZE_ADJUST and the stylesheet's size-adjust together")
    for source, target, instance, unicodes in FILES:
        size = cut(fonts / source, FONTS / target, instance, unicodes)
        print(f"{target}: {size:,} bytes")
        made[target] = {"from": source, "bytes": size,
                        "sha256": hashlib.sha256((FONTS / target).read_bytes()).hexdigest(),
                        "characters": ranges(list(TTFont(FONTS / target).getBestCmap()))}
        if unicodes is DIGITS:
            made[target]["size_adjust"] = f"{DIGITS_SIZE_ADJUST:.1%}"
    for source, target in LICENCES:
        text = (fonts / source).read_text(encoding="utf-8")
        (FONTS / target).write_text(text, encoding="utf-8", newline="\n")
    lines = ",\n".join(f"  {json.dumps(name)}: {json.dumps(entry)}" for name, entry in made.items())
    MANIFEST.write_text("{\n" + lines + "\n}\n", encoding="utf-8", newline="\n")
    print("fonts written")


if __name__ == "__main__":
    main()
