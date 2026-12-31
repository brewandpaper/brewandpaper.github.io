"""Tests for prompt 17zj: the Habit Tracker's and the Wedding Planner's cards, the free monthly habit chart and its page,
the links to it, and the savings pages' strip. Standard library only:

    python -m unittest discover -s tests -v

- `Chart` reads the two PDFs as committed; `BothEngines` fills them in with PDFium and pdf.js, through the product
  repo's Python (tools/check_chart_typing.py), where that repo is beside this one.
- `InTheBrowser` measures the strip at 360, 768 and 1,280 px, and goes through the pages with the Tab key alone.
"""

import html
import json
import re
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_chart import EDGE, MM, PAPERS, content_stream, pdf_objects, rect, widgets  # noqa: E402
from test_site import (CHART_PAGE, HABIT_PAGE, HUNDRED_PAGE, ONE_P_PAGE, PAGES, SAVINGS_PAGE, Page,  # noqa: E402
                       build_into, pdf_text_runs)
from tools import habit_words as hw  # noqa: E402

HABIT, WEDDING = "https://brewandpaper.etsy.com/listing/4651084675", "https://brewandpaper.etsy.com/listing/4650887169"
TRACKER = "https://brewandpaper.etsy.com/listing/4611107664"
STUDY = "https://bpspsychub.onlinelibrary.wiley.com/doi/10.1111/bjhp.12504"
STRIPS = (ONE_P_PAGE, CHART_PAGE, HUNDRED_PAGE)
PRODUCT_REPO = ROOT.parent / "brew-and-paper"
# HQ: nothing says or hints that it helps with a health condition, and nothing says it's made for ADHD
NEVER = re.compile(r"\b(adhd|add|autis\w*|neuro\w*|health\w*|wellness|well-?being|medical\w*|medic\w*|symptom\w*|condition\w*|"
                   r"disorder\w*|diagnos\w*|treat\w*|therap\w*|cure\w*|heal\w*|anxi\w*|depress\w*|stress\w*|burnout|addict\w*|"
                   r"executive|dopamine|focus\w*|brain\w*|sleep\w*|weight|clinical\w*|proven)\b", re.I)
JOURNAL = "British Journal of Health Psychology"        # the source's own name: the one place "health" may be


def words_of(edition: str) -> str:
    return "".join(t for _, t in pdf_text_runs((ROOT / hw.path(hw.CHART, edition).lstrip("/")).read_bytes()))


class Target(unittest.TestCase):
    def test_each_target_worked_out_a_second_way(self):
        """HQ's four, then every one against the whole number nearest to the exact share of the month."""
        self.assertEqual({d: hw.target(d) for d in (7, 5, 3, 1)}, {7: 30, 5: 21, 3: 13, 1: 4})
        for month in (28, 29, 30, 31):
            for days in range(1, 8):
                exact = Fraction(month, 7) * days
                nearest = sorted(range(month + 1), key=lambda n: abs(n - exact))[:2]
                self.assertNotEqual(*(abs(n - exact) for n in nearest), "never halfway")
                self.assertEqual(hw.target(days, month), nearest[0], (days, month))


