"""Tests for prompt 17v's two guides, "Could your family find your money?" and "Will I pay tax on my State Pension
from April 2027?": HQ's words where it matters most, the choices 17v makes for each, and where they're listed.
Standard library only:

    python -m unittest discover -s tests -v
"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import build  # noqa: E402
from test_site import MONEY_FOUND_PAGE, PAGES, PENSION_TAX_PAGE, Page, build_into  # noqa: E402

BASE = "https://brewandpaper.co.uk"
GUIDES = {MONEY_FOUND_PAGE: ROOT / "content" / "guides" / "could-your-family-find-your-money.json",
          PENSION_TAX_PAGE: ROOT / "content" / "guides" / "state-pension-tax-2027.json"}
MONEY_ANSWER = ("Only if they know where to look. No one keeps a complete list of your accounts for your family, so the "
                "most useful thing you can do is write one: every bank, savings, pension, investment and insurance "
                "provider, with a reference number but never a password. Free services such as My Lost Account and the "
                "Pension Tracing Service can help families find what's missing.")
TAX_ANSWER = ("Probably not, if your total income is no more than the full new State Pension: £13,036.40 in 2027 to 2028. "
              "A new Pension Tax Allowance takes off the small amount of tax that would be due, and HMRC applies it "
              "automatically. If a private pension, rent, savings interest or extra State Pension takes you above that, "
              "you may still pay some tax.")
SERVICES = ["Tell Us Once", "The Death Notification Service", "My Lost Account", "Find pension contact details"]
BANDS = ["Total income of £12,570 or less: no income tax to pay anyway.",
         "Total income up to £13,036.40: the full Pension Tax Allowance, so usually no tax.",
         "Total income between £13,037 and £13,319: a smaller reduction, so a little tax.",
         "Total income of £13,319 or more: no Pension Tax Allowance, and tax as normal on income above £12,570."]


class TwoGuides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.json = {name: json.loads(path.read_text(encoding="utf-8")) for name, path in GUIDES.items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def text(self, name: str) -> str:
        return Page(self.raw[name]).visible

    def test_hqs_answers_titles_and_dates(self):
        money, tax = self.json[MONEY_FOUND_PAGE], self.json[PENSION_TAX_PAGE]
        self.assertEqual(money["answer"], MONEY_ANSWER)
        self.assertEqual(tax["answer"], TAX_ANSWER)
        self.assertEqual(money["h1"], "Could your family find your money if you died tomorrow?")
        self.assertEqual(money["title"], "Could your family find your money if you died?")
        self.assertEqual(tax["h1"], tax["title"])
        for g in (money, tax):
            self.assertEqual((g["published"], g["reviewed"]), ("2026-12-13", "2026-12-13"))
            self.assertTrue(all(s["checked"] == "2026-12-13" for s in g["sources"]))
        self.assertEqual((len(money["sources"]), len(tax["sources"])), (8, 10))

    def test_find_your_money_ticks_what_to_write_down_and_bolds_each_service(self):
        raw = self.raw[MONEY_FOUND_PAGE]
        section = raw[raw.index('id="what-to-write-down"'):]
        section = section[:section.index("</section>")]
        self.assertEqual(section.count('<input type="checkbox">'), 8)
        self.assertEqual(raw.count('<input type="checkbox">'), 8, "tick boxes in What to write down only")
        for name in SERVICES:
            self.assertIn(f"<li><strong>{name}</strong> ", raw, name)
        self.assertNotIn("**", self.text(MONEY_FOUND_PAGE))
        self.assertIn("Short of time? Our What Exists Register has this list already laid out.",
                      self.text(MONEY_FOUND_PAGE))
        self.assertEqual(self.raw[MONEY_FOUND_PAGE].count("Print the free checklist (PDF)"), 2)
        self.assertTrue((self.out / "assets" / "checklists" /
                         "brew-and-paper_could-your-family-find-your-money_checklist.pdf").is_file())
        self.assertEqual(self.json[MONEY_FOUND_PAGE]["help"]["products"],
                         ["what-exists-register", "if-anything-happens-file"])

    def test_state_pension_tax_is_plain_bullets_with_no_checklist_print_line_or_short_of_time(self):
        raw, text = self.raw[PENSION_TAX_PAGE], self.text(PENSION_TAX_PAGE)
        self.assertNotIn('type="checkbox"', raw)
        for absent in ("Print the free checklist", "Short of time?", build.PRINT_TIP, 'class="print-line"'):
            self.assertNotIn(absent, raw if absent.startswith("class") else text, absent)
        self.assertFalse((self.out / "assets" / "checklists" /
                          "brew-and-paper_state-pension-tax-2027_checklist.pdf").exists())
        items = re.findall(r"<li>(.*?)</li>", raw[raw.index('id="how-the-pension-tax-allowance-works"'):], re.S)
        self.assertEqual([Page(i).visible.strip() for i in items[:4]], BANDS)
        self.assertEqual(self.json[PENSION_TAX_PAGE]["help"]["products"], ["what-exists-register"])
        self.assertIn('<section class="help" id="help">', raw, "the product block stays")

    def test_related_guides(self):
        for name, want in ((MONEY_FOUND_PAGE, ["/what-exists-register/", "/pensions-and-inheritance-tax/"]),
                           (PENSION_TAX_PAGE, ["/pensions-and-inheritance-tax/", "/making-tax-digital/"])):
            raw = self.raw[name]
            related = raw[raw.index('<section class="related"'):]
            related = related[:related.index("</section>")]
            self.assertEqual(re.findall(r'href="(/[^"]*)"', related), want, name)

    def test_listed_in_the_sitemap_llms_txt_and_on_the_home_page(self):
        sitemap = (self.out / "sitemap.xml").read_text(encoding="utf-8")
        llms = (self.out / "llms.txt").read_text(encoding="utf-8")
        for name in GUIDES:
            path = "/" + name.removesuffix("index.html")
            self.assertIn(f"<loc>{BASE}{path}</loc>", sitemap)
            self.assertIn(f"]({BASE}{path})", llms)
            self.assertIn(f'<li><a href="{path}">', self.raw["index.html"], path)

    def test_bold_is_only_where_asked_and_stays_escaped(self):
        site = build.Site(ROOT)
        self.assertEqual(site.inline("**A & B** then [x](/money/)"),
                         '<strong>A &amp; B</strong> then <a href="/money/">x</a>')
        self.assertEqual(site.inline("2 * 3 ** nothing"), "2 * 3 ** nothing")


if __name__ == "__main__":
    unittest.main()
