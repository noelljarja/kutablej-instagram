"""Render the feed image (1080x1350, 4:5) and story image (1080x1920, 9:16) with Pillow."""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
FEED = (1080, 1350)
STORY = (1080, 1920)
MARGIN = 84


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"Poppins-{weight}.ttf"), size)


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if draw.textlength(test, font=fnt) <= max_w or not line:
            line = test
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def fit_text(draw, text, weight, max_w, max_h, start, minimum=40, spacing=1.08):
    """Largest font size at which `text` wraps into the box."""
    size = start
    while size > minimum:
        fnt = font(weight, size)
        lines = wrap(draw, text, fnt, max_w)
        h = int(len(lines) * size * spacing)
        if h <= max_h and all(draw.textlength(l, font=fnt) <= max_w for l in lines):
            return fnt, lines, h
        size -= 4
    fnt = font(weight, minimum)
    lines = wrap(draw, text, fnt, max_w)
    return fnt, lines, int(len(lines) * minimum * spacing)


def draw_lines(draw, xy, lines, fnt, fill, spacing=1.08):
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill)
        y += int(fnt.size * spacing)
    return y


def pill(draw, xy, text, fnt, bg, fg, pad=(34, 16)):
    x, y = xy
    w = draw.textlength(text, font=fnt)
    asc, desc = fnt.getmetrics()
    h = asc + desc
    box = (x, y, x + w + pad[0] * 2, y + h + pad[1] * 2)
    draw.rounded_rectangle(box, radius=(box[3] - box[1]) // 2, fill=bg)
    draw.text((x + pad[0], y + pad[1]), text, font=fnt, fill=fg)
    return box


def wordmark(draw, xy, colors, size=52, on_dark=True):
    x, y = xy
    f = font("ExtraBold", size)
    main = colors["light"] if on_dark else colors["dark"]
    draw.text((x, y), "kutablej", font=f, fill=main)
    dot_com = colors["accent"] if on_dark else colors["primary"]
    draw.text((x + draw.textlength("kutablej", font=f), y), ".com", font=f, fill=dot_com)


def big_question_mark(img, color, alpha, box_size, pos):
    """The brand motif: a giant, faded '?' from 'Ku ta blej?'."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text(pos, "?", font=font("ExtraBold", box_size), fill=(*color, alpha))
    img.alpha_composite(layer)


def product_photo(products_dir: Path) -> Image.Image | None:
    if not products_dir.is_dir():
        return None
    files = [p for p in products_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    if not files:
        return None
    return Image.open(random.choice(files)).convert("RGBA")


def rounded(im: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *im.size), radius=radius, fill=255)
    out = im.copy()
    out.putalpha(mask)
    return out


def _layout(size, c, layout, photo):
    """Background + decoration for one of the layouts. Returns (img, text_color, sub_color, on_dark)."""
    W, H = size
    if layout == "red":
        img = Image.new("RGBA", size, (*c["primary"], 255))
        # soft diagonal shading so the flat red has depth
        shade = Image.new("L", size, 0)
        ImageDraw.Draw(shade).polygon([(0, H), (W, H * 0.45), (W, H)], fill=70)
        img.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", size, (0, 0, 0)).split(), shade.filter(ImageFilter.GaussianBlur(120)))))
        big_question_mark(img, c["light"], 34, int(H * 0.75), (int(W * 0.48), int(H * 0.02)))
        return img, c["light"], (*c["light"], 230), True
    if layout == "dark":
        img = Image.new("RGBA", size, (*c["dark"], 255))
        big_question_mark(img, c["primary"], 120, int(H * 0.62), (int(W * 0.56), int(H * 0.08)))
        return img, c["light"], (*c["light"], 200), True
    # "light": white card with red band
    img = Image.new("RGBA", size, (*c["light"], 255))
    ImageDraw.Draw(img).rectangle((0, 0, W, int(H * 0.06)), fill=c["primary"])
    big_question_mark(img, c["primary"], 40, int(H * 0.7), (int(W * 0.5), int(H * 0.05)))
    return img, c["dark"], (*c["dark"], 200), False


def render_feed(content, cfg, out: Path, layout: str | None = None) -> Path:
    c = {k: hex_rgb(v) for k, v in cfg["colors"].items()}
    photo = product_photo(ROOT / cfg.get("products_dir", "assets/products"))
    layout = layout or random.choice(["red", "dark", "light"])
    W, H = FEED
    img, fg, sub, on_dark = _layout(FEED, c, layout, photo)
    d = ImageDraw.Draw(img)
    wordmark(d, (MARGIN, MARGIN), c, on_dark=on_dark)

    top = 230
    if photo is not None:
        ph_h = 520
        ph = rounded(ImageOps.fit(photo, (W - 2 * MARGIN, ph_h)), 36)
        img.alpha_composite(ph, (MARGIN, top - 40))
        top += ph_h - 10

    # badge
    badge_bg = c["accent"] if layout != "light" else c["primary"]
    badge_fg = c["dark"] if layout != "light" else c["light"]
    bbox = pill(d, (MARGIN, top), content.badge.upper(), font("ExtraBold", 34), badge_bg, badge_fg, pad=(26, 10))
    y = bbox[3] + 36

    footer_top = H - 210
    head_h = footer_top - y - 230
    fnt, lines, h = fit_text(d, content.headline_sq, "ExtraBold", W - 2 * MARGIN, head_h,
                             start=118 if photo is None else 84)
    y = draw_lines(d, (MARGIN, y), lines, fnt, fg) + 18
    f_en = font("SemiBold", 40)
    y = draw_lines(d, (MARGIN, y), wrap(d, content.headline_en, f_en, W - 2 * MARGIN)[:2], f_en, sub) + 22
    f_sub = font("Regular", 36)
    draw_lines(d, (MARGIN, y), wrap(d, content.subline_sq, f_sub, W - 2 * MARGIN)[:3], f_sub, sub, spacing=1.3)

    # footer: URL pill + link-in-bio hint
    url_bg = c["light"] if layout == "red" else c["primary"]
    url_fg = c["primary"] if layout == "red" else c["light"]
    box = pill(d, (MARGIN, footer_top + 40), cfg["brand"]["url"], font("ExtraBold", 50), url_bg, url_fg, pad=(40, 18))
    d.text((box[2] + 30, footer_top + 66), "Linku në bio", font=font("SemiBold", 34), fill=sub)

    path = out / "feed.jpg"
    img.convert("RGB").save(path, quality=92)
    return path


def render_story(content, cfg, out: Path, layout: str | None = None) -> Path:
    c = {k: hex_rgb(v) for k, v in cfg["colors"].items()}
    photo = product_photo(ROOT / cfg.get("products_dir", "assets/products"))
    layout = layout or random.choice(["red", "dark", "light"])
    W, H = STORY
    img, fg, sub, on_dark = _layout(STORY, c, layout, photo)
    d = ImageDraw.Draw(img)
    # Instagram covers ~250px at the top and ~280px at the bottom with its own UI.
    wordmark(d, (MARGIN, 270), c, size=60, on_dark=on_dark)
    cta_top = H - 560
    sub_lines = 3 if photo is None else 2
    sub_space = sub_lines * 58 + 60
    y = 470
    if photo is not None:
        y = 390
        ph = rounded(ImageOps.fit(photo, (W - 2 * MARGIN, 480)), 44)
        img.alpha_composite(ph, (MARGIN, y))
        y += 530
    fnt, lines, h = fit_text(d, content.story_headline_sq, "ExtraBold", W - 2 * MARGIN,
                             cta_top - y - sub_space, start=170 if photo is None else 120)
    y = draw_lines(d, (MARGIN, y), lines, fnt, fg) + 30
    f_sub = font("Regular", 44)
    draw_lines(d, (MARGIN, y), wrap(d, content.subline_sq, f_sub, W - 2 * MARGIN)[:sub_lines], f_sub, sub, spacing=1.3)

    cta_bg = c["light"] if layout == "red" else c["primary"]
    cta_fg = c["primary"] if layout == "red" else c["light"]
    f_cta = font("ExtraBold", 56)
    text = content.story_cta
    w = d.textlength(text, font=f_cta) + 100
    pill(d, ((W - w) // 2, cta_top), text, f_cta, cta_bg, cta_fg, pad=(50, 26))
    f_url = font("SemiBold", 42)
    url = f"{cfg['brand']['url']}  •  @{cfg['brand']['instagram_handle']}"
    d.text(((W - d.textlength(url, font=f_url)) // 2, H - 400), url, font=f_url, fill=sub)

    path = out / "story.jpg"
    img.convert("RGB").save(path, quality=92)
    return path
