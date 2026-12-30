"""Fill in the free habit chart as a reader would, in two PDF engines (prompt 17zj): PDFium, which Chrome and Edge use,
and pdf.js, which Firefox uses.

    python tools/check_chart_typing.py --product "<brew-and-paper>"

It uses the product repo's typing helpers (src/common/pdf_typing.py and pdf_js.py) and only reads that repo: run it with
that repo's Python, which has pypdfium2 and pypdf. Every line is typed in and every box ticked, in both editions; then
each file is read back, and each line's words as they're drawn. It ends with an error if anything is missing.
tests/test_habit_17zj.py runs it where the product repo is beside this one.
"""

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from tools import habit_words as hw  # noqa: E402

HABITS = ["Walk for twenty minutes", "Read ten pages", "No-spend day", "Drink a glass of water", "Tidy for ten minutes",
          "Phone someone I love", "Move 1p to savings", "Cook from the cupboard", "In bed by half past ten", "Stretch"]


def entries() -> tuple[dict[str, str], list[str]]:
    """What goes on each line, and every tick box."""
    lines = {"month": "September 2027", "name": "Alex and Sam Fairweather",
             "looking_back": "Walking after lunch went well. Next month, one fewer habit and an earlier night."}
    for n, habit in enumerate(HABITS, 1):
        lines |= {f"habit_{n:02d}": habit, f"habit_{n:02d}_days": str(1 + n % 7), f"habit_{n:02d}_total": str(31 - n)}
    return lines, [f"habit_{h:02d}_day_{d:02d}" for h in range(1, hw.HABITS + 1) for d in range(1, hw.DAYS + 1)]


def problems(saved: Path, lines: dict[str, str], ticks: list[str]) -> list[str]:
    """What a filled copy doesn't hold."""
    from pypdf import PdfReader
    fields = PdfReader(str(saved)).get_fields()
    out = [f"{name} holds {fields[name].get('/V')!r}" for name, text in lines.items() if fields[name].get("/V") != text]
    return out + [f"{name} isn't ticked" for name in ticks if fields[name].get("/V") in (None, "/Off", "")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--product", required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(1, str(args.product))
    from src.common import pdf_js, pdf_typing

    lines, ticks = entries()
    wrong = []
    for edition in hw.EDITIONS:
        chart = ROOT / hw.path(hw.CHART, edition).lstrip("/")
        with tempfile.TemporaryDirectory() as tmp:
            chrome, firefox = Path(tmp) / "pdfium.pdf", Path(tmp) / "pdfjs.pdf"
            places = pdf_typing.type_fields(chart, lines, chrome, ticked=ticks, keyed=True)
            wrong += [f"{edition}, PDFium: {p}" for p in problems(chrome, lines, ticks)]
            for name, text in lines.items():
                drawn = " ".join(pdf_typing.rendered_text(chrome, *places[name]).split())
                if drawn != text:
                    wrong.append(f"{edition}, PDFium: {name} shows {drawn!r}")
            result = pdf_js.fill(chart, lines | {name: True for name in ticks}, firefox)
            wrong += [f"{edition}, pdf.js: {p}" for p in problems(firefox, lines, ticks)]
            for name, text in lines.items():
                if pdf_js.shown_text(result, name) != text or pdf_js.past_edge(result[name]["boxes"][0]):
                    wrong.append(f"{edition}, pdf.js: {name} shows {pdf_js.shown_text(result, name)!r}")
        print(f"{chart.name}: {len(lines)} lines and {len(ticks)} boxes, in PDFium and in pdf.js {pdf_js.version()}")
    if wrong:
        raise SystemExit("\n".join(wrong))


if __name__ == "__main__":
    main()