class Chart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {e: (ROOT / hw.path(hw.CHART, e).lstrip("/")).read_bytes() for e in ("uk", "us")}

    def test_one_landscape_page_on_its_own_paper_in_its_own_english(self):
        for edition, paper, lang in (("uk", "A4", "en-GB"), ("us", "Letter", "en-US")):
            pdf = self.files[edition]
            self.assertLess(len(pdf), 300 * 1024)
            self.assertEqual(len(re.findall(rb"/Type /Page\b", pdf)), 1, edition)
            box = [float(n) for n in re.search(rb"/MediaBox \[ ?([\d. ]+)\]", pdf).group(1).split()]
            short, long = PAPERS[paper]
            self.assertAlmostEqual(box[2], long, places=2)
            self.assertAlmostEqual(box[3], short, places=2)
            for part in (f"/Lang ({lang})", "/Title (Monthly Habit Tracker)", "/DisplayDocTitle true"):
                self.assertIn(part.encode(), pdf, edition)
        self.assertIn("Tick each day you do them.", words_of("uk"))
        self.assertIn("Tick the days you did it", words_of("uk"))
        self.assertNotIn("heck off", words_of("uk"))
        self.assertIn("Check off each day you do them.", words_of("us"))
        self.assertIn("Check off the days you did it", words_of("us"))
        self.assertNotRegex(words_of("us"), r"(?i)\btick")

    def test_made_from_the_words_and_tools_as_they_are_now(self):
        for edition, pdf in self.files.items():
            keywords = re.search(rb"/Keywords \((.*?)\)", pdf).group(1).decode()
            self.assertEqual(keywords, f"monthly habit tracker {hw.fingerprint(edition)}",
                             f"{edition}: make the chart again with tools/make_habit_chart.py")

    def test_its_words_ten_rows_of_31_numbered_boxes_and_no_year(self):
        for edition in self.files:
            text = words_of(edition)
            for part in ("Month:", "Name:", "Habit", "Days a", "week", "Total", "What went well, and one small change for next month",
                         "Free from brewandpaper.co.uk.", "brewandpaper.etsy.com"):
                self.assertIn(part, text, edition)
            self.assertEqual(text.count("".join(str(n) for n in range(1, 32))), 10, edition)
            self.assertEqual(re.findall(r"20\d\d", re.sub(r"(12345678910111213\d+)", "", text)), ["2026"],
                             f"{edition}: only the copyright line's year")
            self.assertIn("2026 Brew & Paper", text)

    def test_every_line_and_box_is_a_working_field_in_reading_order(self):
        want = ["month", "name"]
        for h in range(1, 11):
            row = f"habit_{h:02d}"
            want += [row, f"{row}_days", *(f"{row}_day_{d:02d}" for d in range(1, 32)), f"{row}_total"]
        for edition, pdf in self.files.items():
            found = widgets(pdf)
            self.assertEqual([re.search(rb"/T \((.*?)\)", w).group(1).decode() for w in found], [*want, "looking_back"], edition)
            self.assertNotIn(b"/Tabs", pdf)
            for w in found:
                self.assertIn(b"/AP", w)
                self.assertNotIn(b"/Ff 1 ", w, "not read-only")
                self.assertIn(b"/TU", w, "a name for a screen reader")
            ticks = [rect(w) for w in found if b"/FT /Btn" in w]
            self.assertEqual(len(ticks), 310, edition)
            self.assertGreaterEqual(min(min(x1 - x0, y1 - y0) for x0, y0, x1, y1 in ticks), 4 * MM, "big enough to tap")
            boxes = re.findall(r"[\d.]+ [\d.]+ ([\d.]+) ([\d.]+) re\b", content_stream(pdf))
            self.assertEqual(len(boxes), 310, f"{edition}: a drawn box for each, so it prints")
            self.assertGreaterEqual(min(min(float(a), float(b)) for a, b in boxes), 5 * MM - 0.01, "big enough for a pen")

    def test_nothing_near_the_edge_no_links_scripts_or_pictures_and_its_fonts_inside(self):
        for edition, paper in (("uk", "A4"), ("us", "Letter")):
            pdf = self.files[edition]
            height, width = PAPERS[paper]
            drawing = content_stream(pdf)
            points = [(float(x), float(y)) for x, y in re.findall(r"([\d.]+) ([\d.]+) (?:m|l|Tm)\b", drawing)]
            for x, y, w, h in re.findall(r"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re\b", drawing):
                points += [(float(x), float(y)), (float(x) + float(w), float(y) + float(h))]
            for w in widgets(pdf):
                x0, y0, x1, y1 = rect(w)
                points += [(x0, y0), (x1, y1)]
            self.assertGreater(len(points), 900)
            for x, y in points:
                self.assertTrue(EDGE <= x <= width - EDGE and EDGE <= y <= height - EDGE, f"{edition}: {x}, {y}")
            for word in (b"/URI", b"/JavaScript", b"/Link", b"/Subtype /Image", b"/Launch"):
                self.assertNotIn(word, pdf, edition)
            self.assertEqual({f for f, _ in pdf_text_runs(pdf)}, {"Fraunces-9ptBlack", "AtkinsonHyperlegible-Regular",
                                                                  "AtkinsonHyperlegible-Bold", "Arimo-Regular"}, edition)
            self.assertEqual(sum(b"/FontFile2" in o for o in pdf_objects(pdf).values()), 4, edition)

    def test_nothing_on_it_hints_at_a_health_condition(self):
        for edition, pdf in self.files.items():
            self.assertEqual(NEVER.findall(words_of(edition)), [], edition)
            self.assertEqual(NEVER.findall(" ".join(re.findall(r"/(?:Title|Subject|Keywords) \((.*?)\)", pdf.decode("latin-1")))), [])


