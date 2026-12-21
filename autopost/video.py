"""Turn the holiday story image into a short Reel: falling snow, twinkling lights, carol music."""
from __future__ import annotations

import math
import random
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import render

FPS = 30


def _halos(size, story=True):
    """Two glow layers (alternate bulbs) that pulse out of phase."""
    W, H = size
    pos = render.light_positions(W, 70, 70, story)
    r = 15
    layers = []
    for parity in (0, 1):
        im = Image.new("RGB", size, (0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, (x, by, name) in enumerate(pos):
            if i % 2 != parity:
                continue
            col = render.FESTIVE.get(name) or {"blue": (65, 100, 254), "orange": (254, 99, 55)}[name]
            cy = by + r * 1.6
            d.ellipse((x - r * 2.6, cy - r * 2.6, x + r * 2.6, cy + r * 2.6), fill=tuple(int(v * .55) for v in col))
            d.ellipse((x - r * 0.9, cy - r * 1.2, x + r * 0.9, cy + r * 1.2), fill=(150, 150, 150))
        layers.append(np.asarray(im.crop((0, 0, W, 260)).filter(ImageFilter.GaussianBlur(14)), dtype=np.float32))
    return layers


class Snow:
    def __init__(self, size, n=110, seed=1):
        self.W, self.H = size
        rnd = random.Random(seed)
        self.p = [dict(x=rnd.uniform(0, self.W), y=rnd.uniform(-self.H, self.H), r=rnd.uniform(3, 9),
                       v=rnd.uniform(70, 170), sway=rnd.uniform(10, 35), ph=rnd.uniform(0, 6.28),
                       a=rnd.randint(170, 240)) for _ in range(n)]

    def draw(self, t: float) -> Image.Image:
        layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for f in self.p:
            y = (f["y"] + f["v"] * t * (f["r"] / 6)) % (self.H + 40) - 20
            x = f["x"] + f["sway"] * math.sin(f["ph"] + t * 1.3)
            r = f["r"]
            # faint grey rim so flakes also show on the light canvas
            d.ellipse((x - r - 1.5, y - r - 1.5, x + r + 1.5, y + r + 1.5), fill=(120, 130, 150, 60))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, f["a"]))
        return layer


def make(story_jpg: Path, wav: Path, out: Path, seconds: float) -> Path:
    base = Image.open(story_jpg).convert("RGB")
    size = base.size
    halos = _halos(size)
    snow = Snow(size)
    frames = int(seconds * FPS)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-",
           "-i", str(wav),
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    base_np = np.asarray(base, dtype=np.float32)
    try:
        for k in range(frames):
            t = k / FPS
            fr = base_np.copy()
            a = 0.5 + 0.5 * math.sin(t * 4.2)
            fr[:260] = np.minimum(255, fr[:260] + a * halos[0] + (1 - a) * halos[1])
            img = Image.fromarray(fr.astype(np.uint8)).convert("RGBA")
            img.alpha_composite(snow.draw(t))
            if k < 8:   # quick fade-in from the brand canvas
                img = Image.blend(Image.new("RGBA", size, (236, 241, 246, 255)), img, (k + 1) / 9)
            proc.stdin.write(img.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed to encode the reel")
    return out
