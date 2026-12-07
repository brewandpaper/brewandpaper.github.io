# Changelog

Changes to brewandpaper.co.uk, newest first. Prompts 17a to 17k are described in their commit messages.

## 7 December 2026: Cloudflare Web Analytics and the privacy note (prompt 17m)

- Every page loads Cloudflare Web Analytics' beacon, exactly as Cloudflare gave it, from the shared template, so we
  can see which pages are read. It sets no cookies and stores nothing on the visitor's device. The debt page's
  Content-Security-Policy allows its script and its one address, and nothing else new.
- About's Privacy section says so, in HQ's words, and its description no longer says the site has no trackers.
- Tests: one beacon on every page with our token, no other script from another website, and the old "no trackers or
  analytics" wording nowhere. The test browser blocks the beacon, so the tests never count a visit.

## 7 December 2026: into the 90s (prompt 17l)

- **The story.** Home has a "Why Brew & Paper" section under the facts strip, in HQ's words, signed "Dom", in a grid
  with room for a photo beside it later. About's "Who we are" starts with the same story, then the one-person-shop
  line; the tagline sentence is gone.
- **Bylines.** Every guide says "Written by" the owner, with a link to About, and when it was last reviewed, under
  its heading. Each guide's Article names him as its author (a Person); the shop stays the publisher.
- **The hero.** The heading is "Calm spreadsheets and printables for life admin and money", with "Life admin, one
  brew at a time" as a small label above it, and the home page's title is "Calm life admin and money templates |
  Brew & Paper". The picture is rebuilt from a clean render of the register's Summary (no column letters, row
  numbers, gridlines or tabs), readable at desktop width, at 1x, 2x and 3x. The heading is 2.8rem at most, so the
  facts strip still shows in a laptop's first screen.
- **From prices.** Each home section says its lowest price once ("From £7.99", "From £1", "From £1"), with "UK
  prices, as shown on Etsy." under the first, from `content/prices.json`. No card has a price.
- **Which one do I need?** The money section has its own table under its cards, each product linked to its listing.
- **Card pictures.** The Simple Budget's card is its listing's own tablet and phone on the wooden table. The What
  Exists Register and the Book Tracker are clean renders on the tablet and phone of the debt tracker's picture. The
  If Anything Happens File's US edition and the Later-Life Move Planner are their own pages on the wooden table.
  Every card has a 3x file (840 px), so a phone's sharp screen gets a sharp picture.
- **Free printable checklists.** Each guide has a one- or two-page checklist PDF in its own words (A4, or US Letter
  and US spelling for the US guide), linked from a "Print the free checklist (PDF)" button under the byline and in
  the routine's box. No sign-up and no tracking; one link, to the product's listing.
- **Small fixes.** The guides' label says "Written in the UK, works anywhere". A browser test checks every word's
  colour against what it sits on, on every page (WCAG AA). The home page's share picture shows the new hero.
