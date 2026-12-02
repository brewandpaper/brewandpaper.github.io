# brewandpaper.co.uk

The Brew & Paper website: a small static site with free guides, and links to our files on Etsy. GitHub Pages serves
`docs/` from `main`.

## Build and test

Python 3.11 or later, standard library only:

```
python build.py
python -m unittest discover -s tests -v
```

`build.py` turns `templates/` and `content/` into `docs/`. Commit `docs/` with the change that made it; a test fails if
`docs/` is out of date. The build never touches `docs/CNAME`, which GitHub writes when the custom domain is set.

## Publishing

GitHub Pages must serve `main` → `/docs` (Settings → Pages → Build and deployment). GitHub switches Pages on by itself
for a `<name>.github.io` repository and serves the repository's root until that is set, which shows this README in
place of the site. The `robots.txt` at the root asks crawlers to stay away in the meantime; once `/docs` is the source
it is no longer served, and `docs/robots.txt` (written by the build) takes over.

## Where things are

- `site.json`: the address, whether the site is launched (until then every page says `noindex` and `robots.txt` asks
  crawlers to stay away), and the trader details shown on About (an empty value hides its line).
- `links.json`: every Etsy address, by key. Content names links by key (`[See it on Etsy](etsy:register-personal)`),
  never by a typed address.
- `content/products.json`: one entry per live product. Adding a product is one entry here plus its picture.
- `content/guides/*.json`: one file per guide. `content/pages/*.json`: Home, About and the not-found page.
- `assets/`: the stylesheet, the logo and icons, the share picture and the product pictures. `tools/prepare_assets.py`
  makes the pictures from the brand files and the main listing images (it needs Pillow; the build doesn't).

## Rules

- No JavaScript, no cookies, no trackers, no requests to anyone else's server, no prices, no ratings or testimonials.
- Only live products, and only facts that have been checked against an official source, each with its link and date.
- Nothing private: no customer files, master or copy links, personal details, keys or tokens. The tests check.