class BothEngines(unittest.TestCase):
    def test_filled_in_with_pdfium_and_pdf_js(self):
        python = next((p for p in (PRODUCT_REPO / ".venv/Scripts/python.exe", PRODUCT_REPO / ".venv/bin/python") if p.is_file()), None)
        if not python or not (PRODUCT_REPO / "tools/pdfjs/node_modules/pdfjs-dist").is_dir():
            raise unittest.SkipTest("the product repo, with its PDF tools, isn't beside this one, so the chart wasn't filled in")
        run = subprocess.run([str(python), "-B", str(ROOT / "tools/check_chart_typing.py"), "--product", str(PRODUCT_REPO)],
                             capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(run.stdout.count("33 lines and 310 boxes, in PDFium and in pdf.js"), 2, run.stdout)


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.habit = Page(cls.raw[HABIT_PAGE])
        cls.article = re.search(r'<article class="guide chart.*</article>', cls.raw[HABIT_PAGE], re.S).group(0)
        cls.site = build.Site(ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_two_products_as_hq_gave_them(self):
        want = {
            "habit-tracker": ("Habit Tracker", "Habit tracker · spreadsheet", "slate",
                              "Tick the days you did each habit, and your scores and streaks fill themselves in.", "/habit-tracker/", HABIT),
            "wedding-planner": ("Wedding Planner", "Wedding planner · spreadsheet", "green",
                                "Budget, guests, tables and a timeline in one file, with dates worked out from your wedding day.", "", WEDDING)}
        for key, (name, kicker, colour, outcome, guide, listing) in want.items():
            p = self.site.products[key]
            self.assertEqual((p["name"], p["kicker"], p["colour"], p["outcome"], p["guide"], p["format"], p["family"]),
                             (name, kicker, colour, outcome, guide, "Spreadsheet for Excel and Google Sheets", "home-and-family"))
            card = re.search(rf'<article class="card card-{colour}">\n<img src="/assets/img/cards/{key}\.webp".*?</article>',
                             self.raw["index.html"], re.S).group(0)
            self.assertIn(f'<a class="button" href="{listing}" rel="noopener" aria-label="See it on Etsy: {name}">See it on Etsy</a>', card)
        self.assertEqual(json.loads((ROOT / "content/prices.json").read_text(encoding="utf-8"))["products"]["habit-tracker"], "£2.99")

    def test_the_pages_words_in_hqs_order(self):
        raw = self.raw[HABIT_PAGE]
        self.assertIn("<title>Habit Tracker Printable: Free Monthly Chart for 2027</title>", raw)
        self.assertEqual(self.habit.meta("description"), "A free printable habit tracker for any month. Ten habits, 31 boxes, one page. "
                                                         "A4 and US Letter, to type into or print. No sign-up.")
        self.assertEqual(self.habit.headings["h1"], ["A free printable habit tracker, one month to a page"])
        self.assertEqual(self.habit.headings["h2"], ["How to use it", "How do I score a habit that isn't every day?",
                                                     "Doing a savings challenge?", "Want it counted for you?", "Questions and answers",
                                                     "More free charts"])
        self.assertIn("In short: write down up to ten habits, choose how many days a week you're aiming for, and tick the days you did "
                      "them. A free printable chart is below.", self.habit.visible)
        top = re.search(r'</h1>\n<p class="answer in-short">.*?</p>\n<p class="byline">Last reviewed .*?</p>\n<p class="downloads">(.*?)</p>\n'
                        r'<p class="download-note">[^<]+</p>\n(<p class="next-step">.*?</p>)\n', raw, re.S)
        self.assertEqual(re.findall(r'href="([^"]+)" type="application/pdf">([^<]+)<', top.group(1)),
                         [("/assets/charts/monthly-habit-tracker-uk-a4.pdf", "Download the UK chart (A4)"),
                          ("/assets/charts/monthly-habit-tracker-us-letter.pdf", "Download the US chart (US Letter)")])
        self.assertEqual(top.group(2), f'<p class="next-step"><strong>Want it counted for you?</strong> Our <a href="{HABIT}" rel="noopener">'
                         'Habit Tracker</a> is a spreadsheet for Excel and Google Sheets. Tick the days, and your scores and streaks fill '
                         'themselves in. £2.99 on Etsy.</p>')
        for line in ("Pick two or three habits to start with.", "Write how many days a week you're aiming for.", "Tick the day you did it.",
                     "On Sunday, look back for five minutes."):
            self.assertIn(line, self.habit.visible)

    def test_the_table_and_the_three_challenges(self):
        self.assertEqual(re.findall(r'<tr><th scope="row">(\d+)</th><td>(\d+)</td></tr>', self.article),
                         [("7", "30"), ("5", "21"), ("3", "13"), ("1", "4")])
        self.assertIn("The targets are rounded to the nearest whole day.", self.habit.visible)
        box = self.article[self.article.index('id="doing-a-savings-challenge"'):].split("</section>")[0]
        self.assertEqual(re.findall(r'<li><a href="([^"]+)">[^<]+</a>: (\d) days? a week\.</li>', box),
                         [("/1p-savings-challenge/", "7"), ("/100-day-savings-challenge/", "2"), ("/52-week-savings-challenge/", "1")])

    def test_the_questions_and_the_study_credited_to_the_people_who_did_it(self):
        marked = [[q["name"], q["acceptedAnswer"]["text"]] for _, block in self.habit.jsonld for i in json.loads(block)["@graph"]
                  if i["@type"] == "FAQPage" for q in i["mainEntity"]]
        self.assertEqual(marked, self.habit.faq)
        self.assertEqual([q for q, _ in marked], ["How long does it take to form a habit?", "How many habits should I track?",
                                                  "What if I miss a day?", "Is there a spreadsheet version?"])
        first = marked[0][1]
        for part in ("led by University College London", "about 66 days", "18 to 254", "a study by Lally and others",
                     "as given in Keller and others, British Journal of Health Psychology, 2021", "59 days"):
            self.assertIn(part, first)
        self.assertIn(f'<a href="{STUDY}" rel="noopener">Keller and others, {JOURNAL}, 2021</a>', self.article)

    def test_nothing_says_or_hints_that_it_helps_with_a_health_condition(self):
        """The page less its study's journal and the site's own guidance line; its title, description and share picture's
        words; the product's card; and every line elsewhere that leads to the page."""
        text = self.habit.visible.replace(JOURNAL, "").replace(build.GUIDANCE, "")
        self.assertEqual(NEVER.findall(text), [])
        self.assertEqual(NEVER.findall(" ".join(self.habit.meta(m) for m in ("description", "og:title", "og:image:alt"))), [])
        self.assertEqual(NEVER.findall(json.dumps(self.site.products["habit-tracker"])), [])
        for name in ("index.html", SAVINGS_PAGE):
            for line in re.findall(r"<p[^>]*>(?:(?!</p>).)*?/habit-tracker/.*?</p>", self.raw[name]):
                self.assertEqual(NEVER.findall(Page(line).visible), [], name)
        for bad in ("Made for ADHD", "good for your health", "It helps with anxiety", "for people with a condition"):
            self.assertTrue(NEVER.search(bad), "the test would catch it")

    def test_the_links_to_it(self):
        for name in STRIPS:
            more = re.search(r'<section class="related".*?</section>', self.raw[name], re.S).group(0)
            self.assertEqual(more.count('<li><a href="/habit-tracker/">A free printable habit tracker, one month to a page</a></li>'), 1, name)
        guide = re.search(r'<section class="free-charts".*?</section>', self.raw[SAVINGS_PAGE], re.S).group(0)
        self.assertIn('Tick it off as a habit too, with our <a href="/habit-tracker/">free monthly habit tracker</a>.</p>', guide)
        home = self.raw["index.html"]
        self.assertIn('Building a habit instead? Print a <a href="/habit-tracker/">free monthly habit tracker</a>.</p>', home)
        self.assertEqual(len(re.findall(r'<p class="free-line">Free to print: <a href="/habit-tracker/">', home)), 1)
        self.assertIn("<loc>https://brewandpaper.co.uk/habit-tracker/</loc><lastmod>", (self.out / "sitemap.xml").read_text(encoding="utf-8"))
        free = (self.out / "llms.txt").read_text(encoding="utf-8").split("## Free printables")[1].split("## Our files")[0]
        self.assertIn("(https://brewandpaper.co.uk/habit-tracker/): A free printable habit tracker for any month.", free)

    def test_each_changed_page_says_when_it_was_last_updated(self):
        for name in (*STRIPS, HABIT_PAGE, SAVINGS_PAGE):
            self.assertIn("30 December 2026", Page(self.raw[name]).visible, name)
        self.assertGreaterEqual(self.site.pages["home"]["updated"], "2026-12-30")


FOCUS = """(() => { const e = document.activeElement; if (!e || e === document.body) return null;
    const s = getComputedStyle(e); return [[...document.querySelectorAll('*')].indexOf(e),
        s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2 || s.boxShadow !== 'none',
        e.getAttribute('aria-label') || e.textContent.trim()]; })()"""


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the strip wasn't measured")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.browser = Browser(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.tmp.cleanup()

    def test_the_strip_is_one_small_calm_box_at_every_width(self):
        look = """(() => { const all = document.querySelectorAll('.strip'), s = all[0], r = e => e.getBoundingClientRect(),
            img = s.querySelector('img'), a = s.querySelector('.button'), p = s.querySelector('p');
            img.scrollIntoView();
            return img.decode().then(() => ({n: all.length, box: r(s).toJSON(), img: r(img).toJSON(), a: r(a).toJSON(), p: r(p).toJSON(),
                href: a.href, loaded: img.naturalWidth, position: getComputedStyle(s).position, animation: getComputedStyle(s).animationName,
                wide: document.documentElement.scrollWidth, column: r(document.querySelector('.chart h1')).width,
                fixed: [...document.querySelectorAll('body *')].filter(e => ['fixed', 'sticky'].includes(getComputedStyle(e).position)).length})); })()"""
        for name in STRIPS:
            for width, tallest in ((360, 300), (768, 200), (1280, 200)):
                where = f"{name} at {width}"
                self.browser.open("/" + name.removesuffix("index.html"), width=width, height=800, phone=width < 520)
                s = self.browser.js(look)
                self.assertEqual((s["n"], s["href"], s["position"], s["animation"], s["fixed"]), (1, TRACKER, "static", "none", 0), where)
                self.assertEqual(s["wide"], width, where)
                self.assertEqual(round(s["box"]["width"]), round(s["column"]), f"{where}: the column's width")
                self.assertLess(s["box"]["height"], tallest, f"{where}: small")
                self.assertGreater(s["loaded"], 0, where)
                self.assertLessEqual(s["img"]["width"], 136, f"{where}: a small picture")
                self.assertGreaterEqual(s["a"]["height"], 44, where)
                for part in ("img", "p", "a"):
                    self.assertGreaterEqual(s[part]["left"], s["box"]["left"], where)
                    self.assertLessEqual(s[part]["right"], s["box"]["right"], where)
                    self.assertLessEqual(s[part]["bottom"], s["box"]["bottom"], where)
                self.assertLessEqual(s["img"]["right"], s["p"]["left"], f"{where}: beside the words")
                self.assertLessEqual(s["p"]["bottom"], s["a"]["top"], f"{where}: the button is under the words")

    def test_the_strip_pushes_neither_the_buttons_nor_the_calculator_down_a_phone(self):
        """Where each one starts, with the strip and with it taken off the page."""
        starts = "[...document.querySelectorAll('.downloads, .download-note, .calculator')].map(e => e.getBoundingClientRect().top + scrollY)"
        for name in STRIPS:
            self.browser.open("/" + name.removesuffix("index.html"), width=360, height=740, phone=True)
            before = self.browser.js(starts)
            self.assertEqual(len(before), 2 if name == HUNDRED_PAGE else 3, name)
            below = self.browser.js("document.querySelector('.strip').getBoundingClientRect().top + scrollY")
            self.assertGreater(below, max(before), name)
            self.browser.js("document.querySelector('.strip').remove()")
            self.assertEqual(self.browser.js(starts), before, name)

    def test_the_new_page_and_the_strip_with_the_keyboard_alone(self):
        """Tab reaches every link and button in the page's order, each with a ring round it, and none is a trap."""
        for name, width in ((HABIT_PAGE, 1280), (HABIT_PAGE, 360), (HUNDRED_PAGE, 360)):
            self.browser.open("/" + name.removesuffix("index.html"), width=width, height=800, phone=width < 520)
            want = self.browser.js("""(() => { const all = [...document.querySelectorAll('*')];
                return [...document.querySelectorAll('a[href], button, input, select, summary')].map(e => all.indexOf(e)); })()""")
            seen, unmarked = [], []
            for _ in want:
                for kind in ("rawKeyDown", "keyUp"):
                    self.browser.ws.call("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab", windowsVirtualKeyCode=9)
                at = self.browser.js(FOCUS)
                self.assertIsNotNone(at, f"{name}: Tab left the page after {len(seen)}")
                seen.append(at[0])
                if not at[1]:
                    unmarked.append(at[2])
            self.assertEqual(seen, want, name)
            self.assertEqual(unmarked, [], f"{name} at {width}")

    def test_nothing_is_cut_off_and_nothing_scrolls_sideways(self):
        for width in (320, 360, 768, 1280):
            self.browser.open("/habit-tracker/", width=width, height=800, phone=width < 520)
            wide, out = self.browser.js("""[document.documentElement.scrollWidth, [...document.querySelectorAll('article *')].filter(
                e => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth + 0.5).map(e => e.outerHTML.slice(0, 80))]""")
            self.assertEqual((wide, out), (width, []), width)


if __name__ == "__main__":
    unittest.main()
