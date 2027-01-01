"""Make the site's pictures from the brand files, the main listing images and renders of our own pages: run once, and
again when a picture changes. It needs Pillow (pip install pillow); the site build itself (build.py) uses only the
standard library.

    python tools/prepare_assets.py --images "<the Brew & Paper images folder>" --brand "<brew-and-paper>/brand"
        --pages "<the If Anything Happens File's page previews>"

    python tools/prepare_assets.py --images "<the Brew & Paper images folder>" --only debt-payoff-tracker

The second form (prompt 17e) is for a new product: add its main listing image to PICTURES below (or, for a
spreadsheet or PDF file whose listing picture isn't on the wooden table, its clean renders to SCREENS or
PAGES_ON_TABLE, 17l; or a picture HQ has already made in a card's shape to CARD_SHAPED, 17zd), and `--only` makes that
card's pictures and leaves every other file as it is.

Writes into assets/:
- img/cards/<key>.webp, <key>-2x.webp and <key>-3x.webp: each product's card picture (prompt 17d; 17l, the 3x file).
  It is the preview part of the product's main listing image, the pages or screens, without the coloured band and its
  headline, as a 4:3 picture 280 px wide and again at 560 and 840 px for sharp screens. One look for each kind of
  product (17l): a spreadsheet on a tablet and a phone on the wooden table (17zd: or, for the three in CARD_SHAPED,
  its own figures large on slate blue, as on its new listing picture), a PDF file's pages on the wooden table, a
  printable's illustrated pages fanned on cream. A spreadsheet in SCREENS or a PDF file in PAGES_ON_TABLE is put on
  the table here, from clean renders (tools/render_screens.py);
- img/hero.webp, hero-2x.webp and hero-3x.webp: the home page's picture, drawn here from real renders: the What
  Exists Register's Summary on a drawn laptop, big enough to read on a desktop, with no column letters, row numbers,
  gridlines or sheet tabs (17l), and two pages of the If Anything Happens File fanned behind. No scene, no words added,
  and a clear background so it sits on the page's own colour (the page draws its shadow);
- logo.svg, icon.svg and logo-512.png from the brand's logo files (Bottle Green, version 1.1). The logo's numbers are
  rounded to two decimal places on the way, which changes nothing you can see and takes two thirds off its size;
- favicon.ico (16, 32 and 48 px, drawn straight at those sizes by the brand) and apple-touch-icon.png;
- og.png, the social-share picture: 1200 x 630, Paper, the logo, the tagline and the shop's address, drawn here in the
  brand's fonts (Fraunces and Atkinson Hyperlegible, both SIL Open Font License); and og-home.png (17l), the home
  page's, with its hero beside the logo and the home page's heading.
- img/video/<name>.webp and <name>-640.webp (17x): each walkthrough video's cover, the same 1280 x 720 picture that's
  on YouTube, at 1280 and 640 px wide. `--videos` makes these and nothing else:

    python tools/prepare_assets.py --images "<the Brew & Paper images folder>" --videos

- img/covers/<name>.webp, -2x.webp and -3x.webp (17ze): the two example covers on the page for professionals, whole,
  and og-for-professionals.png, its share picture, from the same two. The practices on them are made up: never use a
  real practice's cover, name or logo. `--covers` makes these and nothing else:

    python tools/prepare_assets.py --images "<the Brew & Paper images folder>" --brand "<brew-and-paper>/brand" --covers

Every picture is squeezed to a size in bytes, so the home page stays inside its 300 KB budget even when a sharp screen
asks for every 3x file. Paths below are relative to the folders given, so nothing about the computer they came from is
in this public repo.
"""

