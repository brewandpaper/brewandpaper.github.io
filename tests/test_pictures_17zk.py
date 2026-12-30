"""Tests for prompt 17zk: each free chart's picture on its own page, large pictures in Google's results, and the Habit
Tracker's own words for the link on its card. Standard library only:

    python -m unittest discover -s tests -v

- `Pictures` draws each picture again from its PDF and compares, through the product repo's Python
  (tools/make_chart_pictures.py --check), where that repo is beside this one.
- `InTheBrowser` measures the pages at 360, 768 and 1,280 px.
"""

import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import CHART_PAGE, HABIT_PAGE, HUNDRED_PAGE, ONE_P_PAGE, PAGES, Page, build_into  # noqa: E402

PRODUCT_REPO = ROOT.parent / "brew-and-paper"
FOLDER = "/assets/img/charts"
# each page's picture: its file, the PDF it shows and opens, and its size at one time
WANT = {HABIT_PAGE: ("free-monthly-habit-tracker-printable", "monthly-habit-tracker-uk-a4.pdf", (544, 385)),
        ONE_P_PAGE: ("free-1p-savings-challenge-chart-2027", "1p-savings-challenge-2027-uk-a4.pdf", (416, 588)),
        CHART_PAGE: ("free-52-week-savings-challenge-chart-2027", "52-week-savings-challenge-2027-uk-a4.pdf", (416, 588)),
        HUNDRED_PAGE: ("free-100-savings-challenge-chart", "100-savings-challenge-uk-a4.pdf", (416, 588))}
PICTURE = re.compile(r'<p class="chart-picture[^"]*">.*?</p>')


