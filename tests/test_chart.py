"""Tests for the free 52-week savings chart for 2027 and its page (prompt 17q). Standard library only, like the site's
other tests:

    python -m unittest discover -s tests -v

The PDFs are made by tools/make_chart.py (it needs reportlab), so these tests read the files in assets/charts/ as
committed, and fail if their words or the tool changed after they were made (the fingerprint in their keywords).
"""

import re
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
from tools import chart_words as cw  # noqa: E402
from test_site import CHART_PAGE, CLAIMS, SAVINGS_PAGE, Page, build_into, pdf_text_runs  # noqa: E402

MM = 72 / 25.4
PAPERS = {"A4": (595.2756, 841.8898), "Letter": (612, 792)}
EDGE = 10 * MM                       # nothing nearer the paper's edge than this, so it prints whole at 100%
HQ = {   # 17q's words, as HQ gave them
    "title": "52-Week Savings Challenge 2027: Free Printable Chart",
    "h1": "The 52-week savings challenge for 2027, with a free printable chart",
    "description": "A free one-page 52-week savings chart for 2027. Save £1 in week 1 and £52 in week 52, and you'll "
                   "have £1,378. Print it and start this week. No sign-up.",
    "uk": "Download the UK chart (A4, £)",
    "us": "Download the US chart (US Letter, $)",
    "note": "No sign-up. Free for your own household. To share it, please link to this page.",
    "headings": ["How it adds up", "The catch, and two ways round it", "Want it to add up for you?",
                 "More on savings challenges"],
    "top_line": "Just want the chart? It's free here.",
}
TRACKER = "https://brewandpaper.etsy.com/listing/4611107664"
PACK_UK = "https://brewandpaper.etsy.com/listing/4621380457"
PACK_US = "https://brewandpaper.etsy.com/listing/4628514083"


def pdf_objects(pdf: bytes) -> dict[int, bytes]:
    """Each object's dictionary, by number (reportlab writes one object per `n 0 obj`)."""
    return {int(n): body for n, body in re.findall(rb"\n(\d+) 0 obj\n(.*?)\nendobj", pdf, re.S)}


def content_stream(pdf: bytes) -> str:
    """The page's drawing, uncompressed."""
    m = re.search(rb"/Contents (\d+) 0 R", pdf)
    body = pdf_objects(pdf)[int(m.group(1))]
    data = body[body.index(b"stream") + 6:body.rindex(b"endstream")].strip(b"\r\n")
    if b"/ASCII85Decode" in body:
        import base64
        data = base64.a85decode(data.strip().removesuffix(b"~>"))
    return (zlib.decompress(data) if b"/FlateDecode" in body else data).decode("latin-1")


class TheArithmetic(unittest.TestCase):
    """17q section 3: the weekly amounts 1 to 52, every running total, 91, 351, 780 and 1,378, and 202 for the last
    four weeks: worked out here by hand, against the one module the PDFs and the page both use."""

    def test_the_amounts_and_totals(self):
        self.assertEqual([cw.amount(w) for w in range(1, 53)], list(range(1, 53)))
        running = 0
        for week in range(1, 53):
            running += week
            self.assertEqual(cw.total(week), running, week)
        self.assertEqual([cw.total(w) for w in (13, 26, 39, 52)], [91, 351, 780, 1378])
        self.assertEqual(sum(cw.amount(w) for w in (49, 50, 51, 52)), 202)
        self.assertEqual(cw.total(52) - cw.total(48), 202)
        self.assertEqual(cw.total(52) - cw.total(26), 1027)           # the page: "the other £1,027"
        self.assertEqual(sum((4, 3, 2, 1)), 10)                       # the reverse's last four weeks
        self.assertEqual(cw.money("£", 1378), "£1,378")


