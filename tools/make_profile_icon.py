"""Make the Instagram profile picture from the site's barcode logo.

    python tools/make_profile_icon.py            # all variants -> assets/brand/
    python tools/make_profile_icon.py --preview  # also a circle-crop preview sheet

Variants: light (matches the website favicon), dark, orange.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from autopost.main import load_cfg  # noqa: E402
from autopost.render import BARS, ORANGE_BAR, barcode, palette  # noqa: E402

SIZE = 1080
SCALE = 2          # draw at 2x, then downsample for smooth edges
LOGO_WIDTH = 0.62  # share of the canvas width; keeps the logo well inside the circle crop
OUT = ROOT / "assets" / "brand"


def variants(c: dict) -> dict:
    # background, bar colour, accent (orange bar + scanner line)
    return {
        "light": (c["canvas"], c["ink"], c["orange"]),
        "dark": (c["ink"], c["white"], c["orange"]),
        "orange": (c["orange"], c["ink"], c["white"]),
    }


def make(c: dict, name: str) -> Image.Image:
    bg, bars, accent = variants(c)[name]
    S = SIZE * SCALE
    img = Image.new("RGBA", (S, S), (*bg, 255))
    w = S * LOGO_WIDTH
    h = w * 68 / 93
    barcode(img, (S - w) / 2, (S - h) / 2, h, {**c, "orange": accent}, bars)
    return img.resize((SIZE, SIZE), Image.LANCZOS).convert("RGB")


def svg(c: dict, name: str = "light") -> str:
    """Square, full-bleed version of the site's icon.svg (Instagram crops it to a circle)."""
    bg, bars, accent = (("#%02X%02X%02X" % col) for col in variants(c)[name])
    # Fit the 93x68 logo at LOGO_WIDTH of a 128-unit square.
    s = 128 * LOGO_WIDTH / 93
    ox, oy = (128 - 93 * s) / 2, (128 - 68 * s) / 2
    X = lambda v: round(ox + (v - 18) * s, 3)
    Y = lambda v: round(oy + (v - 30) * s, 3)
    L = lambda v: round(v * s, 3)
    rects = "\n    ".join(f'<rect x="{X(x)}" y="{Y(30)}" width="{L(bw)}" height="{L(68)}" />' for x, bw in BARS)
    x, bw = ORANGE_BAR
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" role="img" aria-labelledby="t">
  <title id="t">Ku ta blej?</title>
  <rect width="128" height="128" fill="{bg}" />
  <g fill="{bars}">
    {rects}
  </g>
  <rect x="{X(x)}" y="{Y(30)}" width="{L(bw)}" height="{L(68)}" fill="{accent}" />
  <rect x="{X(18)}" y="{Y(58)}" width="{L(93)}" height="{L(12)}" rx="{L(6)}" fill="{accent}" fill-opacity=".25" />
  <rect x="{X(18)}" y="{Y(62)}" width="{L(93)}" height="{L(4)}" rx="{L(2)}" fill="{accent}" />
</svg>
'''


def circle(img: Image.Image, d: int, page_bg) -> Image.Image:
    small = img.resize((d * 4, d * 4), Image.LANCZOS)
    mask = Image.new("L", small.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, *small.size), fill=255)
    tile = Image.new("RGB", small.size, page_bg)
    tile.paste(small, (0, 0), mask)
    return tile.resize((d, d), Image.LANCZOS)


def preview(images: dict, path: Path) -> None:
    sizes, pad = (320, 110, 32), 40
    col_w = sum(sizes) + pad * 4
    sheet = Image.new("RGB", (col_w * 2, (max(sizes) + pad * 2) * len(images)), "white")
    ImageDraw.Draw(sheet).rectangle((col_w, 0, col_w * 2, sheet.height), fill=(0, 0, 0))  # IG dark mode
    for row, img in enumerate(images.values()):
        for side, page_bg in enumerate([(255, 255, 255), (0, 0, 0)]):
            x = side * col_w + pad
            for d in sizes:
                y = row * (max(sizes) + pad * 2) + pad + (max(sizes) - d) // 2
                sheet.paste(circle(img, d, page_bg), (x, y))
                x += d + pad
    sheet.save(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", metavar="PNG", help="also write a circle-crop preview sheet here")
    args = ap.parse_args()
    c = palette(load_cfg())
    OUT.mkdir(parents=True, exist_ok=True)
    images = {}
    for name in variants(c):
        images[name] = make(c, name)
        images[name].save(OUT / f"profile-{name}.png", optimize=True)
    (OUT / "profile.svg").write_text(svg(c), encoding="utf-8")
    if args.preview:
        preview(images, Path(args.preview))
    print("\n".join(str(p.relative_to(ROOT)) for p in sorted(OUT.iterdir())))


if __name__ == "__main__":
    main()
