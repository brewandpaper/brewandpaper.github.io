"""Make the site's pictures from the brand files and the main listing images: run once, and again when a picture
changes. It needs Pillow (pip install pillow); the site build itself (build.py) uses only the standard library.

    python tools/prepare_assets.py --images "<the Brew & Paper images folder>" --brand "<brew-and-paper>/brand"

Writes into assets/:
- img/products/<key>.webp: each product's main listing image, 400 px wide, WebP, squeezed to about 16 KB, so the home
  page's twelve cards stay well inside the 300 KB page budget;
- logo.svg, icon.svg and logo-512.png from the brand's logo files (Bottle Green, version 1.1);
- favicon.ico (16, 32 and 48 px, drawn straight at those sizes by the brand) and apple-touch-icon.png;
- og.png, the social-share picture: 1200 x 630, Paper, the logo, the tagline and the shop's address, drawn here in the
  brand's fonts (Fraunces and Atkinson Hyperlegible, both SIL Open Font License).

Paths below are relative to the images folder, so nothing about the computer they came from is in this public repo.
"""

import argparse
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
MAIN = "etsy-shop/main-images_2026-11-23"
# each product's main listing image (the first picture on its listing, the newest version of it)
PICTURES = {
    "what-exists-register": f"{MAIN}/bp_register_img1_hero_v3.jpg",
    "if-anything-happens-file": f"{MAIN}/bp_iahf_img1_hero_v3.jpg",
    "register-and-file-set": f"{MAIN}/bp_bundle_img1_hero_v3.jpg",
    "if-anything-happens-file-us": "if-anything-happens-file/us-listing/bp_iahf-us_img1_hero_v1.png",
    "later-life-move-planner": "later-life-move/listing/bp_move_img1_hero_v1.png",
    "emergency-information-card": "emergency-card/listing/bp_ecard_img1_hero_v1.png",
    "medication-tracker": "medication-tracker/listing/bp_med_img1_hero_v1.png",
    "money-kit": f"{MAIN}/bp_moneykit-uk_img1_hero_v4.jpg",
    "savings-challenge-tracker": f"{MAIN}/bp_tracker_img1_hero_v4.jpg",
    "savings-challenge-pack": "savings-pack/listing/bp_pack_img1_hero_v4.png",
    "debt-payoff-colouring-pack": "debt-pack/listing/bp_debtpack_img1_hero_v1.png",
    "subscription-sort-out": "subscription-sort-out/listing/bp_sub_img1_hero_v1.png",
}
CARD_WIDTH = 400
CARD_BYTES = 16_500
PAPER, INK, GREEN, BREW = "#F6F1E7", "#22303A", "#2F5D50", "#B07A45"


def card(source: Path, target: Path) -> int:
    image = Image.open(source).convert("RGB")
    image = image.resize((CARD_WIDTH, round(image.height * CARD_WIDTH / image.width)), Image.LANCZOS)
    for quality in range(80, 24, -4):
        image.save(target, "WEBP", quality=quality, method=6)
        if target.stat().st_size <= CARD_BYTES:
            break
    return target.stat().st_size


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
    parser.add_argument("--brand", required=True, type=Path)
    args = parser.parse_args()
    products = ASSETS / "img" / "products"
    products.mkdir(parents=True, exist_ok=True)
    for key, relative in PICTURES.items():
        size = card(args.images / relative, products / f"{key}.webp")
        print(f"{key}: {size:,} bytes")
    logo = args.brand / "logo"
    shutil.copyfile(logo / "svg" / "brew-and-paper_logo_green.svg", ASSETS / "logo.svg")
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
