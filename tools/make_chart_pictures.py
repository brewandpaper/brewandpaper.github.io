"""The picture of each free chart on its own page (prompt 17zk): the whole blank UK chart, drawn from the PDF itself, so
it can never differ from the download.

    python tools/make_chart_pictures.py            makes them again
    python tools/make_chart_pictures.py --check    draws them again and compares: an error if one doesn't match its PDF

It needs Pillow and pypdfium2 (the product repo's Python has them); the site build itself (build.py) uses only the
standard library. Run it after tools/make_chart.py or tools/make_habit_chart.py. It reads each page's `picture` (its
file's name and its words) and `chart` from content/pages/, and writes assets/img/charts/<file>.webp, -2x.webp and
-3x.webp: an upright chart up to 26rem wide, a sideways one as wide as the page's words.

Lossless, in the charts' own inks and the steps between each and white: a chart is thin lines and small print, which
that keeps sharp, in the right colours and in fewer bytes than a photo's settings. It's a tool of its own, and not part of make_chart.py, because that file's source is in every chart's
fingerprint: changing it means making all the PDFs again.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from tools import chart_words, habit_words  # noqa: E402

OUT = ROOT / "assets" / "img" / "charts"
UPRIGHT, SIDEWAYS = 416, 544            # 26rem, and the 34rem of the page's words (--words in assets/site.css)
SCALES = (1, 2, 3)
# the charts' inks (tools/make_checklists.py: Ink, the muted text, Slate Blue and the thin lines), and how many steps from
# white each has, for its smooth edges
INKS, STEPS = ("22303A", "4F5B63", "4A6B8A", "B9AE9C"), 6


def pages() -> list[tuple[str, Path]]:
    """Each chart page's picture: its file's name and the UK PDF it shows."""
    found = []
    for path in sorted((ROOT / "content" / "pages").glob("*.json")):
        page = json.loads(path.read_text(encoding="utf-8"))
        if page.get("picture"):
            words = habit_words if page["chart"] == habit_words.CHART else chart_words
            found.append((page["picture"]["file"], ROOT / words.path(page["chart"], "uk").lstrip("/")))
    return found


def palette():
    """White, then each ink's steps up to itself."""
    from PIL import Image

    colours = [(255, 255, 255)] + [tuple(round(255 - (255 - v) * step / STEPS) for v in bytes.fromhex(ink))
                                   for ink in INKS for step in range(1, STEPS + 1)]
    picture = Image.new("P", (1, 1))
    picture.putpalette([v for c in colours for v in c] + [255] * (768 - 3 * len(colours)))
    return picture


def draw(pdf: Path) -> dict[int, object]:
    """The PDF's page at each scale, blank: its lines and boxes are drawn on the page, so its fields aren't needed."""
    import pypdfium2
    from PIL import Image

    page = pypdfium2.PdfDocument(str(pdf))[0]
    width = SIDEWAYS if page.get_width() > page.get_height() else UPRIGHT
    height = round(width * page.get_height() / page.get_width())
    big = page.render(scale=4 * width / page.get_width(), may_draw_forms=False).to_pil().convert("RGB")
    inks = palette()
    return {k: big.resize((k * width, k * height), Image.LANCZOS).quantize(palette=inks, dither=Image.Dither.NONE)
            .convert("RGB") for k in SCALES}


def main() -> None:
    from PIL import Image

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="compare the pictures with their PDFs and write nothing")
    args = parser.parse_args()
    wrong = []
    for name, pdf in pages():
        for k, picture in draw(pdf).items():
            target = OUT / f"{name}{'' if k == 1 else f'-{k}x'}.webp"
            if args.check:
                same = target.is_file()
                if same:
                    with Image.open(target) as saved:
                        same = saved.size == picture.size and saved.convert("RGB").tobytes() == picture.tobytes()
                print(f"{target.name}: {'matches' if same else 'DOES NOT MATCH'} {pdf.name}")
                wrong += [] if same else [target.name]
            else:
                picture.save(target, lossless=True, quality=50, method=3)
                print(f"{target.name}: {picture.width} x {picture.height}, {target.stat().st_size:,} bytes")
    if wrong:
        raise SystemExit(f"make them again with tools/make_chart_pictures.py: {', '.join(wrong)}")


if __name__ == "__main__":
    main()
