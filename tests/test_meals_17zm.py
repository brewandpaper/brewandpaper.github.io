"""Tests for prompt 17zm: the Meal Planner's card, its link and its price. Standard library only:

    python -m unittest discover -s tests -v

The same prompt's changes to the January Sale's strip are in test_sale_17zl.py, which goes on 1 February 2027.
"""

import html
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import NOT_LIVE, build_into  # noqa: E402

LISTING = "https://brewandpaper.etsy.com/listing/4651904772"
# HQ: nothing on the card says or hints at a health benefit, a diet or a check for allergens
HEALTH = re.compile(r"health|\bdiet|nutri|calori|weight|allerg|wellbeing|\blow[- ](?:fat|carb|sugar)", re.I)


class Card(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.home = (cls.out / "index.html").read_text(encoding="utf-8")
        cls.site = build.Site(ROOT)
        cls.card = next(c for c in re.findall(r'<article class="card .*?</article>', cls.home, re.S)
                        if "<h3>Meal Planner</h3>" in c)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_as_hq_gave_it(self):
        keys, p = list(self.site.products), self.site.products["meal-planner"]
        self.assertEqual(keys[keys.index("meal-planner") + 1], "habit-tracker", "straight before the Habit Tracker")
        self.assertEqual((p["family"], p["kicker"], p["colour"], p["guide"]),
                         ("home-and-family", "Meal planner · spreadsheet", "slate", ""))
        self.assertEqual(p["outcome"], "Pick a meal for each day and the shopping list builds itself.")
        self.assertEqual(p["format"], "Spreadsheet for Excel and Google Sheets · UK edition")
        self.assertTrue(self.card.startswith('<article class="card card-slate">'))
        self.assertNotIn("Meal Planner", NOT_LIVE)

    def test_its_one_link_is_its_listing(self):
        self.assertEqual(re.findall(r'href="([^"]+)"', self.card), [LISTING])
        self.assertIn(">See it on Etsy</a>", self.card)

    def test_its_price(self):
        """The launch price, until 31 January 2027; then £4.99 (README, the 1 February price notes)."""
        self.assertIn(self.site.prices["products"]["meal-planner"], ("£2.99", "£4.99"))
        self.assertNotIn("£", self.card, "no price on a card")

    def test_nothing_about_health(self):
        self.assertIsNone(HEALTH.search(html.unescape(self.card)))
        self.assertRegex("a healthy diet", HEALTH, "the check itself works")


class InTheBrowser(unittest.TestCase):
    def test_its_button_with_the_keyboard_alone(self):
        if not find_browser():
            self.skipTest("no Chrome, Chromium or Edge on this computer")
        with tempfile.TemporaryDirectory() as tmp, Browser(build_into(Path(tmp))) as browser:
            for width in (360, 768, 1280):
                browser.open("/", width=width, height=800, phone=width < 520, scale=2 if width < 520 else 1)
                for _ in range(90):
                    for kind in ("keyDown", "keyUp"):
                        browser.ws.call("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab", windowsVirtualKeyCode=9)
                    at = browser.js("""(() => { const e = document.activeElement, s = getComputedStyle(e);
                        return [e.getAttribute('aria-label'), e.getAttribute('href'),
                                s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2]; })()""")
                    if at[1] == LISTING:
                        break
                self.assertEqual(at, ["See it on Etsy: Meal Planner", LISTING, True], width)


if __name__ == "__main__":
    unittest.main()
