"""Make the site's pictures from the brand files, the main listing images and renders of our own pages: run once, and
again when a picture changes. It needs Pillow (pip install pillow); the site build itself (build.py) uses only the
standard library.

    python tools/prepare_assets.py --images "<the Brew & Paper images folder>" --brand "<brew-and-paper>/brand"
        --pages "<the If Anything Happens File's page previews>"

    python tools/prepare_assets.py --images "<the Brew & Paper images folder>" --only debt-payoff-tracker

The second form (prompt 17e) is for a new product: add its main listing image to PICTURES below, or a screenshot of
it and the part to cut to SCREENS (17f), and `--only` makes that card's two pictures and leaves every other file as it
is.

Writes into assets/:
- img/cards/<key>.webp and <key>-2x.webp: each product's card picture (prompt 17d). It is the preview part of the
  product's main listing image, the pages or screens, without the coloured band and its headline, as a 4:3 picture
  280 px wide and again at 560 px for sharp screens. A product in SCREENS (17f) has a screenshot of the product
  itself in place of a listing image, cut to the part HQ named;
- img/hero.webp and hero-2x.webp: the home page's picture, drawn here from real renders: the What Exists Register's
  Summary tab in Excel on a drawn laptop, with two pages of the If Anything Happens File fanned behind. No scene, no
  words added, and a clear background so it sits on the page's own colour (the page draws its shadow);
- logo.svg, icon.svg and logo-512.png from the brand's logo files (Bottle Green, version 1.1). The logo's numbers are
  rounded to two decimal places on the way, which changes nothing you can see and takes two thirds off its size;
- favicon.ico (16, 32 and 48 px, drawn straight at those sizes by the brand) and apple-touch-icon.png;
- og.png, the social-share picture: 1200 x 630, Paper, the logo, the tagline and the shop's address, drawn here in the
  brand's fonts (Fraunces and Atkinson Hyperlegible, both SIL Open Font License).

Every picture is squeezed to a size in bytes, so the home page stays inside its 300 KB budget even when a sharp screen
asks for every 2x file. Paths below are relative to the folders given, so nothing about the computer they came from is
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
# each product's main listing image (the first picture on its listing, the newest version of it). The Money Kit's is
# the US and Global edition's: the UK edition's has a "UK edition" badge over its preview, and the card is for both.
PICTURES = {
    "what-exists-register": f"{MAIN}/bp_register_img1_hero_v3.jpg",
    "if-anything-happens-file": f"{MAIN}/bp_iahf_img1_hero_v3.jpg",
    "register-and-file-set": f"{MAIN}/bp_bundle_img1_hero_v3.jpg",
    "if-anything-happens-file-us": "if-anything-happens-file/us-listing/bp_iahf-us_img1_hero_v1.png",
    "later-life-move-planner": "later-life-move/listing/bp_move_img1_hero_v1.png",
    "emergency-information-card": "emergency-card/listing/bp_ecard_img1_hero_v1.png",
    "medication-tracker": "medication-tracker/listing/bp_med_img1_hero_v1.png",
    "money-kit": f"{MAIN}/bp_moneykit_img1_hero_v4.jpg",
    "savings-challenge-tracker": f"{MAIN}/bp_tracker_img1_hero_v4.jpg",
    "debt-payoff-tracker": "debt-tracker/listing/bp_debt_img1_hero_v1.png",
    "savings-challenge-pack": "savings-pack/listing/bp_pack_img1_hero_v4.png",
    "debt-payoff-colouring-pack": "debt-pack/listing/bp_debtpack_img1_hero_v1.png",
    "subscription-sort-out": "subscription-sort-out/listing/bp_sub_img1_hero_v1.png",
}
# products whose card is cut from a screenshot of the product in Excel (17f): (screenshot, (left, top, width)), a
# 4:3 part from that corner. It starts under Excel's column letters (row 24), so the card's colour band sits on the
# sheet, not on a dark strip; the tiles' borders are inside it, and its foot falls where no words are cut
SCREENS = {
    "simple-budget": ("simple-budget/screens/uk_this-month_filled.png", (56, 24, 1461)),    # the four tiles, Money in
    "book-tracker": ("book-tracker/screens/excel_dashboard.png", (52, 24, 1237)),          # the tiles, Books by month
}
CARD = (280, 210)                    # 4:3, the width of a card when four sit side by side; the 2x file is twice each way
CARD_BYTES, CARD_2X_BYTES = 7_000, 16_000
SUMMARY = "register/screens/excel_summary.png"          # the register's Summary tab, as Excel shows it
HERO = (560, 440)
HERO_BYTES, HERO_2X_BYTES = 22_000, 47_000
PAPER, INK, GREEN, BREW = "#F6F1E7", "#22303A", "#2F5D50", "#B07A45"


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


def card(source: Path, folder: Path, key: str) -> tuple[int, int]:
    """The preview part of a listing picture, above its band, as a 4:3 picture from its middle."""
    image = Image.open(source).convert("RGB")
    top = band_top(image)
    if not 0.5 * image.height < top < 0.75 * image.height:
        raise ValueError(f"{source.name}: its band starts at row {top}, which doesn't look right")
    width = round(top * CARD[0] / CARD[1])
    left = (image.width - width) // 2
    preview = image.crop((left, 0, left + width, top))
    return card_files(preview, folder, key)


def screen_card(source: Path, part: tuple[int, int, int], folder: Path, key: str) -> tuple[int, int]:
    """A 4:3 part of a screenshot, from its left and top, `width` wide (17f)."""
    image = Image.open(source).convert("RGB")
    left, top, width = part
    height = round(width * CARD[1] / CARD[0])
    if left + width > image.width or top + height > image.height:
        raise ValueError(f"{source.name}: a {width} by {height} part from ({left}, {top}) runs off the picture")
    return card_files(image.crop((left, top, left + width, top + height)), folder, key)


def card_files(preview: Image.Image, folder: Path, key: str) -> tuple[int, int]:
    small = squeeze(preview.resize(CARD, Image.LANCZOS), folder / f"{key}.webp", CARD_BYTES)
    large = squeeze(preview.resize((CARD[0] * 2, CARD[1] * 2), Image.LANCZOS), folder / f"{key}-2x.webp", CARD_2X_BYTES)
    return small, large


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
    Summary tab. Everything on the pages and the screen is a real render; only the laptop is drawn."""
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

    page("file_p02.png", 330, -7, (150, 196))        # "For my family: open this first"
    page("file_p01.png", 330, 6, (404, 190))         # the cover

    # the laptop: a lid with the screen in it, and the base's front edge
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    lid = (88 * k, 150 * k, 472 * k, 404 * k)
    draw.rounded_rectangle(lid, radius=12 * k, fill=INK)
    screen = (98 * k, 160 * k, 462 * k, 388 * k)
    shot = Image.open(images / SUMMARY).convert("RGB")
    sw, sh = screen[2] - screen[0], screen[3] - screen[1]
    crop_w = 1460                                    # the sheet's own columns; the empty ones to the right are left out
    shot = shot.crop((0, 0, crop_w, round(crop_w * sh / sw))).resize((sw, sh), Image.LANCZOS)
    layer.paste(shot, screen[:2])
    draw.rounded_rectangle((50 * k, 404 * k, 510 * k, 418 * k), radius=6 * k, fill="#C9CFD3")
    draw.rounded_rectangle((50 * k, 404 * k, 510 * k, 408 * k), radius=2 * k, fill="#AEB6BB")
    draw.rounded_rectangle((240 * k, 404 * k, 320 * k, 410 * k), radius=3 * k, fill="#98A1A7")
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--brand", type=Path)
    parser.add_argument("--pages", type=Path,
                        help="the folder of the If Anything Happens File's page previews (file_p01.png, file_p02.png)")
    parser.add_argument("--only", nargs="+", metavar="KEY", choices=sorted(PICTURES | SCREENS),
                        help="make these products' card pictures and nothing else")
    args = parser.parse_args()
    cards = ASSETS / "img" / "cards"

    def make(key: str) -> None:
        if key in SCREENS:
            relative, part = SCREENS[key]
            small, large = screen_card(args.images / relative, part, cards, key)
        else:
            small, large = card(args.images / PICTURES[key], cards, key)
        print(f"{key}: {small:,} and {large:,} bytes")

    if args.only:
        for key in args.only:
            make(key)
        return
    if not (args.brand and args.pages):
        parser.error("--brand and --pages are needed unless --only names the cards to make")
    if cards.exists():
        shutil.rmtree(cards)
    cards.mkdir(parents=True)
    for key in [*PICTURES, *SCREENS]:
        make(key)
    for k, name, limit in ((1, "hero.webp", HERO_BYTES), (2, "hero-2x.webp", HERO_2X_BYTES)):
        size = squeeze(hero(args.images, args.pages, k), ASSETS / "img" / name, limit)
        print(f"{name}: {size:,} bytes")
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
