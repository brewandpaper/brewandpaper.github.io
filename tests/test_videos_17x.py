"""Tests for prompt 17x: the walkthrough videos on three guides, and the headings on a phone. Standard library only:

    python -m unittest discover -s tests -v

- `Markup` reads what the build makes: HQ's three videos on the right pages and nowhere else, nothing from YouTube in
  any page's first load (no src, srcset, preload, preconnect or frame; only the "Watch on YouTube" link), the
  player's cover, button and words, the VideoObject, the Content-Security-Policy, About's privacy sentence, and the
  headings' hyphenated words kept whole.
- `InTheBrowser` uses the pages in a headless Chrome or Edge (tests/browser.py): nothing fetched from YouTube on load,
  a press (click, Enter or Space) inserting exactly one iframe with the right video and moving the focus to it, the
  button's size and focus outline, the player never taller than a phone's screen, and the Making Tax Digital page's
  headings at 360 and 390 px.
"""

import json
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import build  # noqa: E402
from browser import Browser, find_browser  # noqa: E402
from test_site import MTD_PAGE, PAGES, VIDEO_PAGES, Page, build_into  # noqa: E402

BASE = "https://brewandpaper.co.uk"
# HQ's table (17x), as written
VIDEOS = {
    "debt-snowball-vs-avalanche/index.html": {
        "id": "1SKY97sYWz0", "duration": "PT1M47S", "cover": "debt-payoff-tracker", "uploaded": "2026-12-14T20:53:00+00:00",
        "title": "Debt payoff spreadsheet: how to find your debt-free date (snowball or avalanche)"},
    "savings-challenges/index.html": {
        "id": "TIMUlyIbyZ0", "duration": "PT1M43S", "cover": "savings-challenge-tracker",
        "uploaded": "2026-12-14T20:53:00+00:00",
        "title": "2027 savings challenge tracker: how to track the 52-week challenge in a spreadsheet"},
    "money/index.html": {
        "id": "723cniRkgM8", "duration": "PT2M3S", "cover": "money-kit-uk", "uploaded": "2026-12-14T20:54:00+00:00",
        "title": "UK budget spreadsheet: a 15-minute Sunday money check-in (Money Kit, UK edition)"},
}
# 17y: Search Console wants a time and a time zone (HQ's pattern, as written)
UPLOAD_DATE = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2})$"
HEADING = "Watch it in two minutes"
NOTE = "A short walkthrough with voice-over. The player comes from YouTube and only loads when you press play."
PRIVACY_LINE = ("Some guides show a YouTube video. Nothing loads from YouTube unless you press play; if you do, "
                "YouTube's own privacy policy applies to the video.")
YOUTUBE = re.compile(r"(?i)(youtube(-nocookie)?\.com|youtu\.be|ytimg\.com|googlevideo\.com)")


