"""Render the feed image (1080x1350, 4:5) and story image (1080x1920, 9:16) in the
Ku ta blej? visual style: Inter, ink/orange barcode logo, blue search button,
light canvas, dark rounded hero card (as on the website)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FONT_FILE = ROOT / "assets" / "fonts" / "Inter.ttf"
FEED = (1080, 1350)
STORY = (1080, 1920)
M = 80  # outer margin
WEIGHTS = {"Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700, "ExtraBold": 800}

# The logo from the site's icon.svg, in its viewBox units (x 18..111, y 30..98).
BARS = [(26, 10), (42, 5), (53, 14), (73, 5), (84, 5)]
ORANGE_BAR = (95, 8)


@lru_cache(maxsize=256)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT_FILE), size)
    f.set_variation_by_axes([32 if size >= 40 else 14, WEIGHTS[weight]])
    return f


def rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def palette(cfg) -> dict:
    return {k: rgb(v) for k, v in cfg["colors"].items()}


# ---------------------------------------------------------------- text helpers
def wrap(d, text, fnt, max_w):
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if d.textlength(test, font=fnt) <= max_w or not line:
            line = test
        else:
            lines.append(line)
            line = word
    return lines + ([line] if line else [])


def fit(d, text, weight, max_w, max_h, start, minimum=36, lh=1.12):
    for size in range(start, minimum - 1, -4):
        f = font(weight, size)
        lines = wrap(d, text, f, max_w)
        if len(lines) * size * lh <= max_h and all(d.textlength(l, font=f) <= max_w for l in lines):
            return f, lines
    f = font(weight, minimum)
    return f, wrap(d, text, f, max_w)


def lines_at(d, xy, lines, f, fill, lh=1.12, center_w=None):
    x, y = xy
    for line in lines:
        lx = x + (center_w - d.textlength(line, font=f)) / 2 if center_w else x
        d.text((lx, y), line, font=f, fill=fill)
        y += int(f.size * lh)
    return y


def ellipsize(d, text, f, max_w):
    if d.textlength(text, font=f) <= max_w:
        return text
    while text and d.textlength(text + "…", font=f) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


# ---------------------------------------------------------------- brand pieces
def barcode(img, x, y, h, c, bars_color):
    """Draw the logo icon with its top-left at (x, y), height h. Returns width."""
    s = h / 68
    d = ImageDraw.Draw(img)
    for bx, bw in BARS:
        d.rectangle((x + (bx - 18) * s, y, x + (bx - 18 + bw) * s, y + h), fill=bars_color)
    ox, ow = ORANGE_BAR
    d.rectangle((x + (ox - 18) * s, y, x + (ox - 18 + ow) * s, y + h), fill=c["orange"])
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((x, y + 28 * s, x + 93 * s, y + 40 * s), radius=6 * s,
                                           fill=(*c["orange"], 64))
    img.alpha_composite(glow)
    d.rounded_rectangle((x, y + 32 * s, x + 93 * s, y + 36 * s), radius=2 * s, fill=c["orange"])
    return 93 * s


def logo(img, xy, c, h=56, on_dark=False):
    x, y = xy
    ink = c["white"] if on_dark else c["ink"]
    w = barcode(img, x, y, h, c, ink)
    f = font("Bold", int(h * 0.82))
    d = ImageDraw.Draw(img)
    d.text((x + w + h * 0.3, y + h / 2), "Ku ta blej?", font=f, fill=ink, anchor="lm")


def search_bar(img, box, query, c, fsize=40):
    """The site's search field + blue 'Kërko' button."""
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(img)
    r = int((y1 - y0) * 0.28)
    fb = font("SemiBold", fsize)
    btn_w = d.textlength("Kërko", font=fb) + fsize * 1.6
    d.rounded_rectangle((x0, y0, x1, y1), radius=r, fill=c["white"])
    d.rounded_rectangle((x1 - btn_w, y0, x1, y1), radius=r, fill=c["blue"])
    d.rectangle((x1 - btn_w, y0, x1 - btn_w + r, y1), fill=c["blue"])
    d.text((x1 - btn_w / 2, (y0 + y1) / 2), "Kërko", font=fb, fill=c["white"], anchor="mm")
    fq = font("Regular", fsize)
    q = ellipsize(d, query, fq, x1 - btn_w - x0 - fsize * 1.6)
    tx = x0 + fsize * 0.7
    d.text((tx, (y0 + y1) / 2), q, font=fq, fill=c["ink"], anchor="lm")
    cx = tx + d.textlength(q, font=fq) + 6
    d.rectangle((cx, (y0 + y1) / 2 - fsize * 0.6, cx + 3, (y0 + y1) / 2 + fsize * 0.6), fill=c["blue"])