class ThePDFs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {e: (ROOT / cw.path(e).lstrip("/")).read_bytes() for e in cw.EDITIONS}

    def test_named_and_sized_as_17q_asks(self):
        self.assertEqual({e: cw.EDITIONS[e]["file"] for e in cw.EDITIONS},
                         {"uk": "52-week-savings-challenge-2027-uk-a4.pdf",
                          "us": "52-week-savings-challenge-2027-us-letter.pdf"})
        for e, pdf in self.files.items():
            self.assertTrue(pdf.startswith(b"%PDF-"), e)
            self.assertLess(len(pdf), 300 * 1024, e)

    def test_made_from_the_words_and_tools_as_they_are_now(self):
        for e, pdf in self.files.items():
            keywords = re.search(rb"/Keywords \((.*?)\)", pdf).group(1).decode()
            self.assertEqual(keywords, f"52-week savings challenge {cw.fingerprint(e)}",
                             f"{e}: make the charts again with tools/make_chart.py")

    def test_one_page_on_its_paper_with_its_title_and_language(self):
        for e, pdf in self.files.items():
            self.assertEqual(len(re.findall(rb"/Type /Page\b", pdf)), 1, e)
            box = [float(n) for n in re.search(rb"/MediaBox \[ ?([\d. ]+)\]", pdf).group(1).split()]
            width, height = PAPERS[cw.EDITIONS[e]["paper"]]
            self.assertAlmostEqual(box[2], width, places=2, msg=e)
            self.assertAlmostEqual(box[3], height, places=2, msg=e)
            self.assertIn(b"/Title (52-Week Savings Challenge 2027)", pdf, e)
            self.assertIn(f"/Lang ({cw.EDITIONS[e]['lang']})".encode(), pdf, e)
            self.assertIn(b"/DisplayDocTitle true", pdf, e)

    def test_the_fonts_are_embedded(self):
        """Every font the page draws with is in the file (a subset of it). The fields' typed text and tick use the
        viewer's own Helvetica and ZapfDingbats, as the product repo's fillable PDFs do: they're in every PDF viewer."""
        for e, pdf in self.files.items():
            objects = pdf_objects(pdf)
            fonts_ref = re.search(rb"/Resources <<\s*/Font (\d+) 0 R", pdf)
            names = re.findall(rb"/(F\d+(?:\+\d+)?) (\d+) 0 R", objects[int(fonts_ref.group(1))])
            self.assertGreaterEqual(len(names), 4, e)
            for _, n in names:
                font = objects[int(n)]
                descendant = re.search(rb"/DescendantFonts \[ ?(\d+) 0 R", font)
                if descendant:
                    font = objects[int(descendant.group(1))]
                descriptor = objects[int(re.search(rb"/FontDescriptor (\d+) 0 R", font).group(1))]
                self.assertIn(b"/FontFile2", descriptor, e)
            used = {run_font for run_font, _ in pdf_text_runs(pdf)}
            self.assertEqual(used, {"Fraunces-9ptBlack", "AtkinsonHyperlegible-Regular", "AtkinsonHyperlegible-Bold",
                                    "Arimo-Regular", "Arimo-Bold"}, e)

    def test_the_two_lines_and_52_tick_boxes_are_working_fields(self):
        for e, pdf in self.files.items():
            self.assertIn(b"/AcroForm", pdf, e)
            widgets = [b for b in pdf_objects(pdf).values() if b"/Subtype /Widget" in b]
            names = [re.search(rb"/T \((.*?)\)", w).group(1).decode() for w in widgets]
            self.assertEqual(names, ["saving_for", "started_on"] + [f"week_{w:02d}" for w in range(1, 53)],
                             f"{e}: in reading order, so Tab goes through them in that order")
            for w in widgets:
                kind = b"/FT /Tx" if b"/FT /Tx" in w else b"/FT /Btn"
                self.assertIn(kind, w, e)
                self.assertIn(b"/AP", w, f"{e}: each field draws itself")
                self.assertNotIn(b"/Ff 1", w, f"{e}: not read-only")
                x0, y0, x1, y1 = (float(n) for n in re.search(rb"/Rect \[ ?([\d. ]+)\]", w).group(1).split())
                if kind == b"/FT /Btn":
                    self.assertGreaterEqual(min(x1 - x0, y1 - y0), 5 * MM, f"{e}: big enough to tick with a pen")
            self.assertEqual(sum(b"/FT /Btn" in w for w in widgets), 52, e)
            self.assertEqual(sum(b"/FT /Tx" in w for w in widgets), 2, e)
            self.assertNotIn(b"/Tabs", pdf, f"{e}: stored order is reading order")

    def test_nothing_within_10_mm_of_the_edge_so_it_prints_whole_at_100_percent(self):
        for e, pdf in self.files.items():
            width, height = PAPERS[cw.EDITIONS[e]["paper"]]
            drawing = content_stream(pdf)
            points = [(float(x), float(y)) for x, y in re.findall(r"([\d.]+) ([\d.]+) (?:m|l|Tm)\b", drawing)]
            points += [(float(x), float(y)) for x, y in re.findall(r"1 0 0 1 ([\d.]+) ([\d.]+) Tm", drawing)]
            for x, y, w, h in re.findall(r"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re\b", drawing):
                points += [(float(x), float(y)), (float(x) + float(w), float(y) + float(h))]
            for w in (b for b in pdf_objects(pdf).values() if b"/Subtype /Widget" in b):
                x0, y0, x1, y1 = (float(n) for n in re.search(rb"/Rect \[ ?([\d. ]+)\]", w).group(1).split())
                points += [(x0, y0), (x1, y1)]
            self.assertGreater(len(points), 300, e)
            for x, y in points:
                self.assertTrue(EDGE <= x <= width - EDGE and EDGE <= y <= height - EDGE - 20, f"{e}: {x}, {y}")

    def test_no_links_scripts_or_pictures(self):
        for e, pdf in self.files.items():
            for word in (b"/URI", b"/JavaScript", b"/Link", b"/Subtype /Image", b"/Launch"):
                self.assertNotIn(word, pdf, f"{e}: {word}")

    def test_the_words_and_every_row_of_the_chart(self):
        """17q's lines in its order, and the 52 rows: week, amount and running total, the last £1,378. The figures are
        Arimo's (17n); the currency sign shows as \\x00 where the text reader can't read an escaped character, so the
        pound sign is read from the edition's words and the dollar sign as itself."""
        for e, pdf in self.files.items():
            s = "\x00" if e == "uk" else "$"
            text = "".join(t for _, t in pdf_text_runs(pdf))
            words = cw.words(e)
            for part in ("52-Week Savings Challenge 2027", "Saving for:", "Started on:", "WeekSaveTotalDone",
                         words["footer"], "Guidance only, not financial advice."):
                self.assertIn(part, text, e)
            self.assertIn(f"Save {s}1 in week 1, {s}2 in week 2, and so on. By week 52 you'll have {s}1,378.", text, e)
            self.assertIn(f"Prefer it to get easier? Start at {s}52 and work down. Paid monthly? Add up that month's "
                          f"weeks and move", text, e)
            for column in (range(1, 27), range(27, 53)):
                rows = "".join(f"{w}{s}{w}{s}{w * (w + 1) // 2:,}" for w in column)
                self.assertIn("WeekSaveTotalDone" + rows, text, e)
            self.assertTrue(text.split("WeekSaveTotalDone")[-1].endswith(f"52{s}52{s}1,378"), e)
            order = [text.index(p) for p in ("52-Week Savings Challenge 2027", "Save ", "Saving for:", "Started on:")]
            self.assertEqual(order, sorted(order), e)
            self.assertEqual(cw.EDITIONS[e]["symbol"], "£" if e == "uk" else "$")


class ThePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = (cls.out / CHART_PAGE).read_text(encoding="utf-8")
        cls.page = Page(cls.raw)
        cls.main = Page(re.search(r'<article class="guide chart.*?</article>', cls.raw, re.S).group(0)).visible

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_hqs_title_h1_and_description(self):
        self.assertEqual(re.search(r"<title>(.*?)</title>", self.raw).group(1), HQ["title"])
        self.assertEqual(self.page.headings["h1"], [HQ["h1"]])
        self.assertEqual(self.page.meta("description"), HQ["description"])
        self.assertEqual(self.page.link("canonical"), "https://brewandpaper.co.uk/52-week-savings-challenge/")
        self.assertNotIn('name="robots"', self.raw)

    def test_the_download_buttons_come_straight_after_the_two_sentences(self):
        m = re.search(r'<p class="answer">(.*?)</p>\n<p class="downloads">(.*?)</p>\n<p class="download-note">(.*?)</p>',
                      self.raw, re.S)
        self.assertTrue(m)
        self.assertEqual(len(re.findall(r"[.!?](?:\s|$)", Page(m.group(1)).visible)), 2, "two sentences")
        links = re.findall(r'<a class="button[^"]*" href="([^"]+)" type="application/pdf">([^<]+)</a>', m.group(2))
        self.assertEqual([(href, Page(words).visible) for href, words in links],
                         [(cw.path("uk"), HQ["uk"]), (cw.path("us"), HQ["us"])])
        self.assertNotIn("download=", m.group(2), "the PDFs open in the browser's tab, not as a download")
        self.assertNotIn("target=", m.group(2))
        for href, _ in links:
            self.assertTrue((self.out / href.lstrip("/")).is_file(), href)
        self.assertEqual(Page(m.group(3)).visible, HQ["note"])

    def test_the_sections_in_hqs_order(self):
        self.assertEqual(self.page.headings["h2"], HQ["headings"])
        order = [self.raw.index(p) for p in ('class="downloads"', 'id="how-it-adds-up"',
                                             'id="the-catch-and-two-ways-round-it"', 'id="help"',
                                             'id="more-on-savings-challenges"', 'class="guidance"')]
        self.assertEqual(order, sorted(order))
        self.assertIn(f'<p class="guidance">{build.GUIDANCE}</p>', self.raw)
        self.assertIn('<p class="ai-line">We use AI tools to help draft and build our files and this website, and Dom '
                      'checks everything by hand. <a href="/about/#ai">How we work</a></p>', self.raw,
                      "the template's AI line, as it is")

    def test_the_arithmetic_on_the_page(self):
        rows = re.findall(r'<tr><th scope="row">(\d+)</th><td>£([\d,]+)</td></tr>', self.raw)
        self.assertEqual(rows, [("13", "91"), ("26", "351"), ("39", "780"), ("52", "1,378")])
        for week, saved in rows:
            self.assertEqual(int(saved.replace(",", "")), cw.total(int(week)))
        for line in ("you save £1 in week 1, £2 in week 2, and £1 more each week after that",
                     "by week 52 you'll have saved £1,378",
                     "By the halfway point you've saved £351",
                     "The second half of the year saves the other £1,027.",
                     "The last four weeks come to £202 (£49, £50, £51 and £52)",
                     "Start at £52 and work down by £1 a week. You still save £1,378",
                     "the last four weeks of the year ask for just £10."):
            self.assertIn(line, self.main)
        self.assertEqual(1378 - 351, 1027)
        self.assertEqual(49 + 50 + 51 + 52, 202)
        self.assertLess(351 / 1378, 0.27)                     # "about a quarter"
        self.assertGreater(351 / 1378, 0.23)

    def test_four_hundred_to_six_hundred_words(self):
        words = len(self.main.split())
        self.assertTrue(400 <= words <= 600, words)

    def test_the_tracker_with_its_from_price_and_the_pack_both_editions_share_and_save(self):
        help_box = re.search(r'<section class="help" id="help">.*?</section>', self.raw, re.S).group(0)
        self.assertIn('<p class="from"><strong>From £3.49</strong> <span class="from-note">UK prices, as shown on Etsy.'
                      '</span></p>', help_box)
        self.assertIn(f'<a class="button" href="{TRACKER}" rel="noopener" aria-label="See it on Etsy: Savings '
                      f'Challenge Tracker">See it on Etsy</a>', help_box)
        pack = re.search(r'<p class="pack-line">(.*?)</p>', help_box).group(1)
        self.assertEqual(re.findall(r'href="([^"]+)"', pack), [PACK_UK, PACK_US])
        for href in re.findall(r'href="(https://[^"]*etsy[^"]*)"', self.raw):
            self.assertRegex(href, r"^https://brewandpaper\.etsy\.com(/listing/\d+)?$", "Share & Save links only")

    def test_more_on_savings_challenges_links_both_guides(self):
        more = re.search(r'<section class="related" id="more-on-savings-challenges">(.*?)</section>', self.raw, re.S)
        self.assertEqual(re.findall(r'href="([^"]+)"', more.group(1)), ["/savings-challenges/", "/money/"])

    def test_nothing_to_sign_up_for_and_none_of_the_words_17q_rules_out(self):
        self.assertNotIn("<form", self.raw)
        self.assertNotIn("<input", self.raw)
        lower = self.page.visible.lower()
        for word in ("subscribe", "newsletter", "your email", "sign up for", "countdown", "offer ends", " was £",
                     "cookie banner", *CLAIMS):
            self.assertNotIn(word, lower, word)
        self.assertNotIn("<script src", self.raw.replace('<script type="application/ld+json">', ""))

    def test_the_share_picture_is_a_render_of_the_uk_chart(self):
        self.assertEqual(self.page.meta("og:image"), "https://brewandpaper.co.uk/assets/og-52-week-savings-challenge.png")
        self.assertEqual(build.image_size(self.out / "assets" / "og-52-week-savings-challenge.png"), (1200, 630))
        self.assertTrue(self.page.meta("og:image:alt"))


