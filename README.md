# brewandpaper.co.uk

The Brew & Paper website: a small static site with free guides, and links to our files on Etsy. GitHub Pages serves
`docs/` from `main`.

## Build and test

Python 3.11 or later, standard library only:

```
python build.py
python -m unittest discover -s tests -v
```

`build.py` turns `templates/` and `content/` into `docs/`, and writes `SOURCES-TODO.md`. Commit both with the change
that made them; a test fails if either is out of date. The build never touches `docs/CNAME`, which GitHub wrote when
the custom domain was set.

`tests/test_site.py` checks what the build makes. `tests/test_design.py` checks the layout: half of it reads the pages
and the stylesheet, and half measures the real thing in a headless Chrome, Chromium or Edge (`tests/browser.py`):
button colours, a row of cards lined up, a phone's card with its picture on top, how the "Also" line wraps, the width
of the page and of a guide's lines, which pictures and fonts a screen fetches, and what prints. It uses a browser
already on the computer and downloads nothing; where there is none those tests are skipped, and say so.
`SITE_TEST_BROWSER` names one outright.

The debt calculator's sums (17j, `assets/debt-calculator.js`) are tested with Node's own test runner, with nothing to
install: `node --test tests/js/debt-calculator.test.js`. `tests/test_calculator.py` runs that file as part of the
unittest run (and is skipped, and says so, where there's no Node), checks the guide's worked example a second way, and
drives the calculator itself in the headless browser.

## Publishing

GitHub Pages serves `main` → `/docs` (Settings → Pages → Build and deployment). The site's only `robots.txt` is
`docs/robots.txt`, which the build writes. The site launched on 3 December 2026 (prompt 17e): `launched` is `true` in
`site.json`, so every page but the not-found page can be indexed, and `robots.txt` welcomes crawlers and names the
sitemap, `https://brewandpaper.co.uk/sitemap.xml`. With `launched` set to `false` every page says `noindex` and
`robots.txt` asks crawlers to stay away. `LAUNCHED` in `tests/test_site.py` is what was asked for, and a test fails
if `site.json` or `docs/` says otherwise.

The site doesn't launch while a source still links to a home page in place of its exact page. `SOURCES-TODO.md` lists
the ones left, and a test fails if `launched` is `true` while any remain.

## Where things are

- `site.json`: the address, whether the site is launched (until then every page says `noindex` and `robots.txt` asks
  crawlers to stay away), the trader details shown on About and in every page's footer (an empty value drops out),
  and the Instagram and Pinterest addresses shown in every page's footer (an empty value hides its link).
  `about_photo` names a photo in `assets/img/` for About's "Who we are", with its words in `about_photo_alt`; its
  place is hidden while it's empty. Only ever a real photo: never a generated picture of a person. `owner` is the
  name in each guide's byline and its Article's author (17l).
- `links.json`: every Etsy address, by key. Content names links by key (`[See it on Etsy](etsy:register-personal)`),
  never by a typed address.
- `content/products.json`: the product list, one entry per live product, in the order the home page shows them. A
  section is as long as its products. Adding a product is three small steps:
  1. its entry here: `key`, `name`, `kicker` (the words people search for, above its name, short enough for one
     line when four cards sit side by side: no longer than 34 characters, `KICKER_MAX` in `tests/test_design.py`),
     `family` (its section), `colour` (the band on its card: green, brown, slate, marmalade, teal or mulberry, each a
     `--colour` and a `.card-colour` rule in `assets/site.css`), `format` (the
     small line under its name), `outcome` (one sentence; leave it empty until there is one), `alt` (the words for
     its picture), `guide` (its guide's path, or empty) and `links` (the first is the card's button, with its
     `label`; any others are the "Also:" line, each with its `short` name, and
     `"only_on": "guide"` if it's for the guide's card and not the home page's). 17zk: `guide_words`, if it has them, are
     the guide link's words in place of "Read the guide", as the Habit Tracker's "Get the free chart";
  2. its listing numbers in `links.json`, one for each key its `links` name;
  3. its pictures: add its main listing image to `PICTURES` in `tools/prepare_assets.py` where that picture is
     already the right kind (17l: a spreadsheet on a device on the wooden table, a PDF's pages on the table, or a
     printable's illustrated fan), or else a spreadsheet's clean renders to `SCREENS` (on the tablet and phone of
     the debt tracker's picture) or a PDF's pages to `PAGES_ON_TABLE` (on the If Anything Happens File's table), or
     a picture HQ has already made in a card's shape, 4:3 with no headline, to `CARD_SHAPED` (17zd: used whole),
     and run `python tools/prepare_assets.py --images … --only <key>`. `tools/render_screens.py` makes the clean
     renders, from the product repo's built filled examples.

  Then add its link keys to `LIVE` and take its name out of `NOT_LIVE` in `tests/test_site.py`, add its card to
  `SECTIONS` in `tests/test_design.py`, and build.
- `content/prices.json`: each home page section's "From" price (17l), the lowest in the section, with "UK prices, as
  shown on Etsy." under the first. HQ updates these if prices change; the lowest price in each section must stay
  true. They're the only prices on the site, with a few more under `products`: since 17ze, the four editions' on the
  page for professionals, each shown exactly as it is there, and since 17q the Savings Challenge Tracker's, shown as
  "From …" on the free chart's page and, since 17zh, in each chart page's line to the tracker. It's the launch price, £3.49 until 31 January 2027; change
  it here when the listing's price changes. 17zj: and the Habit Tracker's, shown the same way on its free chart's page:
  £2.99 until 31 January 2027, then £4.99. 17zl: and the Paycheck Budget's (£4.99 until 31 January 2027, then £9.98), which
  no page shows yet. 17zm: and the Meal Planner's (£2.99 until 31 January 2027, then £4.99), which no page shows yet either.

  **The 1 February 2027 price notes.** Change these with the listings, then build:
  1. `content/prices.json`: the Savings Challenge Tracker, the Habit Tracker (£4.99), the Paycheck Budget (£9.98)
     and the Meal Planner (£4.99).
  2. Take the January Sale strip out: delete `content/sale.json` and `tests/test_sale_17zl.py`. That takes out the strip,
     its script and its line in `llms.txt`.
- `content/sale.json` (17zl): the January Sale's strip, under the header of every page with a product card, a product strip
  or a price, but for the pages in its `not_on`: its words, the code, its last day (`until`) and its line in `llms.txt`.
  The build finds the pages by itself, and refuses a line without the code and the end date. `assets/sale.js`, the site's
  fifth script, under the calculators' policy, takes the strip off once `until` is over, at midnight UK time by the
  reader's own clock; it saves, sends and fetches nothing. Without JavaScript the strip stays, with its end date, until
  the file is deleted. In the sitemap, the pages it's on have the day it last changed (`changed`) if that's later; a guide's
  "Last reviewed" is still the day its facts were checked. `small_us` is the small line in US spelling, for the US guide.
  17zm: `small_phone` and `small_phone_us` are the shorter small line shown under 600 px in place of it.
- `assets/charts/` (17q, 17r): the free savings charts for 2027, one fillable page each in two editions (A4 in
  pounds, US Letter in dollars): the 52-week chart, its reverse, and the 1p chart (the US one titled "365-Day Penny
  Challenge"), with each chart page's share picture, `assets/og-52-week-savings-challenge.png` and
  `assets/og-1p-savings-challenge.png`. `tools/make_chart.py --brand …` makes them all (it needs reportlab, fontTools,
  Pillow and pypdfium2); the words and arithmetic are in `tools/chart_words.py` (`CHARTS`), which the pages' tables
  read too. As with the checklists, a fingerprint in each PDF fails a test when they change and the charts haven't
  been made again. The pages are `content/pages/52-week-savings-challenge.json` and `1p-savings-challenge.json`
  (`CHART_PAGES` in build.py); each opens with an "In short" line and ends with its questions (FAQPage markup).
  17zb: a third chart and page, `100-day-savings-challenge.json` (numbers 1 to 100, no year on it), and
  `assets/img/charts/`, small pictures of the three charts made by the same script, for the savings guide's "Free
  savings charts to print" (the guide's `free_charts`).
  17zf: the 52-week and 1p pages' `tables`, each a section of its own with its `kind`: "weeks", "week-months" and "steps"
  (52-week), "penny-months" and "penny-weeks" (1p). Every figure is worked out in build.py (`look_up`) from
  `tools/chart_words.py`. A table with `show` is closed on a phone until that line is tapped.
  17zg: and "penny-steps" (1p), the challenge in bigger daily steps, in pennies (`steps`).
  17zj: a chart that isn't about saving, the monthly habit tracker (`content/pages/habit-tracker.json`), landscape and for
  any month. Its words and the sum behind its page's table are in `tools/habit_words.py`, and
  `tools/make_habit_chart.py --brand …` makes it, on make_chart.py's helpers, so make it again when that file changes.
  `tools/check_chart_typing.py --product …` fills it in with PDFium and pdf.js, using the product repo's tools; the tests
  run it where that repo is beside this one.
  17zk: each chart's page shows the whole blank UK chart, just before the lines about it, as a link to its PDF: the page's
  `picture`, its file's name and its alt text. `tools/make_chart_pictures.py` draws the files from the PDFs, at one, two
  and three times, into `assets/img/charts/` (it needs Pillow and pypdfium2). Run it after either chart tool; `--check`
  compares and writes nothing, and a test runs that where the product repo is beside this one. It's a tool of its own as
  a change to `make_chart.py` means making every chart again.
  17zc: "Moving the savings pages to 2028", at the end of this file, lists what to change in November 2027.
- A guide's section may have a `table` (17zg), built as the chart pages' are, between its first words and its `after`.
  The savings guide has both kinds: "glance", the challenges side by side, where each row says what its figures come from
  (`sums`, with a `step` in pennies or a year's `goal` in pounds), and "goals", what a year's total takes each week and
  each month. The figures are worked out in build.py (`glance_rows`, `goal_rows`).
- `next_step` in a chart page's JSON (17zh): its one quiet line to the Savings Challenge Tracker, straight after the
  calculator, or after the download note on the 100-day page. `{price}` in it is the tracker's, from
  `content/prices.json`. Take the key out and build, and the line goes: nothing else changes.
  17zj: with `strip`, its button's words, the line is a small strip with the product's card picture; without it, as on
  the habit chart's page, it's a plain line. {price} is the price of the product in the page's `help`.
- `on_paper` in a guide's section (17zh): for its printed checklist only, the words to put in place of a link that would
  lead nowhere on paper. `checklist_pages` in a guide holds its checklist to that many pages, in smaller type if need be.
- `new_year` in `content/pages/home.json` (17zg): the home page's New Year line, between the three facts and "Why Brew &
  Paper". To take the line down after January, take the key out and build: nothing else changes.
- `content/pages/for-professionals.json` (17ze): the page for people who give our files to their clients. Its cards'
  prices are in `content/prices.json`, and its quote is read from the guide named in `quote_from`, so the two can't
  differ. `link_line` is the line that leads to it from the home page and from each guide whose `help` has
  `"professionals": true`. Its two covers (`assets/img/covers/`) and its share picture are made by
  `tools/prepare_assets.py --images … --brand … --covers`; the practices on them are made up, and a real practice's
  cover, name or logo is never used.
- `assets/savings-calculator.js` (17zb): the savings challenge calculator on the 1p and 52-week pages (their JSON's
  `calculator`), the site's third script, under the debt calculator's policy: it saves and sends nothing. Dates are
  whole days counted in UTC, so the clocks changing can't skip or repeat one; only "today" is the reader's own. "Print
  my plan" adds A4 sheets of the view on screen, prints them and takes them away again. Without JavaScript the
  calculator isn't shown and the pages' fixed 2027 tables are. Tested under Node
  (`tests/js/savings-calculator.test.js`) and, against Python's own calendar and in the browser, by
  `tests/test_savings_17zb.py`.
- `assets/charts/making-tax-digital-first-year-2027-uk-a4.pdf` (17s, with 17t's footer): the Making Tax Digital
  guide's free year at a glance, one fillable A4 page in marmalade. `tools/make_mtd_glance.py --brand …` makes it
  (reportlab and fontTools) from `tools/glance_words.py`, with a fingerprint as the charts have. A guide with a
  `print_line` (only this one) has that line in place of the checklist button and print tip, and no checklist PDF.
- `assets/mtd-checker.js` (17s, 17t): the guide's "Check where you stand" checker, the site's second script, under
  the debt calculator's policy: it saves and sends nothing. Its words are in the guide's JSON (a section's
  `checker`); its logic is tested under Node (`tests/js/mtd-checker.test.js`) and in the browser (`tests/test_mtd.py`,
  which also holds 17t's guards: banned phrases, no HMRC or Crown pictures, the dates, and a warning once the page is
  92 days unreviewed). A guide's optional `notice` is "About this guide", directly above the guidance line; `help`
  (the product block) is optional too.
- A guide's `"checklist": false` (17v) means plain bullets, no checklist PDF and no print line; `"short_of_time":
  false` leaves out the "Short of time?" line. In any guide's words, `**words**` is bold.
- `assets/checklists/`: each guide's free printable checklist (17l), `brew-and-paper_<guide>_checklist.pdf`, one or
  two pages, A4 (the US guide's US Letter), in the guide's own words. `tools/make_checklists.py --brand …` makes
  them (it needs reportlab and fontTools; the build doesn't). Each file carries a fingerprint of the words it was
  made from, and a test fails when a guide changes and its checklist hasn't been made again. Their figures are
  Arimo's, as on the site (17n), cut from the product repo's `brand/fonts/Arimo-Variable.ttf` as they're made.
- `content/guides/*.json`: one file per guide. `content/pages/*.json`: Home, About and the not-found page. A source
  that names a page to search for lists the pages it `needs`; one whose home page is the right address is marked
  `"home_page_is_source": true`. A source's `checked` date is when its fact was read, and the page shows it;
  `address_confirmed` is when its exact address was opened and confirmed, and isn't shown.
- `site-root/`: files served at the site's root exactly as they are: the build copies them byte for byte, with no
  template, and leaves them out of the sitemap and `llms.txt`. `googlef54aa29df9fcb142.html` is Google's verification
  file for the site (17g). Google Search Console checks that this file stays, so don't delete it.
- `assets/`: the stylesheet, the fonts, the logo and icons, the share picture, the cards' pictures and the home
  page's. `tools/prepare_assets.py --images … --brand … --pages …` makes the pictures (it needs Pillow; the build
  doesn't): each card's is the preview part of its main listing image, without the headline band (or, for a product
  in `SCREENS` or `PAGES_ON_TABLE`, clean renders put into one of those photos), cut to 4:3 at 280 px wide with
  files at twice and three times the size (`<key>.webp`, `<key>-2x.webp` and, 17l, `<key>-3x.webp`). 17zd: the
  Money Kit's, the Simple Budget's and the Savings Challenge Tracker's aren't a tablet and phone on the table but the
  product's own figures, large on slate blue, as on their new listing pictures (`CARD_SHAPED`). The home
  page's is put together in code from a clean render of the register's Summary and real pages of the file, with no
  words added, at 1x, 2x and 3x. `--hero` also makes `assets/og-home.png`, the home page's share picture.
- `assets/fonts/`: the brand's fonts, served from this site: Fraunces for headings and Atkinson Hyperlegible for
  everything else, each cut down to Latin as WOFF2, with `font-display: swap` and each device's own fonts as the
  fallback. Both are under the SIL Open Font License 1.1, which allows this as long as the licence goes with them:
  `OFL-Fraunces.txt` and `OFL-AtkinsonHyperlegible.txt` sit beside them. `tools/prepare_fonts.py --brand …` makes
  them from the brand's font files (it needs fontTools and brotli; the build doesn't) and writes `tools/fonts.json`,
  which the tests read.
  - 17n: Atkinson Hyperlegible's zero is slashed, so the figures 0 to 9 are Arimo's (also OFL, with
    `OFL-Arimo.txt` beside them): `arimo-digits-400.woff2` and `arimo-digits-700.woff2`, the ten figures and nothing
    else, under 2 KB each. The stylesheet adds them to the Atkinson Hyperlegible family with `unicode-range:
    U+0030-0039` (listed last, so they win for figures) and `size-adjust: 97.1%`, so they stand as tall as Atkinson
    Hyperlegible's own. Headings stay Fraunces, figures and all. Arimo's heaviest weight is 700, so bold figures are
    a little lighter than Atkinson Hyperlegible Bold.

## Rules

- No cookies, no prices but the three "From" lines (17l) and those under `products` in `content/prices.json`,
  no ratings or testimonials, and nothing fetched from anyone else's server (the fonts are our own files) but one: Cloudflare Web Analytics' beacon (17m), exactly as Cloudflare
  gave it, just before `</body>` in `templates/base.html`, so every page has it once. It counts visits without cookies
  and stores nothing on the visitor's device; its token is public by design. No other script from anywhere else. Our
  own JavaScript is the debt calculator (17j), on `/debt-snowball-vs-avalanche/` only, and since then the Making Tax
  Digital checker (17s) and the savings challenge calculator (17zb), on their own pages, and the January Sale's end
  date (17zl): plain JavaScript from this site, no libraries, and it saves and sends nothing (no cookies, no storage, no requests). Each page's
  Content-Security-Policy lets it load only this site's files and Cloudflare's beacon, connect only to Cloudflare's
  analytics, and refuses any form submission, and its fields have no names, so nothing typed can leave the browser.
  The test browser blocks the beacon, so the tests never fetch it or count a visit. A
  guide section with a `calculator` gets it; the tests fail on a script anywhere else.
- Walkthrough videos (17x): a guide with a `video` (its YouTube id, its title exactly as on YouTube, its length as
  `PT1M47S`, when YouTube Studio says it went up, with its time zone, such as `2026-12-14T20:53:00+00:00` (17y: the
  build refuses one without), and its cover's name) shows it straight after its answer, under "Watch it in two
  minutes". On load there's only our own cover (`assets/img/video/<cover>.webp` and `-640.webp`, from
  `tools/prepare_assets.py --images … --videos`) and a play button; nothing at all comes from YouTube until it's
  pressed. Then `assets/video.js` swaps in an iframe from `www.youtube-nocookie.com` and moves the focus to it. The
  page's Content-Security-Policy is the calculator's, with `frame-src https://www.youtube-nocookie.com` in place of
  `'none'`, and its structured data adds a VideoObject. A "Watch on YouTube" link under it works without JavaScript.
  `tests/test_videos_17x.py` holds all of this. About's privacy paragraph says so too.
- Questions and answers (17z): in an answer (`a`), a blank line (`\n\n`) starts a new paragraph, and a question with an
  `id` can be linked to from its own page, as `[the questions below](#how-long-does-probate-take)`. The structured data
  carries the same words. Each address an answer links to is also in the page's `sources`, with the day it was checked.
- Headings on a phone (17x): below 520 px, headings balance their lines, and `build.keep_hyphenated_words` keeps a
  hyphenated word in a heading whole ("20-minute" never ends a line at its hyphen), and "check-in" in a table's cell
  (17zf1); at 520 px and wider nothing changes.
- Structured data (17j): every page carries the Organization (name, site, logo, and `sameAs` the shop, Instagram and
  Pinterest); each guide adds an Article with its h1 as the headline and its published and reviewed dates, its
  author (17l: the person in its byline, with About as his page; the shop is the publisher), its breadcrumb and its
  questions and answers. The tests parse each page's JSON-LD and check it against the page.
- Titles are 60 characters or fewer (17a), every one: the build refuses a longer one. Links to other sites (Etsy, Instagram, Pinterest and the official sources) are
  plain links.
- The site sets no cookies. Cloudflare Web Analytics counts which pages are read (17m), and GitHub, as the host,
  logs visitors' IP addresses for security; About's Privacy section says both, in HQ's words. Its source is with the paragraph in `content/pages/about.json` (GitHub Docs, "What is GitHub Pages?", Data
  collection, checked 2 December 2026).
- Only live products, and only facts that have been checked against an official source, each with its link and date.
- Nothing private: no customer files, master or copy links, personal details, keys or tokens. The one email
  address anywhere is the shop's, in `site.json`, and the one personal name is in About's "Who we are" and (17l) each
  guide's byline and author, in exactly the forms HQ gave; the story is signed with the first name only. The tests
  check.
- One look: every button is the brand's green (a family's colour is only the thin band on top of its card); the
  header, every section and the footer share one container, 1180 px at its widest; a guide's lines are 75 characters
  or fewer; space comes from one scale (8, 16, 24, 32, 48, 64 px). Below 520 px a card is one to a row with its
  picture on top at the card's full width; from there cards sit two across, then four. Under 600 px a card's picture
  is a 2:1 strip from its top-left corner (17f), so a phone's page is shorter; wider, it's the whole 4:3 picture.
- Every page weighs 300 KB or less with its fonts and the heaviest pictures a screen could ask for. The home page
  is held to that for what loads before any scrolling: it has a picture for every product, each loads only as it's
  scrolled to, and each is held to its own size (16 KB at most; 17l: 30 KB for a phone's 3x file; 17zd: 45 KB for the
  Savings Challenge Tracker's, whose small figures were fuzzy in 30), so the whole page grows by one picture a product.
- Every word's colour meets WCAG AA (4.5 to 1, or 3 to 1 for large text) against what it really sits on, measured
  in the headless browser on every page (17l).

## Moving the savings pages to 2028

In November 2027, change these together (17zc). A test fails if a savings page, a page in `content/pages/` or the charts'
code says 2027 and isn't named here.

**2028 is a leap year.** Every date from 29 February is a day later in the count, and the 1p challenge can be 365 days
(1 January to 30 December, £667.95) or 366 (to 31 December, £671.61). HQ decides which first: £667.95, £3.65, £108.50, the
month totals and "365 days" all follow from it, on the page, in the chart and in the calculator (`count: 365`).

1. `tools/chart_words.py`: `YEAR` and `DAYS`, and each chart's file names, titles and opening lines. The month totals, the
   weekly table and its dates are worked out from these. The PDFs' names have the year in them, so keep the 2027 files in
   `assets/charts/` for anyone with an old link.
2. `tools/make_chart.py`: the headings on two share pictures (`SHARES`). Then run it to make the charts, the share
   pictures and the small pictures again.
   Then the pictures on the charts' own pages (17zk): in the 1p and 52-week pages' `picture`, change the file's name
   (`free-1p-savings-challenge-chart-2027` and `free-52-week-savings-challenge-chart-2027`) and the year in its words, run
   `tools/make_chart_pictures.py`, and delete the 2027 files from `assets/img/charts/`.
3. `content/pages/1p-savings-challenge.json`: the title, description, heading, "In short", the calculator's opening date
   (`opens`) and its no-JavaScript line, "Starts (2027)" on the weekly table, the first question's answer, the share
   picture's description, and the 2027 pack's line and listings. With no year on them but fixed to 2027's calendar: the
   figures in "How it adds up", "The catch" and the questions, and "Day 365" on the bigger steps' table.
4. `content/pages/52-week-savings-challenge.json`: the title, description, heading, the calculator's opening date, "Friday
   1 January 2027" and "Starts (2027)" on the week-by-week table, the Friday question (1 January 2028 is a Saturday), the
   share picture's description, and the 2027 pack's line and listings. With no year on them but fixed to 2027's calendar:
   £15 and £210 in the "paid monthly" answer.
5. `content/pages/100-day-savings-challenge.json`: "Start on 1 January 2027 and you'll finish on 10 April" (9 April in
   2028). Its chart has no year.
6. `content/guides/savings-challenges.json`: the title, description, trail, heading, answer, the 1p line's 365 days, the
   heading and the £2,027 row of "at a glance" (£2,028 is £169 every month, December too), "A monthly savings challenge",
   "Small challenges to join in January" (17zh: Fiver Friday's 53 Fridays and £265 are 52 and £260 in 2028, and £1 a day
   to Christmas Eve is £359, not £358),
   the £2,027 goal, the daily question, the video (its title says 2027) and the pack in "Want it to add up for you?". Its checklist PDF is then made again.
7. `content/guides/money.json`: the 2027 pack and the 1p chart's line, both under savings.
8. `content/pages/habit-tracker.json` (17zj): the title, and "January 2027" under the chart's buttons. Its chart has no year.
9. `content/pages/home.json`: the New Year line if it's there, the 52-week chart's line and the 2027 pack in the
   table.
10. The tests that hold these words and dates: `tests/test_chart.py`, `tests/test_savings_17zb.py`,
   `tests/test_savings_17zf.py`, `tests/test_savings_17zg.py`, `tests/test_savings_17zh.py`, `tests/test_habit_17zj.py` and
   `tests/js/savings-calculator.test.js`.
