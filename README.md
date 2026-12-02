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
that made them; a test fails if either is out of date. The build never touches `docs/CNAME`, which GitHub writes when
the custom domain is set.

## Publishing

GitHub Pages serves `main` → `/docs` (Settings → Pages → Build and deployment). The site's only `robots.txt` is
`docs/robots.txt`, which the build writes: it asks crawlers to stay away until `launched` is `true` in `site.json`.

The site doesn't launch while a source still links to a home page in place of its exact page. `SOURCES-TODO.md` lists
the ones left, and a test fails if `launched` is `true` while any remain.

## Where things are

- `site.json`: the address, whether the site is launched (until then every page says `noindex` and `robots.txt` asks
  crawlers to stay away), the trader details shown on About (an empty value hides its line), and the Instagram and
  Pinterest addresses shown in every page's footer (an empty value hides its link).
- `links.json`: every Etsy address, by key. Content names links by key (`[See it on Etsy](etsy:register-personal)`),
  never by a typed address.
- `content/products.json`: one entry per live product. Adding a product is one entry here plus its picture.
- `content/guides/*.json`: one file per guide. `content/pages/*.json`: Home, About and the not-found page. A source
  that names a page to search for lists the pages it `needs`; one whose home page is the right address is marked
  `"home_page_is_source": true`. A source's `checked` date is when its fact was read, and the page shows it;
  `address_confirmed` is when its exact address was opened and confirmed, and isn't shown.
- `assets/`: the stylesheet, the logo and icons, the share picture and the product pictures. `tools/prepare_assets.py`
  makes the pictures from the brand files and the main listing images (it needs Pillow; the build doesn't).

## Rules

- No JavaScript, no cookies, no trackers, no requests to anyone else's server, no prices, no ratings or testimonials.
  Links to other sites (Etsy, Instagram, Pinterest and the official sources) are plain links.
- The site collects nothing itself, but GitHub, as the host, logs visitors' IP addresses for security, and About says
  so. Its source is with the paragraph in `content/pages/about.json` (GitHub Docs, "What is GitHub Pages?", Data
  collection, checked 2 December 2026).
- Only live products, and only facts that have been checked against an official source, each with its link and date.
- Nothing private: no customer files, master or copy links, personal details, keys or tokens. The tests check.