class TheLinksToIt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, name: str) -> str:
        return (self.out / name).read_text(encoding="utf-8")

    def test_from_the_home_pages_money_section(self):
        money = re.search(r'<section class="family" id="money">(.*?)</section>', self.read("index.html"), re.S).group(1)
        self.assertIn('<a href="/52-week-savings-challenge/">our 52-week savings chart for 2027</a>', money)

    def test_from_the_money_guide(self):
        self.assertIn('<a href="/52-week-savings-challenge/">Print our free chart</a>', self.read("money/index.html"))

    def test_near_the_top_of_the_savings_guide_in_hqs_words(self):
        raw = self.read(SAVINGS_PAGE)
        words = HQ["top_line"].replace("'", "&#x27;")
        line = f'<p class="top-line"><a href="/52-week-savings-challenge/">{words}</a></p>'
        self.assertIn(line, raw)
        self.assertLess(raw.index(line), raw.index('<nav class="toc"'), "before the guide's contents")
        self.assertLess(raw.index('<p class="answer">'), raw.index(line))

    def test_in_the_sitemap_and_llms_txt(self):
        sitemap = self.read("sitemap.xml")
        self.assertIn("<loc>https://brewandpaper.co.uk/52-week-savings-challenge/</loc>", sitemap)
        self.assertEqual(sitemap.count("<loc>"), 13)
        self.assertIn("(https://brewandpaper.co.uk/52-week-savings-challenge/)", self.read("llms.txt"))

    def test_the_built_site_serves_both_pdfs(self):
        for e in cw.EDITIONS:
            built = self.out / cw.path(e).lstrip("/")
            self.assertEqual(built.read_bytes(), (ROOT / cw.path(e).lstrip("/")).read_bytes(), e)


if __name__ == "__main__":
    unittest.main()