import argparse
import re
import shutil
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
MAIN = "etsy-shop/main-images_2026-11-23"
# each product's main listing image (the first picture on its listing, the newest version of it)
PICTURES = {
    "if-anything-happens-file": f"{MAIN}/bp_iahf_img1_hero_v3.jpg",
    "register-and-file-set": f"{MAIN}/bp_bundle_img1_hero_v3.jpg",
    "emergency-information-card": "emergency-card/listing/bp_ecard_img1_hero_v1.png",
    "medication-tracker": "medication-tracker/listing/bp_med_img1_hero_v1.png",
    "debt-payoff-tracker": "debt-tracker/listing/bp_debt_img1_hero_v1.png",
    "savings-challenge-pack": "savings-pack/listing/bp_pack_img1_hero_v4.png",
    "debt-payoff-colouring-pack": "debt-pack/listing/bp_debtpack_img1_hero_v1.png",
    "subscription-sort-out": "subscription-sort-out/listing/bp_sub_img1_hero_v1.png",
}
# 17l: a spreadsheet whose listing picture isn't on the wooden table: the Debt Payoff Tracker's listing picture, its
# tablet and phone showing this product instead, from clean renders (tools/render_screens.py). Each screen's corners
# (left, top, right, bottom), measured in that picture
DEVICES = "debt-tracker/listing/bp_debt_img1_hero_v1.jpg"
TABLET, PHONE = (438, 248, 1352, 905), (1482, 305, 1764, 801)
SCREENS = {
    "what-exists-register": ("website-screens/register-summary-tablet.png", "website-screens/register-bank-phone.png"),
    "book-tracker": ("website-screens/books-dashboard-tablet.png", "website-screens/books-library-phone.png"),
    "habit-tracker": ("website-screens/habits-january-tablet.png", "website-screens/habits-year-phone.png"),    # 17zj
    "wedding-planner": ("website-screens/wedding-budget-tablet.png", "website-screens/wedding-guests-phone.png"),
    "paycheck-budget": ("website-screens/paycheck-bills-tablet.png", "website-screens/paycheck-calendar-phone.png"),   # 17zl
    "meal-planner": ("website-screens/meals-week-tablet.png", "website-screens/meals-shopping-phone.png"),      # 17zm
}
# 17l: a PDF file whose listing picture has its pages on cream: the If Anything Happens File's listing picture, its
# three pages showing this product's instead, in the photo's own light. Each page's left, top and right, measured in
# that picture, and the row where its band starts. A US Letter page is a little wider than the A4 one it covers, so it
# gets its own soft shadow on the table
TABLE = f"{MAIN}/bp_iahf_img1_hero_v3.jpg"
SPOTS, BAND = ((124, 469, 682), (726, 469, 1281), (1323, 469, 1877)), 1210
PAGES_ON_TABLE = {
    "if-anything-happens-file-us": ("website-screens/iahf-us-open-this-first.png", "website-screens/iahf-us-cover.png",
                                    "website-screens/iahf-us-bank.png"),
    "later-life-move-planner": ("later-life-move/v1.1/pages/later-life-move_v1.1_open-this-first.png",      # 17zg
                                "later-life-move/v1.1/pages/later-life-move_v1.1_cover.png",
                                "later-life-move/v1.1/pages/later-life-move_v1.1_example_room-by-room.png"),
}
# 17zd: a picture already in a card's shape (4:3, with no band or headline), used whole: its file, and the most bytes its
# 3x file may take. The tracker's penny a day figures are fuzzy in 30 KB, so its 3x file may take 45 KB
CARD_SHAPED = {
    "money-kit": ("website-cards/website-card_money-kit_2026-12-23.png", 30_000),
    "savings-challenge-tracker": ("website-cards/website-card_savings-challenge-tracker_2026-12-23.png", 45_000),
    "simple-budget": ("website-cards/website-card_simple-budget_2026-12-23.png", 30_000),
}
CARD = (280, 210)                    # 4:3, the width of a card when four sit side by side
SCALES = (1, 2, 3)                   # 17l: and two and three times each way, so a phone's sharp screen gets a sharp one
CARD_BYTES, CARD_2X_BYTES, CARD_3X_BYTES = 7_000, 16_000, 30_000
SUMMARY = "website-screens/register-summary-laptop.png"     # 17l: the register's Summary, Tab to Last checked, clean
HERO = (560, 440)
HERO_BYTES, HERO_2X_BYTES, HERO_3X_BYTES = 30_000, 64_000, 110_000
# 17x: each walkthrough's cover (the guide's "video" in content/guides/*.json names it), from the YouTube covers
VIDEO_COVERS = {
    "debt-payoff-tracker": "youtube/v4-thumbnails/01_debt-payoff-tracker_thumbnail_v4.png",
    "savings-challenge-tracker": "youtube/v4-thumbnails/02_savings-challenge-tracker_thumbnail_v4.png",
    "money-kit-uk": "youtube/v4-thumbnails/03_money-kit-uk_thumbnail_v4.png",
}
VIDEO_WIDTHS = {1280: 90_000, 640: 32_000}     # each cover's widths, and the most bytes each may take
# 17ze: the page for professionals' two example covers, A4 pages with made-up practices on them
COVERS = {"wide-logo": "cobranded/listing/bp_cobranded_example-1_wide-logo_cover_300dpi.png",
          "name-only": "cobranded/listing/bp_cobranded_example-4_name-only_cover_300dpi.png"}
