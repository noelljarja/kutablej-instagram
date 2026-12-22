"""Promo for the gift helper (Ndihmësi i dhuratave): Reel/story video, story image and feed image,
built from the real screenshots in promo/chatbot/screens (see tools/chat_screens.js).

    python tools/make_chat_promo.py [out_dir]
"""
from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from autopost import music, render as R, video as V  # noqa: E402

SCREENS = ROOT / "promo" / "chatbot" / "screens"
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
C = R.palette(CFG)
W, H = R.STORY
FPS = 30
GREETING = "Gëzuar Festat!"
CHAT_TOP, CHAT_BOT = 184, 1632            # scrolling chat area in the screenshots (px)
BUTTON = (870, 1880)                       # "Gjej një dhuratë" on 00-home.png
SEND = (1062, 1735)                        # send button on the typing screenshots


def shot(name):
    return Image.open(SCREENS / f"{name}.png").convert("RGB")


# ------------------------------------------------------------------ pieces
def gift_icon(d, cx, cy, s, fill=(255, 255, 255), ribbon=None):
    ribbon = ribbon or R.FESTIVE["red"]
    d.rounded_rectangle((cx - s, cy - s * 0.55, cx + s, cy + s), radius=s * 0.15, fill=fill)
    d.rounded_rectangle((cx - s * 1.12, cy - s * 0.9, cx + s * 1.12, cy - s * 0.4), radius=s * 0.12, fill=fill)
    d.rectangle((cx - s * 0.16, cy - s * 0.9, cx + s * 0.16, cy + s), fill=ribbon)
    for sx in (-1, 1):
        d.ellipse((cx + sx * s * 0.62 - s * 0.38, cy - s * 1.35, cx + sx * s * 0.62 + s * 0.38, cy - s * 0.85),
                  outline=ribbon, width=max(3, int(s * 0.16)))


def cta_pill(img, cx, cy, text="Gjej një dhuratë", h=96):
    d = ImageDraw.Draw(img)
    f = R.font("Bold", int(h * 0.4))
    tw = d.textlength(text, font=f)
    w = tw + h * 1.55
    x0 = cx - w / 2
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x0, cy - h / 2 + 10, x0 + w, cy + h / 2 + 10), radius=h / 2,
                                             fill=(65, 100, 254, 90))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0, cy - h / 2, x0 + w, cy + h / 2), radius=h / 2, fill=C["blue"])
    gift_icon(d, x0 + h * 0.62, cy + h * 0.04, h * 0.2)
    d.text((x0 + h * 1.05, cy), text, font=f, fill=(255, 255, 255), anchor="lm")
    return x0, cy - h / 2, x0 + w, cy + h / 2


class Phone:
    """A phone frame; the screen shows a screenshot (scaled to the frame)."""

    def __init__(self, width):
        self.w = width
        self.bez = int(width * 0.035)
        self.sw = width - 2 * self.bez
        self.sh = int(self.sw * 1992 / 1170)
        self.h = self.sh + 2 * self.bez
        self.k = self.sw / 1170
        self._cache = {}
        r = int(width * 0.11)
        self.frame = Image.new("RGBA", (self.w + 80, self.h + 80), (0, 0, 0, 0))
        sh = Image.new("RGBA", self.frame.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((40, 58, 40 + self.w, 58 + self.h), radius=r, fill=(20, 20, 30, 110))
        self.frame.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
        ImageDraw.Draw(self.frame).rounded_rectangle((40, 40, 40 + self.w, 40 + self.h), radius=r, fill=C["ink"])
        self.mask = Image.new("L", (self.sw, self.sh), 0)
        ImageDraw.Draw(self.mask).rounded_rectangle((0, 0, self.sw, self.sh), radius=r - self.bez, fill=255)

    def screen(self, name):
        if name not in self._cache:
            self._cache[name] = shot(name).resize((self.sw, self.sh), Image.LANCZOS)
        return self._cache[name]

    def compose(self, screen: Image.Image) -> Image.Image:
        f = self.frame.copy()
        f.paste(screen, (40 + self.bez, 40 + self.bez), self.mask)
        return f

    def place(self, img, x, y, screen):
        img.alpha_composite(self.compose(screen), (int(x - 40), int(y - 40)))


def tap(img, x, y, t):
    """Touch ripple, t from 0 to 1."""
    if not 0 <= t <= 1:
        return
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    r = 30 + 60 * t
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(150 * (1 - t))),
              outline=(65, 100, 254, int(220 * (1 - t))), width=6)
    img.alpha_composite(lay)