class Pictures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.site = build.Site(ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_each_picture_matches_its_pdf(self):
        python = next((p for p in (PRODUCT_REPO / ".venv/Scripts/python.exe", PRODUCT_REPO / ".venv/bin/python") if p.is_file()), None)
        if not python:
            raise unittest.SkipTest("the product repo, with its PDF tools, isn't beside this one, so the pictures weren't compared")
        run = subprocess.run([str(python), "-B", str(ROOT / "tools/make_chart_pictures.py"), "--check"],
                             capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for file, pdf, _ in WANT.values():
            for scale in ("", "-2x", "-3x"):
                self.assertIn(f"{file}{scale}.webp: matches {pdf}\n", run.stdout)

    def test_one_picture_on_its_own_page_that_opens_the_uk_pdf_and_says_so(self):
        for name, raw in self.raw.items():
            found = PICTURE.findall(raw)
            self.assertEqual(len(found), 1 if name in WANT else 0, name)
            for page, (file, pdf, (width, height)) in WANT.items():
                if page != name:
                    self.assertNotIn(file, raw, f"{page}'s picture on {name}")
                    continue
                img = re.search(r"<img [^>]+>", found[0]).group(0)
                link = re.search(r"<a [^>]+>", found[0]).group(0)
                alt = html.unescape(re.search(r' alt="([^"]+)"', img).group(1))
                self.assertIn(f'href="/assets/charts/{pdf}" type="application/pdf"', link)
                first = re.search(r'<p class="downloads"><a [^>]*href="([^"]+)"', raw).group(1)
                self.assertEqual(first, f"/assets/charts/{pdf}", "as the first button")
                self.assertEqual(html.unescape(re.search(r'aria-label="([^"]+)"', link).group(1)), f"{alt} Open the UK chart (PDF).")
                self.assertRegex(alt, r"^The free [^.]+\.$", "one sentence")
                self.assertIn(f'width="{width}" height="{height}" loading="lazy"', img)
                self.assertIn(f'srcset="{FOLDER}/{file}.webp {width}w, {FOLDER}/{file}-2x.webp {2 * width}w, '
                              f'{FOLDER}/{file}-3x.webp {3 * width}w"', img)
                for k, scale in enumerate(("", "-2x", "-3x"), 1):
                    self.assertEqual(build.image_size(self.out / f"{FOLDER.lstrip('/')}/{file}{scale}.webp"), (k * width, k * height), file)

    def test_a_file_names_2027_only_if_its_chart_does(self):
        for file, pdf, _ in WANT.values():
            self.assertEqual("2027" in file, "2027" in pdf, file)

    def test_just_before_the_lines_about_the_chart(self):
        for name in WANT:
            c = self.site.pages[name.removesuffix("/index.html")]
            about = f"<p>{self.site.inline(c['about_chart'][0])}</p>"
            self.assertIn(PICTURE.search(self.raw[name]).group(0) + "\n" + about, self.raw[name], name)
        for name in (ONE_P_PAGE, CHART_PAGE):         # the calculator is still straight after the buttons
            self.assertRegex(self.raw[name], r'<p class="download-note">[^<]*</p>\n<section class="calculator"', name)
        self.assertRegex(self.raw[HABIT_PAGE], r'<p class="next-step"><strong>Want it counted for you\?</strong>[^\n]*</p>\n<p class="chart-picture sideways">')

    def test_the_picture_is_in_its_pages_structured_data_beside_the_share_picture(self):
        for name, (file, _, _) in WANT.items():
            article = next(i for _, block in Page(self.raw[name]).jsonld for i in json.loads(block)["@graph"] if i["@type"] == "Article")
            share = self.site.pages[name.removesuffix("/index.html")]["share"]["picture"]
            self.assertEqual(article["image"], [f"https://brewandpaper.co.uk{share}", f"https://brewandpaper.co.uk{FOLDER}/{file}-3x.webp"])

    def test_google_may_show_large_pictures_from_every_page(self):
        for name, raw in self.raw.items():
            self.assertEqual(re.findall(r'<meta name="robots" content="([^"]+)">', raw.split("</head>")[0]),
                             ["max-image-preview:large"] + (["noindex"] if name == "404.html" else []), name)

    def test_only_the_habit_trackers_card_has_words_of_its_own(self):
        link = '<a href="/habit-tracker/" aria-label="Get the free chart: Habit Tracker">Get the free chart</a>'
        home = self.raw["index.html"]
        self.assertEqual(home.count(link), 1)
        self.assertEqual("".join(self.raw.values()).count("Get the free chart: "), 1)
        self.assertNotIn("Read the guide: Habit Tracker", "".join(self.raw.values()))
        self.assertEqual([k for k, p in self.site.products.items() if p.get("guide_words")], ["habit-tracker"])
        others = [p for k, p in self.site.products.items() if p["guide"] and k != "habit-tracker"]
        self.assertEqual(len(re.findall(r'aria-label="Read the guide: [^"]+">Read the guide</a>', home)), len(others))


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the pictures weren't measured")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def test_it_moves_neither_the_buttons_nor_the_calculator_and_nothing_moves_as_it_loads(self):
        starts = "[...document.querySelectorAll('.downloads, .calculator, .next-step')].map(e => e.getBoundingClientRect().top + scrollY)"
        measure = """(() => { const p = document.querySelector('.chart-picture'), i = p.querySelector('img'), r = i.getBoundingClientRect(),
            s = getComputedStyle(i);
            return {top: r.top + scrollY, left: r.left, width: r.width, height: r.height, border: s.borderTopWidth, page: document.body.scrollHeight,
                wide: document.documentElement.scrollWidth, loaded: i.naturalWidth, src: i.currentSrc,
                column: document.querySelector('.chart h1').getBoundingClientRect().width}; })()"""
        for name, (file, _, (one, _)) in WANT.items():
            for width in (360, 768, 1280):
                where = f"{name} at {width}"
                self.browser.open("/" + name.removesuffix("index.html"), width=width, height=740, phone=width < 520)
                with_it, before = self.browser.js(starts), self.browser.js(measure)
                if width == 360:
                    self.assertGreater(before["top"], 740, f"{where}: below a phone's first screen")
                self.assertGreater(before["top"], max(with_it), where)
                self.browser.js("""(() => { const i = document.querySelector('.chart-picture img'); i.scrollIntoView();
                    return i.decode().then(() => true); })()""")
                after = self.browser.js(measure)
                self.assertGreater(after["loaded"], 0, where)
                self.assertIn(file, after["src"], where)
                for key in ("top", "width", "height", "page"):
                    self.assertAlmostEqual(before[key], after[key], delta=0.6, msg=f"{where}: its {key} as it loads")
                self.assertEqual((after["border"], after["wide"]), ("1px", width), where)
                self.assertAlmostEqual(after["width"], after["column"] if one == 544 else min(416, after["column"]), delta=0.6, msg=where)
                self.browser.js("document.querySelector('.chart-picture').remove()")
                self.assertEqual(self.browser.js(starts), with_it, f"{where}: the same with no picture")

    def test_each_screen_gets_a_sharp_file(self):
        # a phone at 3x needs 984 px: more than an upright chart's 2x file (832), less than the sideways one's (1,088)
        for width, scale, suffix in ((360, 3, "-3x"), (1280, 1, ""), (1280, 2, "-2x")):
            with Browser(self.out) as browser:           # a new one: a browser reuses a bigger picture it already has
                for name, (file, _, _) in WANT.items():
                    browser.open("/" + name.removesuffix("index.html"), width=width, height=740, scale=scale, phone=width < 520)
                    browser.read_to_the_bottom()
                    asked = [p for p in browser.fetched() if file in p]
                    want = "-2x" if (name, scale) == (HABIT_PAGE, 3) else suffix
                    self.assertEqual(asked, [f"{FOLDER}/{file}{want}.webp"], f"{name} at {width}, {scale}x")

    def test_it_doesnt_print(self):
        for name in WANT:
            self.browser.open("/" + name.removesuffix("index.html"), width=794, height=1123, print_media=True)
            self.assertEqual(self.browser.js("document.querySelector('.chart-picture').getClientRects().length"), 0, name)


if __name__ == "__main__":
    unittest.main()