def chip(d, xy, text, f, bg, fg, pad=(22, 10), radius=None):
    x, y = xy
    w = d.textlength(text, font=f)
    asc, desc = f.getmetrics()
    box = (x, y, x + w + 2 * pad[0], y + asc + desc + 2 * pad[1])
    d.rounded_rectangle(box, radius=radius if radius is not None else (box[3] - box[1]) // 2, fill=bg)
    d.text((x + pad[0], y + pad[1]), text, font=f, fill=fg)
    return box


def footer(img, y, c, cfg, on_dark=False, center=False):
    """kutablej.com + link-in-bio, with the orange scanner line as a divider."""
    W = img.width
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((M, y, W - M, y + 5), radius=2, fill=c["orange"])
    fg = c["white"] if on_dark else c["ink"]
    sub = (190, 190, 190) if on_dark else c["muted"]
    f1, f2 = font("Bold", 44), font("Medium", 32)
    if center:
        d.text((W / 2, y + 64), cfg["brand"]["url"], font=f1, fill=fg, anchor="mm")
        d.text((W / 2, y + 116), f"@{cfg['brand']['instagram_handle']}  ·  Linku në bio", font=f2, fill=sub, anchor="mm")
    else:
        d.text((M, y + 64), cfg["brand"]["url"], font=f1, fill=fg, anchor="lm")
        d.text((W - M, y + 64), "Linku në bio  →", font=f2, fill=sub, anchor="rm")


def stats_line(post) -> str:
    s = post.stats or {}
    return f"{s.get('products')} produkte nga {s.get('shops')} dyqane" if s.get("products") else ""


# ---------------------------------------------------------------- layouts
def _search(post, cfg, size, story):
    c = palette(cfg)
    W, H = size
    img = Image.new("RGBA", size, (*c["canvas"], 255))
    d = ImageDraw.Draw(img)
    top = 250 if story else M
    logo(img, (M, top), c, h=60 if story else 54)

    card_top = top + (150 if story else 130)
    card_bot = H - (520 if story else 345)
    d.rounded_rectangle((M - 24, card_top, W - M + 24, card_bot), radius=48, fill=c["ink"])
    inner = W - 2 * M - 40
    x = M + 20
    y = card_top + 70
    headline = post.story_headline_sq if story else post.headline_sq
    bar_h = 120 if story else 104
    room = card_bot - y - bar_h - (260 if not story else 300)
    f, lines = fit(d, headline, "Bold", inner, room, start=180 if story else 124)
    y = lines_at(d, (x, y), lines, f, c["white"]) + 14
    if not story:
        fe = font("Medium", 38)
        y = lines_at(d, (x, y), wrap(d, post.headline_en, fe, inner)[:2], fe, (175, 175, 175)) + 10
    bar_y = card_bot - bar_h - (150 if stats_line(post) else 80)
    search_bar(img, (x, bar_y, x + inner, bar_y + bar_h), post.search_query, c, fsize=42 if story else 38)
    if stats_line(post):
        d.text((x, bar_y + bar_h + 42), stats_line(post), font=font("Medium", 36 if story else 32), fill=c["white"])

    fs = font("Medium", 44 if story else 38)
    y2 = card_bot + 50
    lines_at(d, (M, y2), wrap(d, post.subline_sq, fs, W - 2 * M)[:2], fs, c["ink"], lh=1.3)
    footer(img, H - (330 if story else 150), c, cfg, center=story)
    return img


def _deal(post, cfg, size, story, product_img):
    c = palette(cfg)
    W, H = size
    deal = post.deal or {}
    img = Image.new("RGBA", size, (*c["canvas"], 255))
    d = ImageDraw.Draw(img)
    top = 250 if story else M
    logo(img, (M, top), c, h=60 if story else 54)

    y = top + (150 if story else 120)
    f, lines = fit(d, post.story_headline_sq if story else post.headline_sq, "Bold", W - 2 * M, 200,
                   start=110 if story else 84)
    y = lines_at(d, (M, y), lines, f, c["ink"]) + 24

    card_bot = H - (520 if story else 250)
    d.rounded_rectangle((M, y, W - M, card_bot), radius=40, fill=c["white"], outline=(231, 229, 228), width=3)
    pad = 36
    info_h = 330
    ph_box = (M + pad, y + pad, W - M - pad, card_bot - info_h)
    d.rounded_rectangle(ph_box, radius=28, fill=(250, 250, 249))
    if product_img is not None:
        pw, phh = ph_box[2] - ph_box[0] - 60, ph_box[3] - ph_box[1] - 60
        im = ImageOps.contain(product_img, (pw, phh))
        flat = Image.new("RGBA", im.size, (255, 255, 255, 255))
        flat.alpha_composite(im)
        # like the site's mix-blend-multiply: white photo backgrounds melt into the card
        bg = ImageChops.multiply(flat.convert("RGB"), Image.new("RGB", im.size, (250, 250, 249)))
        img.paste(bg, (int(ph_box[0] + (pw + 60 - im.width) / 2), int(ph_box[1] + (phh + 60 - im.height) / 2)))
    else:  # no photo: the search bar stands in for it
        search_bar(img, (ph_box[0] + 40, (ph_box[1] + ph_box[3]) / 2 - 55, ph_box[2] - 40,
                         (ph_box[1] + ph_box[3]) / 2 + 55), post.search_query, c, fsize=36)
    if deal.get("discount"):
        chip(d, (ph_box[0] + 24, ph_box[1] + 24), f"-{deal['discount']}%", font("ExtraBold", 52 if story else 46),
             c["orange"], c["white"], pad=(22, 8), radius=18)

    ix, iy = M + pad + 8, card_bot - info_h + 30
    fname = font("SemiBold", 40)
    all_lines = wrap(d, deal.get("name", ""), fname, W - 2 * M - 2 * pad)
    name_lines = all_lines[:2]
    if len(all_lines) > 2:
        name_lines[-1] = ellipsize(d, name_lines[-1] + " " + all_lines[2], fname, W - 2 * M - 2 * pad - 20)
    iy = lines_at(d, (ix, iy), name_lines, fname, (41, 37, 36), lh=1.2) + 14
    fp = font("ExtraBold", 76)
    price = deal.get("price", "")
    d.text((ix, iy), price, font=fp, fill=c["ink"])
    if deal.get("old_price"):
        px = ix + d.textlength(price, font=fp) + 26
        fo = font("Medium", 40)
        oy = iy + 30
        d.text((px, oy), deal["old_price"], font=fo, fill=(166, 160, 155))
        ow = d.textlength(deal["old_price"], font=fo)
        d.line((px, oy + 26, px + ow, oy + 26), fill=(166, 160, 155), width=3)
    shop = f"te {deal.get('shop', '')}"
    fsh = font("SemiBold", 34)
    sw = d.textlength(shop, font=fsh) + 44
    chip(d, (W - M - pad - sw, card_bot - 92), shop, fsh, (236, 241, 246), c["blue_deep"], pad=(22, 10))

    d.text((M, card_bot + 26), "Çmimet mund të ndryshojnë. Kontrollo te dyqani.", font=font("Regular", 28),
           fill=c["muted"])
    footer(img, H - (330 if story else 150), c, cfg, center=story)
    return img


def _dark(post, cfg, size, story):
    c = palette(cfg)
    W, H = size
    img = Image.new("RGBA", size, (*c["ink"], 255))
    d = ImageDraw.Draw(img)
    top = 250 if story else M
    # Hero: big logo barcode, scanner line running edge to edge
    bh = 420 if story else 330
    bw = 93 * bh / 68
    by = top + (40 if story else 10)
    bx = (W - bw) / 2
    barcode(img, bx, by, bh, c, c["white"])
    d.rounded_rectangle((0, by + 32 * bh / 68, W, by + 36 * bh / 68), radius=4, fill=c["orange"])

    y = by + bh + (110 if story else 70)
    headline = post.story_headline_sq if story else post.headline_sq
    bottom = H - (560 if story else 340)
    f, lines = fit(d, headline, "Bold", W - 2 * M, bottom - y - (60 if story else 170),
                   start=140 if story else 100)
    y = lines_at(d, (M, y), lines, f, c["white"], center_w=W - 2 * M) + 18
    fs = font("Medium", 42 if story else 36)
    lines_at(d, (M, y), wrap(d, post.subline_sq, fs, W - 2 * M)[:2], fs, (185, 185, 185), lh=1.3,
             center_w=W - 2 * M)
    if story:
        fb = font("Bold", 54)
        w = d.textlength(post.story_cta, font=fb) + 110
        chip(d, ((W - w) / 2, H - 560), post.story_cta, fb, c["blue"], c["white"], pad=(55, 26))
    else:
        logo(img, (M, H - 270), c, h=50, on_dark=True)
    footer(img, H - (330 if story else 150), c, cfg, on_dark=True, center=story)
    return img


LAYOUTS = ("search", "dark", "deal")


def render(post, cfg, out: Path, layout: str, product_img=None) -> tuple[Path, Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, size, story in (("feed", FEED, False), ("story", STORY, True)):
        if layout == "deal":
            img = _deal(post, cfg, size, story, product_img)
        elif layout == "dark":
            img = _dark(post, cfg, size, story)
        else:
            img = _search(post, cfg, size, story)
        p = out / f"{name}.jpg"
        img.convert("RGB").save(p, quality=92)
        paths.append(p)
    return paths[0], paths[1]