def background(headline, sub, story=True):
    img = Image.new("RGBA", (W, H), (*C["canvas"], 255))
    R.lights(img, C, True)
    R.logo(img, (R.M, 250), C, h=60, hat=True)
    R.greeting_chip(img, GREETING, (W - R.M, 280), h=66)
    d = ImageDraw.Draw(img)
    f, lines = R.fit(d, headline, "Bold", W - 2 * R.M, 200, start=92, minimum=60)
    y = R.lines_at(d, (R.M, 370), lines, f, C["ink"], center_w=W - 2 * R.M) + 6
    fs = R.font("Medium", 40)
    R.lines_at(d, (R.M, y), R.wrap(d, sub, fs, W - 2 * R.M)[:2], fs, C["muted"], lh=1.25, center_w=W - 2 * R.M)
    R.footer(img, 1660, C, CFG, center=True)
    return img


def end_card():
    img = Image.new("RGBA", (W, H), (*C["ink"], 255))
    R.snow(img, (0, 0, W, H), 5, 140, (255, 255, 255), big=6)
    R.lights(img, C, True, on_dark=True)
    d = ImageDraw.Draw(img)
    R.greeting_chip(img, GREETING, (W / 2, 250), h=66, anchor="center")
    bh = 330
    bw = 93 * bh / 68
    bx, by = (W - bw) / 2, 380
    R.barcode(img, bx, by, bh, C, C["white"])
    d.rounded_rectangle((0, by + 32 * bh / 68, W, by + 36 * bh / 68), radius=4, fill=C["orange"])
    R.santa_hat(img, bx + bh * 0.03, by, bh * 0.42)
    f = R.font("Bold", 96)
    y = R.lines_at(d, (R.M, 820), R.wrap(d, "Dhurata e duhur, pa stres.", f, W - 2 * R.M), f, C["white"],
                   center_w=W - 2 * R.M) + 20
    fs = R.font("Medium", 42)
    R.lines_at(d, (R.M, y), R.wrap(d, "Pyet Ndihmësin e dhuratave te kutablej.com: për kë, çfarë i pëlqen "
                                      "dhe sa do të shpenzosh.", fs, W - 2 * R.M - 40), fs, (190, 190, 190),
               lh=1.3, center_w=W - 2 * R.M)
    cta_pill(img, W / 2, 1400, h=110)
    R.footer(img, 1660, C, CFG, on_dark=True, center=True)
    return img


# ------------------------------------------------------------------ video
def slide(phone, a, b, t):
    """Scroll transition inside the chat area: a moves up, b comes in from below."""
    out = b.copy()
    k = phone.k
    top, bot = int(CHAT_TOP * k), int(CHAT_BOT * k)
    hgt = bot - top
    e = 0.5 - 0.5 * math.cos(math.pi * t)
    off = int(hgt * e)
    area = Image.new("RGB", (phone.sw, hgt), (236, 241, 246))
    area.paste(a.crop((0, top + off, phone.sw, bot)), (0, 0))
    area.paste(b.crop((0, top, phone.sw, top + off)), (0, hgt - off))
    out.paste(area, (0, top))
    return out