COVER, COVER_BYTES = (264, 373), (9_000, 20_000, 34_000)
PROFESSIONALS_HEADING = "A calm file to give your clients, with your name on the cover"     # the page's h1
PAPER, INK, GREEN, BREW = "#F6F1E7", "#22303A", "#2F5D50", "#B07A45"
HOME_HEADING = "Calm spreadsheets and printables for life admin and money"      # 17l: og-home.png's words


def squeeze(image: Image.Image, target: Path, limit: int) -> int:
    """Save as WebP at the best quality that fits the limit."""
    for quality in range(86, 20, -3):
        image.save(target, "WEBP", quality=quality, method=6, alpha_quality=100, exact=True)
        if target.stat().st_size <= limit:
            return target.stat().st_size
    raise ValueError(f"{target.name} won't fit in {limit:,} bytes")


def band_top(image: Image.Image) -> int:
    """Where a listing picture's coloured band starts: going up from the bottom, the last row whose two edges are still
    the band's colour (its words never reach the edges)."""
    px = image.load()
    width, height = image.size
    band = px[5, height - 5]
    xs = list(range(2, 40, 4)) + list(range(width - 40, width - 2, 4))
    y = height - 5
    while y > 0 and all(max(abs(px[x, y][i] - band[i]) for i in range(3)) <= 16 for x in xs):
        y -= 1
    return y + 1


def card(image: Image.Image, folder: Path, key: str) -> list[int]:
    """The preview part of a listing picture, above its band, as a 4:3 picture from its middle."""
    image = image.convert("RGB")
    top = band_top(image)
    if not 0.5 * image.height < top < 0.75 * image.height:
        raise ValueError(f"{key}: its picture's band starts at row {top}, which doesn't look right")
    width = round(top * CARD[0] / CARD[1])
    left = (image.width - width) // 2
    return card_files(image.crop((left, 0, left + width, top)), folder, key)


def whole_card(images: Path, folder: Path, key: str) -> list[int]:
    """A picture already in a card's shape, whole (17zd)."""
    source, largest = CARD_SHAPED[key]
    image = Image.open(images / source).convert("RGB")
    if image.width * CARD[1] != image.height * CARD[0]:
        raise ValueError(f"{source} is {image.size}, not 4:3")
    return card_files(image, folder, key, largest)


def card_files(preview: Image.Image, folder: Path, key: str, largest: int = CARD_3X_BYTES) -> list[int]:
    """The card's picture at 1x, 2x and 3x (17l), each squeezed to its own size."""
    limits = dict(zip(SCALES, (CARD_BYTES, CARD_2X_BYTES, largest)))
    return [squeeze(preview.resize((CARD[0] * k, CARD[1] * k), Image.LANCZOS),
                    folder / f"{key}{'' if k == 1 else f'-{k}x'}.webp", limits[k]) for k in SCALES]


def on_screen(plate: Image.Image, shot: Image.Image, screen: tuple[int, int, int, int], radius: int) -> None:
    """A clean render on a device's screen in a photo (17l): as wide as the screen, from its top-left corner, as a tab
    opens; a short render has empty white cells under it, as a sheet does."""
    left, top, right, bottom = screen
    width, height = right - left, bottom - top
    shot = shot.convert("RGB")
    scaled = shot.resize((width, round(shot.height * width / shot.width)), Image.LANCZOS)
    face = Image.new("RGB", (width, height), "white")
    face.paste(scaled.crop((0, 0, width, min(height, scaled.height))), (0, 0))
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=255)
    plate.paste(face, (left, top), mask)


def devices(images: Path, key: str) -> Image.Image:
    """A spreadsheet's tablet and phone on the wooden table (17l)."""
    plate = Image.open(images / DEVICES).convert("RGB")
    tablet, phone = SCREENS[key]
    on_screen(plate, Image.open(images / tablet), TABLET, radius=10)
    on_screen(plate, Image.open(images / phone), PHONE, radius=14)
    return plate


def lit(page: Image.Image, old: Image.Image, paper: tuple[int, int, int]) -> Image.Image:
    """A page in the light the photo's own page was in: that page's paper without its words (the brightest pixels
    near each point, blurred), as a share of the new page's paper colour, laid over the new page."""
    soft = old.filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.GaussianBlur(30)).resize(page.size, Image.BICUBIC)
    light = [b.point(lambda v, p=p: min(255, round(v * 255 / p))) for b, p in zip(soft.split(), paper)]
    return Image.merge("RGB", [ImageChops.multiply(c, f) for c, f in zip(page.split(), light)])


