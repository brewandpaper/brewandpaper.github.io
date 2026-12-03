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
button colours, the buttons of a row on one line, the width of the page and of a guide's lines, the home page's
height on a phone, which pictures a screen fetches, and what prints. It uses a browser already on the computer and
downloads nothing; where there is none those tests are skipped, and say so. `SITE_TEST_BROWSER` names one outright.

## Publishing

GitHub Pages serves `main` → `/docs` (Settings → Pages → Build and deployment). The site's only `robots.txt` is
`docs/robots.txt`, which the build writes: it asks crawlers to stay away until `launched` is `true` in `site.json`.

The site doesn't launch while a source still links to a home page in place of its exact page. `SOURCES-TODO.md` lists
the ones left, and a test fails if `launched` is `true` while any remain.

## Where things are

- `site.json`: the address, whether the site is launched (until then every page says `noindex` and `robots.txt` asks
  crawlers to stay away), the trader details shown on About and in every page's footer (an empty value drops out),
  and the Instagram and Pinterest addresses shown in every page's footer (an empty value hides its link).
  `about_photo` names a photo in `assets/img/` for About's "Who we are", with its words in `about_photo_alt`; its
  place is hidden while it's empty. Only ever a real photo: never a generated picture of a person.
- `links.json`: every Etsy address, by key. Content names links by key (`[See it on Etsy](etsy:register-personal)`),
  never by a typed address.
- `content/products.json`: one entry per live product, in the home page's sections (four to a section, so no card
  sits alone). Adding a product is one entry here, with its kicker (the words people search for, above its name), plus
  its two pictures in `assets/img/cards/`.
- `content/guides/*.json`: one file per guide. `content/pages/*.json`: Home, About and the not-found page. A source
  that names a page to search for lists the pages it `needs`; one whose home page is the right address is marked
  `"home_page_is_source": true`. A source's `checked` date is when its fact was read, and the page shows it;
  `address_confirmed` is when its exact address was opened and confirmed, and isn't shown.
- `assets/`: the stylesheet, the logo and icons, the share picture, the cards' pictures and the home page's.
  `tools/prepare_assets.py --images … --brand … --pages …` makes the pictures (it needs Pillow; the build doesn't):
  each card's is the preview part of its main listing image, without the headline band, cut to 4:3 at 280 px wide
  with a second file at twice the size (`<key>.webp` and `<key>-2x.webp`); the home page's is put together in code
  from real renders of the register and the file, with no words added.

## Rules

- No JavaScript, no cookies, no trackers, no requests to anyone else's server, no prices, no ratings or testimonials.
  Links to other sites (Etsy, Instagram, Pinterest and the official sources) are plain links.
- The site collects nothing itself, but GitHub, as the host, logs visitors' IP addresses for security, and About says
  so. Its source is with the paragraph in `content/pages/about.json` (GitHub Docs, "What is GitHub Pages?", Data
  collection, checked 2 December 2026).
- Only live products, and only facts that have been checked against an official source, each with its link and date.
- Nothing private: no customer files, master or copy links, personal details, keys or tokens. The one email
  address anywhere is the shop's, in `site.json`, and the one personal name is in About's "Who we are". The tests
  check.
- One look: every button is the brand's green (a family's colour is only the thin band on top of its card); the
  header, every section and the footer share one container, 1180 px at its widest; a guide's lines are 75 characters
  or fewer; space comes from one scale (8, 16, 24, 32, 48, 64 px). Every page weighs 300 KB or less with the
  heaviest pictures a screen could ask for.