def watch(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


class Markup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))
        cls.raw = {p: (cls.out / p).read_text(encoding="utf-8") for p in PAGES}
        cls.pages = {p: Page(t) for p, t in cls.raw.items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str) -> str:
        raw = self.raw[name]
        start = raw.index('<section class="video"')
        return raw[start:raw.index("</section>", start) + len("</section>")]

    def test_hqs_three_videos_are_on_their_guides(self):
        self.assertEqual({k: v["id"] for k, v in VIDEOS.items()}, VIDEO_PAGES)
        site = build.Site(ROOT)
        with_video = {g["path"].lstrip("/") + "index.html": g["video"] for g in site.guides if g.get("video")}
        self.assertEqual(sorted(with_video), sorted(VIDEOS))
        for name, v in with_video.items():
            self.assertEqual(v, VIDEOS[name], name)

    def test_it_sits_straight_after_the_answer_under_hqs_heading(self):
        for name in VIDEOS:
            raw = self.raw[name]
            self.assertEqual(raw.count('<section class="video"'), 1, name)
            opening = max(raw.index('<p class="answer">'),
                          raw.find('<section class="free-charts"'))       # 17zb: the savings guide's free charts
            self.assertLess(opening, raw.index('<section class="video"'), name)
            end = "</section>" if raw.startswith("<section", opening) else "</p>"
            between = raw[raw.index(end, opening) + len(end):raw.index('<section class="video"')]
            self.assertEqual(between.strip(), "", f"{name}: nothing between the opening and the video")
            self.assertLess(raw.index('<section class="video"'), raw.index('<nav class="toc"'), name)
            self.assertIn(f'<section class="video" id="watch-it-in-two-minutes">\n<h2>{HEADING}</h2>', raw, name)
            first = 1 if 'class="free-charts"' in raw else 0        # 17zb: after the savings guide's free charts
            self.assertEqual(self.pages[name].headings["h2"][first], HEADING, name)
        for name, raw in self.raw.items():
            if name not in VIDEOS:
                self.assertNotIn('class="video', raw, name)
                self.assertNotIn(HEADING, raw, name)

    def test_the_player_is_our_cover_a_hidden_button_hqs_line_and_the_plain_link(self):
        for name, v in VIDEOS.items():
            section = self.section(name)
            cover = f"/assets/img/video/{v['cover']}"
            title = build.esc(v["title"])
            self.assertIn(f'<div class="video-player" data-video="{v["id"]}" data-title="{title}">', section)
            self.assertIn(f'<img src="{cover}-640.webp" srcset="{cover}-640.webp 640w, {cover}.webp 1280w" '
                          f'sizes="{build.VIDEO_SIZES}" width="1280" height="720" alt="" decoding="async">', section,
                          f"{name}: its size set, so nothing jumps")
            self.assertNotIn('loading="lazy"', section)
            self.assertIn(f'<button type="button" class="video-play" aria-label="Play video: {title}" hidden>', section)
            self.assertEqual(section.count("<button"), 1, name)
            text = Page(section).visible
            self.assertIn(NOTE, text)
            self.assertLess(text.index(NOTE), text.index("Watch on YouTube"), name)
            self.assertIn(f'<p class="video-link"><a href="{watch(v["id"])}" rel="noopener">Watch on YouTube</a></p>',
                          section)
            self.assertEqual(build.image_size(self.out / f"{cover.lstrip('/')}.webp"), (1280, 720), name)
            self.assertEqual(build.image_size(self.out / f"{cover.lstrip('/')}-640.webp"), (640, 360), name)
        files = sorted(p.name for p in (self.out / "assets" / "img" / "video").iterdir())
        self.assertEqual(files, sorted(f"{v['cover']}{s}.webp" for v in VIDEOS.values() for s in ("", "-640")))

    def test_no_page_loads_anything_from_youtube_before_a_press(self):
        """No YouTube address in a src, srcset, preload or preconnect, no iframe, embed or object, on any page; the
        "Watch on YouTube" link is the one href, once, on its own page."""
        for name, page in self.pages.items():
            links = []
            for tag, a in page.tags:
                self.assertNotIn(tag, ("iframe", "embed", "object", "video"), name)
                for attr in ("src", "srcset", "data", "poster", "action", "data-src"):
                    self.assertFalse(YOUTUBE.search(a.get(attr) or ""), f"{name}: {tag} {attr}")
                if tag == "link":
                    self.assertFalse(YOUTUBE.search(a.get("href") or ""), f"{name}: <link {a}>")
                if tag == "a" and YOUTUBE.search(a.get("href") or ""):
                    links.append(a["href"])
                if tag == "meta" and a.get("http-equiv") != "Content-Security-Policy":
                    self.assertFalse(YOUTUBE.search(a.get("content") or ""), f"{name}: <meta {a}>")
            self.assertEqual(links, [watch(VIDEOS[name]["id"])] if name in VIDEOS else [], name)
        css = (self.out / "assets" / "site.css").read_text(encoding="utf-8")
        self.assertFalse(YOUTUBE.search(css))

    def test_each_id_is_on_its_own_page_and_nowhere_else(self):
        built = [p for p in self.out.rglob("*") if p.is_file() and p.suffix in (".html", ".xml", ".txt", ".js",
                                                                                ".css", ".json")]
        for name, v in VIDEOS.items():
            where = sorted(p.relative_to(self.out).as_posix() for p in built
                           if v["id"] in p.read_text(encoding="utf-8"))
            self.assertEqual(where, [name], v["id"])
            # in the player, the link and the structured data, and nowhere else on the page
            self.assertEqual(self.raw[name].count(v["id"]), 3, name)

    def test_the_video_object_parses_and_says_what_hq_asked(self):
        for name, page in self.pages.items():
            graph = [item for _, block in page.jsonld for item in json.loads(block)["@graph"]]
            videos = [item for item in graph if item["@type"] == "VideoObject"]
            if name not in VIDEOS:
                self.assertEqual(videos, [], name)
                continue
            v = VIDEOS[name]
            self.assertEqual(videos, [{
                "@type": "VideoObject", "name": v["title"], "description": page.meta("description"),
                "thumbnailUrl": f"{BASE}/assets/img/video/{v['cover']}.webp", "uploadDate": v["uploaded"],
                "duration": v["duration"], "embedUrl": f"https://www.youtube-nocookie.com/embed/{v['id']}"}], name)
            self.assertRegex(v["duration"], r"^PT(\d+M)?(\d+S)?$")
            self.assertTrue((self.out / videos[0]["thumbnailUrl"][len(BASE) + 1:]).is_file(), name)

    def test_every_upload_date_has_a_time_and_a_time_zone(self):
        """17y: every VideoObject's uploadDate, on every page, has its time and time zone; HQ's three are on their
        own pages."""
        found = {}
        for name, page in self.pages.items():
            for _, block in page.jsonld:
                for item in json.loads(block)["@graph"]:
                    if item["@type"] == "VideoObject":
                        self.assertRegex(item["uploadDate"], UPLOAD_DATE, name)
                        found[name] = item["uploadDate"]
        self.assertEqual(found, {"debt-snowball-vs-avalanche/index.html": "2026-12-14T20:53:00+00:00",
                                 "savings-challenges/index.html": "2026-12-14T20:53:00+00:00",
                                 "money/index.html": "2026-12-14T20:54:00+00:00"})
        for name, when in found.items():
            self.assertIn(f'"uploadDate": "{when}"', self.raw[name], name)

    def test_the_build_refuses_an_upload_date_without_a_time_zone(self):
        site = build.Site(ROOT)
        good = VIDEOS["money/index.html"]
        site.video(good)
        for wrong in ("2026-12-14", "2026-12-14T20:54:00", "2026-12-14T20:54", "2026-12-14 20:54:00+00:00",
                      "2026-12-14T20:54:00 GMT", "2026-13-14T20:54:00+00:00", "", None):
            with self.assertRaises(ValueError, msg=wrong):
                site.video(good | {"uploaded": wrong})
        without = {k: v for k, v in good.items() if k != "uploaded"}
        with self.assertRaises(ValueError):
            site.video(without)
        for right in ("2026-12-14T20:54Z", "2026-12-14T20:54:00-05:00", "2027-06-01T09:00:00+01:00"):
            site.video(good | {"uploaded": right})

    def test_the_policy_lets_in_youtubes_frame_on_a_video_page_only(self):
        self.assertIn("frame-src https://www.youtube-nocookie.com", build.VIDEO_CSP)
        self.assertEqual(re.findall(r"frame-src ([^;]+)", build.VIDEO_CSP), ["https://www.youtube-nocookie.com"])
        self.assertEqual(build.VIDEO_CSP.replace("frame-src https://www.youtube-nocookie.com", "frame-src 'none'"),
                         build.CALCULATOR_CSP, "nothing else is wider")
        for name, raw in self.raw.items():
            policies = re.findall(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', raw)
            if name in VIDEOS:
                self.assertEqual(policies, [build.VIDEO_CSP], name)
                self.assertIn(f'<script src="{build.VIDEO_JS}" defer></script>', raw, name)
            else:
                self.assertNotIn("youtube-nocookie", raw, name)
                self.assertNotIn(build.VIDEO_JS, raw, name)
        self.assertIn(f'<meta http-equiv="Content-Security-Policy" content="{build.CALCULATOR_CSP}">',
                      self.raw[MTD_PAGE], "the checker's page still lets in no frame at all")

    def test_the_script_loads_nothing_until_a_press(self):
        script = (ROOT / "assets" / "video.js").read_text(encoding="utf-8")
        code = re.sub(r"/\*.*?\*/|(?<![:\"])//[^\n]*", "", script, flags=re.S)        # comments, not addresses
        self.assertIn('"https://www.youtube-nocookie.com/embed/"', code)
        self.assertIn('id + "?autoplay=1&rel=0"', code)
        self.assertIn('addEventListener("click"', code)
        self.assertIn("frame.focus()", code)
        for word in ("fetch", "XMLHttpRequest", "sendBeacon", "localStorage", "sessionStorage", "document.cookie",
                     "innerHTML",
                     "eval(", "import(", "preconnect", "prefetch", "preload", "youtube.com/", "ytimg", "googlevideo"):
            self.assertNotIn(word, code, word)
        self.assertLess(len(script.encode("utf-8")), 4_000)

    def test_about_says_what_a_video_loads(self):
        about = self.pages["about/index.html"].visible
        self.assertIn("That's the only thing the site loads from another website. " + PRIVACY_LINE, about)

    def test_a_hyphenated_word_in_a_heading_is_kept_whole(self):
        keep = build.keep_hyphenated_words
        self.assertEqual(keep("<h2>The routine: a 20-minute quarterly catch-up</h2>"),
                         '<h2>The routine: a <span class="nobr">20-minute</span> quarterly <span class="nobr">'
                         'catch-up</span></h2>')
        self.assertEqual(keep('<h3><a href="/a-b/">Later-Life Move</a></h3><p>a well-known word</p>'),
                         '<h3><a href="/a-b/"><span class="nobr">Later-Life</span> Move</a></h3>'
                         '<p>a well-known word</p>', "only the words in a heading, never in a tag")
        self.assertEqual(keep("<h2>Doesn&#x27;t count</h2>"), "<h2>Doesn&#x27;t count</h2>")
        self.assertEqual(keep('<table><tr><th scope="row">A 15-minute Sunday check-in</th><td><a href="/check-in/">Check-ins'
                              '</a></td></tr></table><p>a check-in</p>'),
                         '<table><tr><th scope="row">A 15-minute Sunday <span class="nobr">check-in</span></th><td>'
                         '<a href="/check-in/"><span class="nobr">Check-ins</span></a></td></tr></table><p>a check-in</p>',
                         "17zf1: in a table's cell, only check-in")
        for name, raw in self.raw.items():
            for m in re.finditer(r"<(t[hd]|h[1-4])\b[^>]*>(.*?)</\1>", raw, re.S):
                loose = m.group(2).replace('<span class="nobr">check-in</span>', "")
                self.assertNotIn("check-in", re.sub(r"<[^>]+>", "", loose), f"{name}: kept whole")
        self.assertIn('15-minute Sunday <span class="nobr">check-in</span></th>', self.raw["index.html"])
        mtd = self.raw[MTD_PAGE]
        self.assertIn('<h2>The routine: a <span class="nobr">20-minute</span> quarterly <span class="nobr">catch-up'
                      '</span></h2>', mtd)
        self.assertEqual(Page(mtd).headings["h2"].count("The routine: a 20-minute quarterly catch-up"), 1,
                         "the words are the same")
        css = (self.out / "assets" / "site.css").read_text(encoding="utf-8")
        phone = re.search(r"@media \(max-width: 32\.49rem\) \{\n  h1, h2, h3, h4 \{ text-wrap: balance; "
                          r"overflow-wrap: break-word; \}\n  \.nobr \{ white-space: nowrap; \}\n\}", css)
        self.assertTrue(phone, "on a phone only")
        self.assertEqual(css.count(".nobr {"), 1, "and nowhere at 520 px and wider")


class InTheBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not find_browser():
            raise unittest.SkipTest("no Chrome, Chromium or Edge on this computer, so the players weren't pressed")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = build_into(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    STATE = """(() => {
        const box = document.querySelector('.video-player'), b = document.querySelector('.video-play');
        const r = e => { const x = e.getBoundingClientRect(); return [Math.round(x.width), Math.round(x.height)]; };
        const frames = [...document.querySelectorAll('iframe')];
        return {frames: frames.map(f => [f.src, f.title, f.parentNode === box]), focus: document.activeElement.tagName,
                button: b ? [!b.hidden, r(b), b.getAttribute('aria-label')] : null, box: r(box),
                fetched: performance.getEntriesByType('resource').map(e => e.name).concat([...document.querySelectorAll(
                    'link[rel=preconnect], link[rel=dns-prefetch], link[rel=preload]')].map(l => l.href))};
    })()"""

    def press(self, b: Browser, how: str) -> None:
        if how == "click":
            b.js("document.querySelector('.video-play').click()")
            return
        b.js("document.querySelector('.video-play').focus()")
        key = {"Enter": dict(key="Enter", code="Enter", windowsVirtualKeyCode=13, text="\r"),
               "Space": dict(key=" ", code="Space", windowsVirtualKeyCode=32, text=" ")}[how]
        for kind in ("keyDown", "keyUp"):
            b.ws.call("Input.dispatchKeyEvent", type=kind, **(key if kind == "keyDown" else
                                                               {k: v for k, v in key.items() if k != "text"}))

    def test_nothing_from_youtube_until_a_press_then_one_frame_with_the_right_video(self):
        for (name, v), how in zip(VIDEOS.items(), ("click", "Enter", "Space")):
            with Browser(self.out) as b:          # a fresh browser, so nothing is cached
                path = "/" + name.removesuffix("index.html")
                b.open(path, width=1280)
                b.read_to_the_bottom()
                before = b.js(self.STATE)
                self.assertEqual(before["frames"], [], name)
                self.assertFalse([u for u in before["fetched"] if YOUTUBE.search(u)], f"{name}: {before['fetched']}")
                others = [u for u in before["fetched"] if not u.startswith(b.base)]
                self.assertEqual(others, ["https://static.cloudflareinsights.com/beacon.min.js"],
                                 "only the analytics beacon (17m), which the tests block")
                shown, (w, h), label = before["button"]
                self.assertTrue(shown, "the script shows the button")
                self.assertEqual(label, f"Play video: {v['title']}")
                self.assertGreaterEqual(min(w, h), 44)
                self.press(b, how)
                for _ in range(40):
                    after = b.js(self.STATE)
                    if after["frames"]:
                        break
                    time.sleep(0.05)
                self.assertEqual(after["frames"], [[f"https://www.youtube-nocookie.com/embed/{v['id']}?autoplay=1&rel=0",
                                                    v["title"], True]], f"{name}: {how}")
                self.assertEqual(after["focus"], "IFRAME", f"{name}: the focus moves to the player")
                self.assertIsNone(after["button"])
                self.assertEqual(after["box"], before["box"], "the player takes the cover's place exactly")

    def test_the_button_shows_where_the_focus_is(self):
        with Browser(self.out) as b:
            b.open("/money/", width=1280)
            # from the keyboard: Tab from the video's heading reaches the button, which shows its outline
            b.js("(h => { h.tabIndex = -1; h.focus(); })(document.querySelector('.video h2'))")
            for kind in ("keyDown", "keyUp"):
                b.ws.call("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab", windowsVirtualKeyCode=9)
            self.assertEqual(b.js("document.activeElement.className"), "video-play")
            outline = b.js("(s => [s.outlineStyle, s.outlineWidth])(getComputedStyle(document.querySelector("
                           "'.video-play')))")
            self.assertEqual(outline, ["solid", "4px"])

    def test_the_player_is_never_taller_than_a_phones_screen(self):
        with Browser(self.out) as b:
            for width, height in ((360, 780), (390, 844), (844, 390), (780, 360)):
                b.open("/savings-challenges/", width=width, height=height, scale=2, phone=True)
                w, h = b.js("(r => [r.width, r.height])(document.querySelector('.video-player')"
                            ".getBoundingClientRect())")
                self.assertLessEqual(h, height, (width, height))
                self.assertAlmostEqual(w / h, 16 / 9, places=1)
                self.assertEqual(b.js("document.documentElement.scrollWidth"), width, "nothing scrolls sideways")

    def test_without_javascript_there_is_the_cover_and_the_link(self):
        with Browser(self.out) as b:
            b.ws.call("Emulation.setScriptExecutionDisabled", value=True)
            try:
                b.open("/money/", width=1280)
                shown = b.js("""[document.querySelector('.video-play').getClientRects().length,
                    document.querySelector('.video-player img').getClientRects().length,
                    document.querySelector('.video-link a').getClientRects().length]""")
            finally:
                b.ws.call("Emulation.setScriptExecutionDisabled", value=False)
            self.assertEqual(shown, [0, 1, 1])

    def test_the_making_tax_digital_headings_fit_a_phone(self):
        """17x section 3: at 360 and 390 px, with the site's fonts, no heading runs off the screen, breaks a word
        (at a hyphen or anywhere else) or leaves one short word alone on its last line."""
        words = """(() => [...document.querySelectorAll('h1, h2, h3, h4')].filter(h => h.getClientRects().length)
            .map(h => {
              const all = [], walk = document.createTreeWalker(h, NodeFilter.SHOW_TEXT);
              let n;
              while ((n = walk.nextNode())) {
                const re = /\\S+/g; let m;
                while ((m = re.exec(n.data))) {
                  const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
                  const rects = [...r.getClientRects()].filter(x => x.width > 0);
                  all.push([m[0], [...new Set(rects.map(x => Math.round(x.top)))], Math.max(...rects.map(x => x.right))]);
                }
              }
              return [h.textContent.trim(), all];
            }))()"""
        with Browser(self.out) as b:
            for width in (360, 390):
                b.open("/making-tax-digital/", width=width, height=800, phone=True)
                self.assertTrue(b.js("document.fonts.check('600 1em Fraunces')"), "with the site's fonts")
                for text, found in b.js(words):
                    for word, tops, right in found:
                        self.assertEqual(len(tops), 1, f"{width}: {text!r} breaks {word!r}")
                        self.assertLessEqual(right, width, f"{width}: {text!r} runs off")
                    lines = {}
                    for word, tops, _ in found:
                        lines.setdefault(tops[0], []).append(word)
                    last = lines[max(lines)]
                    alone = len(lines) > 1 and len(last) == 1 and len(last[0]) <= 7
                    self.assertFalse(alone, f"{width}: {text!r} leaves {last[0]!r} alone")
                self.assertEqual(b.js("document.documentElement.scrollWidth"), width)


if __name__ == "__main__":
    unittest.main()