def pages_on_table(images: Path, key: str) -> Image.Image:
    """A PDF file's three pages on the wooden table (17l). Each covers the page the photo had there; one wider than it
    (US Letter over A4) gets a soft shadow of its own. Nothing is drawn over the band."""
    plate = Image.open(images / TABLE).convert("RGB")
    for (left, top, right), source in zip(SPOTS, PAGES_ON_TABLE[key]):
        page = Image.open(images / source).convert("RGB")
        paper = page.getpixel((page.width // 2, 4))
        old = plate.crop((left, top, right, BAND))
        width = max(right - left, -(-(BAND - top + 4) * page.width // page.height))   # tall enough to reach the band
        height = round(page.height * width / page.width)
        x, y = left - (width - (right - left)) // 2, top - (2 if width > right - left else 0)
        if width > right - left:
            shadow = Image.new("L", plate.size, 0)
            ImageDraw.Draw(shadow).rectangle((x + 2, y + 5, x + width + 1, BAND), fill=90)
            shadow = shadow.filter(ImageFilter.GaussianBlur(8))
            plate = Image.composite(Image.new("RGB", plate.size, (70, 45, 25)), plate, shadow)
        shown = page.resize((width, height), Image.LANCZOS).crop((0, 0, width, BAND - y))
        plate.paste(lit(shown, old, paper), (x, y))
    return plate


def lay(canvas: Image.Image, layer: Image.Image, blur: float, offset: int, strength: int) -> None:
    """Put a layer on the canvas, with its soft shadow on whatever is already under it. The shadow never spills onto
    the clear background: a half-clear shadow squeezes badly, and the page draws the outer one itself (site.css)."""
    alpha = layer.getchannel("A")
    soft = Image.new("L", layer.size, 0)
    soft.paste(alpha.point(lambda a: a * strength // 255).filter(ImageFilter.GaussianBlur(blur)), (0, offset))
    under = ImageChops.multiply(soft, canvas.getchannel("A"))
    dark = Image.new("RGBA", layer.size, (34, 48, 58, 255))
    dark.putalpha(under)
    canvas.alpha_composite(dark)
    canvas.alpha_composite(layer)


def hero(images: Path, pages: Path, k: int) -> Image.Image:
    """The home page's picture at k times its size: two pages of the file fanned behind a laptop showing the register's
    Summary. 17l: the laptop is nearly the picture's width, and its screen shows the Summary's first three columns,
    clean, so the words can be read on a desktop. Everything on the pages and the screen is a real render; only the
    laptop is drawn."""
    w, h = HERO[0] * k, HERO[1] * k
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    def page(name: str, height: int, angle: float, centre: tuple[int, int]) -> None:
        sheet = Image.open(pages / name).convert("RGB")
        sheet = sheet.resize((round(sheet.width * height * k / sheet.height), height * k), Image.LANCZOS)
        ImageDraw.Draw(sheet).rectangle((0, 0, sheet.width - 1, sheet.height - 1), outline="#DCD3C3", width=k)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        turned = sheet.convert("RGBA").rotate(angle, resample=Image.BICUBIC, expand=True)
        layer.alpha_composite(turned, (centre[0] * k - turned.width // 2, centre[1] * k - turned.height // 2))
        lay(canvas, layer, 7 * k, 4 * k, 80)

    page("file_p02.png", 300, -8, (138, 168))        # "For my family: open this first"
    page("file_p01.png", 300, 7, (424, 160))         # the cover

    # the laptop: a lid with the screen in it, and the base's front edge
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    lid = (28 * k, 96 * k, 532 * k, 410 * k)
    draw.rounded_rectangle(lid, radius=14 * k, fill=INK)
    screen = (40 * k, 108 * k, 520 * k, 394 * k)
    sw, sh = screen[2] - screen[0], screen[3] - screen[1]
    shot = Image.open(images / SUMMARY).convert("RGB")
    face = Image.new("RGB", (sw, sh), "white")                      # the sheet's empty cells to the right
    scaled = shot.resize((round(shot.width * (sh - 8 * k) / shot.height), sh - 8 * k), Image.LANCZOS)
    face.paste(scaled, (6 * k, 4 * k))
    layer.paste(face, screen[:2])
    draw.rounded_rectangle((6 * k, 410 * k, 554 * k, 426 * k), radius=7 * k, fill="#C9CFD3")
    draw.rounded_rectangle((6 * k, 410 * k, 554 * k, 414 * k), radius=2 * k, fill="#AEB6BB")
    draw.rounded_rectangle((235 * k, 410 * k, 325 * k, 417 * k), radius=3 * k, fill="#98A1A7")
    lay(canvas, layer, 9 * k, 6 * k, 110)
    return canvas


def slim_svg(source: Path, target: Path) -> None:
    """Copy an SVG with its long decimals rounded to two places (a hundredth of a unit in a 733-unit drawing)."""
    text = source.read_text(encoding="utf-8")
    text = re.sub(r"-?\d+\.\d{3,}", lambda m: f"{float(m.group(0)):.2f}".rstrip("0").rstrip("."), text)
    target.write_text(text, encoding="utf-8", newline="\n")


def share_picture(brand: Path, target: Path) -> None:
    fonts = brand / "fonts"
    img = Image.new("RGB", (1200, 630), PAPER)
    draw = ImageDraw.Draw(img)
    logo = Image.open(brand / "logo" / "png" / "brew-and-paper_logo_green.png").convert("RGBA")
    logo.thumbnail((760, 220))
    img.paste(logo, ((1200 - logo.width) // 2, 150), logo)
    heading = ImageFont.truetype(str(fonts / "Fraunces-Variable.ttf"), 58)
    body = ImageFont.truetype(str(fonts / "AtkinsonHyperlegible-Regular.ttf"), 34)
    for text, font, y, colour in (("Life admin, one brew at a time.", heading, 410, INK),
                                  ("brewandpaper.co.uk", body, 505, GREEN)):
        width = draw.textlength(text, font=font)
        draw.text(((1200 - width) / 2, y), text, font=font, fill=colour)
    draw.rectangle((0, 610, 1200, 630), fill=GREEN)
    img.save(target, optimize=True)


def home_share_picture(brand: Path, picture: Image.Image, target: Path, title: str = HOME_HEADING) -> None:
    """og-home.png (17l): the home page's share picture, 1200 x 630 in og.png's style: Paper, the logo, the home page's
    heading and the site's address on the left, its hero on the right, and the green line along the foot."""
    fonts = brand / "fonts"
    img = Image.new("RGB", (1200, 630), PAPER)
    draw = ImageDraw.Draw(img)
    logo = Image.open(brand / "logo" / "png" / "brew-and-paper_logo_green.png").convert("RGBA")
    logo.thumbnail((420, 120))
    img.paste(logo, (64, 70), logo)
    heading = ImageFont.truetype(str(fonts / "Fraunces-Variable.ttf"), 50)
    wanted = {"Weight": 600, "Optical Size": 36, "Softness": 0, "Wonky": 0}    # the site's headings (prepare_fonts.py)
    heading.set_variation_by_axes([wanted.get(a["name"].decode() if isinstance(a["name"], bytes) else a["name"],
                                              a["default"]) for a in heading.get_variation_axes()])
    body = ImageFont.truetype(str(fonts / "AtkinsonHyperlegible-Regular.ttf"), 30)
    words, lines = title.split(), [""]
    for word in words:                                  # the heading, wrapped to the left half
        trial = f"{lines[-1]} {word}".strip()
        if draw.textlength(trial, font=heading) > 500 and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = trial
    y = 240
    for line in lines:
        draw.text((64, y), line, font=heading, fill=GREEN)
        y += 62
    draw.text((64, y + 24), "brewandpaper.co.uk", font=body, fill=GREEN)
    hero_picture = picture.copy()
    hero_picture.thumbnail((620, 500))
    img.paste(hero_picture, (1200 - hero_picture.width - 30, (610 - hero_picture.height) // 2 + 10), hero_picture)
    draw.rectangle((0, 610, 1200, 630), fill=GREEN)
    img.save(target, optimize=True)


def covers(images: Path, brand: Path) -> None:
    """17ze: the two example covers at 1x, 2x and 3x, and the page's share picture with both side by side."""
    folder = ASSETS / "img" / "covers"
    folder.mkdir(parents=True, exist_ok=True)
    pair = Image.new("RGBA", (590, 408), (0, 0, 0, 0))
    for n, (name, source) in enumerate(COVERS.items()):
        page = Image.open(images / source).convert("RGB")
        for k, limit in zip(SCALES, COVER_BYTES):
            target = folder / f"{name}{'' if k == 1 else f'-{k}x'}.webp"
            size = squeeze(page.resize((COVER[0] * k, COVER[1] * k), Image.LANCZOS), target, limit)
            print(f"{target.name}: {size:,} bytes")
        small = page.resize((286, 404), Image.LANCZOS)
        ImageDraw.Draw(small).rectangle((0, 0, 285, 403), outline="#DCD3C3", width=2)
        pair.paste(small, (n * 304, 2))
    home_share_picture(brand, pair, ASSETS / "og-for-professionals.png", PROFESSIONALS_HEADING)
    print("og-for-professionals.png written")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--brand", type=Path)
    parser.add_argument("--pages", type=Path,
                        help="the folder of the If Anything Happens File's page previews (file_p01.png, file_p02.png)")
    keys = sorted(PICTURES | SCREENS | PAGES_ON_TABLE | CARD_SHAPED)
    parser.add_argument("--only", nargs="+", metavar="KEY", choices=keys,
                        help="make these products' card pictures and nothing else")
    parser.add_argument("--videos", action="store_true", help="make the walkthrough videos' covers and nothing else")
    parser.add_argument("--covers", action="store_true",
                        help="with --brand: make the page for professionals' covers and share picture only (17ze)")
    parser.add_argument("--hero", action="store_true",
                        help="with --brand and --pages: make the home page's pictures and its share picture only")
    args = parser.parse_args()
    cards = ASSETS / "img" / "cards"

    def make(key: str) -> None:
        if key in CARD_SHAPED:
            sizes = whole_card(args.images, cards, key)
        elif key in SCREENS:
            sizes = card(devices(args.images, key), cards, key)
        elif key in PAGES_ON_TABLE:
            sizes = card(pages_on_table(args.images, key), cards, key)
        else:
            sizes = card(Image.open(args.images / PICTURES[key]), cards, key)
        print(f"{key}: {', '.join(f'{s:,}' for s in sizes)} bytes")

    def heroes() -> None:
        for k, limit in zip(SCALES, (HERO_BYTES, HERO_2X_BYTES, HERO_3X_BYTES)):
            name = f"hero{'' if k == 1 else f'-{k}x'}.webp"
            picture = hero(args.images, args.pages, k)
            print(f"{name}: {squeeze(picture, ASSETS / 'img' / name, limit):,} bytes")
        home_share_picture(args.brand, hero(args.images, args.pages, 2), ASSETS / "og-home.png")
        print("og-home.png written")

    if args.videos:                             # 17x
        folder = ASSETS / "img" / "video"
        folder.mkdir(parents=True, exist_ok=True)
        for name, source in VIDEO_COVERS.items():
            cover = Image.open(args.images / source).convert("RGB")
            if cover.size != (1280, 720):
                raise ValueError(f"{source} is {cover.size}, not 1280 x 720")
            for width, limit in VIDEO_WIDTHS.items():
                target = folder / (f"{name}.webp" if width == 1280 else f"{name}-{width}.webp")
                picture = cover if width == 1280 else cover.resize((width, width * 9 // 16), Image.LANCZOS)
                print(f"{target.name}: {squeeze(picture, target, limit):,} bytes")
        return
    if args.covers:                             # 17ze
        if not args.brand:
            parser.error("--covers needs --brand")
        covers(args.images, args.brand)
        return
    if args.only:
        for key in args.only:
            make(key)
        return
    if not (args.brand and args.pages):
        parser.error("--brand and --pages are needed unless --only names the cards to make")
    if args.hero:
        heroes()
        return
    if cards.exists():
        shutil.rmtree(cards)
    cards.mkdir(parents=True)
    for key in keys:
        make(key)
    heroes()
    logo = args.brand / "logo"
    slim_svg(logo / "svg" / "brew-and-paper_logo_green.svg", ASSETS / "logo.svg")
    shutil.copyfile(logo / "svg" / "brew-and-paper_icon-square_green.svg", ASSETS / "icon.svg")
    shutil.copyfile(logo / "png" / "brew-and-paper_icon_green_512.png", ASSETS / "logo-512.png")
    icons = [Image.open(logo / "png" / f"brew-and-paper_icon-square_green_{n}.png").convert("RGBA") for n in (32, 48)]
    icons[0].save(ASSETS / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)], append_images=icons[1:])
    avatar = Image.open(logo / "png" / "brew-and-paper_avatar_500.png").convert("RGB")
    avatar.resize((180, 180), Image.LANCZOS).save(ASSETS / "apple-touch-icon.png", optimize=True)
    share_picture(args.brand, ASSETS / "og.png")
    print("assets written")


if __name__ == "__main__":
    main()