def timeline():
    typing = [f"02-type-{k:02d}" for k in range(1, 15)]
    scenes = [  # (start, end, screen or callable)
        (0.0, 2.3, "00-home"), (2.3, 3.1, "01-open")]
    t = 3.1
    for name in typing:
        scenes.append((t, t + 0.21, name))
        t += 0.21
    scenes += [(t, t + 0.5, "02-type-14"), (t + 0.5, 8.6, "04-answer")]
    scenes += [(8.6, 10.5, "05-scroll-1"), (10.5, 12.3, "05-scroll-2"), (12.3, 14.0, "05-scroll-3")]
    return scenes, t + 0.25


def make_video(out: Path):
    wav = out / "music.wav"
    seconds = music.render("we_wish_you", wav, seed=7, repeat=2, bpm=170)
    phone = Phone(560)
    px, py = (W - phone.w) / 2, 640
    bg_a = background("Nuk di çfarë t'i dhurosh?", "Pyet Ndihmësin e dhuratave te kutablej.com")
    bg_b = background("Ide dhuratash sipas buxhetit", "Nga 185 dyqane online, me çmimet e sotme")
    endc = end_card()
    halos = V._halos((W, H))
    snow = V.Snow((W, H), n=90, seed=3)
    scenes, send_t = timeline()
    end_t = 14.0
    frames = int(seconds * FPS)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest",
           "-movflags", "+faststart", str(out / "reel.mp4")]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def screen_at(t):
        for i, (s, e, name) in enumerate(scenes):
            if s <= t < e:
                cur = phone.screen(name)
                prev = scenes[i - 1][2] if i else None
                # scroll slide between answer screens, quick crossfade elsewhere
                if prev and name.startswith("05") and t - s < 0.45:
                    return slide(phone, phone.screen(prev), cur, (t - s) / 0.45)
                if prev and name in ("01-open", "04-answer") and t - s < 0.25:
                    return Image.blend(phone.screen(prev), cur, (t - s) / 0.25)
                return cur
        return phone.screen(scenes[-1][2])

    try:
        for k in range(frames):
            t = k / FPS
            if t < end_t:
                img = (bg_a if t < 8.3 else bg_b).copy()
                if 8.3 <= t < 8.6:   # headline crossfade
                    img = Image.blend(bg_a, bg_b, (t - 8.3) / 0.3)
                # phone floats up into place at the start
                rise = max(0.0, 1 - t / 0.6)
                phone.place(img, px, py + 260 * rise ** 2, screen_at(t))
                tap(img, px + phone.bez + BUTTON[0] * phone.k, py + phone.bez + BUTTON[1] * phone.k, (t - 1.7) / 0.5)
                tap(img, px + phone.bez + SEND[0] * phone.k, py + phone.bez + SEND[1] * phone.k,
                    (t - send_t + 0.4) / 0.5)
                if t > end_t - 0.4:
                    img = Image.blend(img, endc, (t - (end_t - 0.4)) / 0.4)
            else:
                img = endc.copy()
            fr = np.asarray(img.convert("RGB"), dtype=np.float32)
            a = 0.5 + 0.5 * math.sin(t * 4.2)
            fr[:260] = np.minimum(255, fr[:260] + a * halos[0] + (1 - a) * halos[1])
            img = Image.fromarray(fr.astype(np.uint8)).convert("RGBA")
            img.alpha_composite(snow.draw(t))
            proc.stdin.write(img.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed")
    wav.unlink()
    return seconds


# ------------------------------------------------------------------ stills
def make_story(out: Path):
    img = background("Nuk di çfarë t'i dhurosh?", "Pyet Ndihmësin e dhuratave te kutablej.com")
    phone = Phone(560)
    phone.place(img, (W - phone.w) / 2, 640, phone.screen("04-answer"))
    img.convert("RGB").save(out / "story.jpg", quality=93)


def make_feed(out: Path):
    FW, FH = R.FEED
    img = Image.new("RGBA", (FW, FH), (*C["canvas"], 255))
    R.lights(img, C, False)
    top = R.M + 20
    R.logo(img, (R.M, top), C, h=54, hat=True)
    R.greeting_chip(img, GREETING, (FW - R.M, top + 27), h=58)
    d = ImageDraw.Draw(img)
    # right: phone with the real answer
    phone = Phone(430)
    phx, phy = FW - R.M - phone.w + 10, 245
    # dark card behind the phone, like the site's hero card
    d.rounded_rectangle((R.M - 24, 300, FW - R.M + 24, 1110), radius=48, fill=C["ink"])
    R.snow(img, (R.M - 10, 1040, FW - phone.w - 60, 1100), 11, 12, (255, 255, 255))
    d = ImageDraw.Draw(img)
    phone.place(img, phx, phy, phone.screen("04-answer"))
    # left: message
    x, colw = R.M + 30, FW - 2 * R.M - phone.w - 40
    f, lines = R.fit(d, "Nuk di çfarë t'i dhurosh?", "Bold", colw, 330, start=84, minimum=56)
    y = R.lines_at(d, (x, 360), lines, f, (255, 255, 255)) + 18
    fs = R.font("Medium", 34)
    y = R.lines_at(d, (x, y), R.wrap(d, "Shkruaj për kë është, çfarë i pëlqen dhe buxhetin. Ndihmësi i "
                                        "dhuratave të jep ide nga 185 dyqane.", fs, colw), fs, (190, 190, 190),
                   lh=1.3) + 34
    # mini example bubble (the real question)
    fq = R.font("Medium", 29)
    ql = R.wrap(d, "„dhuratë për babain, i pëlqen kafeja, deri 5000 lekë”", fq, colw - 44)
    bh = len(ql) * 38 + 36
    d.rounded_rectangle((x, y, x + colw, y + bh), radius=26, fill=C["blue"])
    R.lines_at(d, (x + 22, y + 18), ql, fq, (255, 255, 255), lh=1.3)
    y += bh + 40
    # CTA pill (sized to the column)
    hh = 78
    fb = R.font("Bold", 31)
    w = d.textlength("Gjej një dhuratë", font=fb) + hh * 1.5
    d.rounded_rectangle((x, y, x + w, y + hh), radius=hh / 2, fill=C["blue"])
    gift_icon(d, x + hh * 0.6, y + hh / 2 + 3, hh * 0.2)
    d.text((x + hh * 1.02, y + hh / 2), "Gjej një dhuratë", font=fb, fill=(255, 255, 255), anchor="lm")
    fsub = R.font("Medium", 36)
    R.lines_at(d, (R.M, 1140), ["Provoje falas, pa llogari."], fsub, C["ink"])
    R.footer(img, FH - 150, C, CFG)
    img.convert("RGB").save(out / "feed.jpg", quality=93)


CAPTION = """🎁 Nuk di çfarë t'i dhurosh? Provo Ndihmësin e ri të dhuratave te kutablej.com!

Shkruaj për kë është dhurata, çfarë i pëlqen dhe sa do të shpenzosh, p.sh. „dhuratë për babain, i pëlqen kafeja, deri 5000 lekë”, dhe merr ide nga 185 dyqane online shqiptare, me çmimet e sotme. Pastaj blen direkt te dyqani. Falas, pa llogari. Çmimet mund të ndryshojnë.

👉 Linku në bio, kliko „Gjej një dhuratë”.

🎄 Not sure what to gift? Try our new Gift Helper on kutablej.com: say who it's for, what they like and your budget, and get ideas from 185 Albanian online shops. Free, no account needed.

#kutablej #dhurata #gezuarfestat #shqiperi #kosova"""


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "promo" / "chatbot"
    out.mkdir(parents=True, exist_ok=True)
    make_feed(out)
    make_story(out)
    (out / "caption.txt").write_text(CAPTION, encoding="utf-8")
    if "--no-video" not in sys.argv:
        print(f"video {make_video(out):.1f} s")
