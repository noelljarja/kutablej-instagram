"""Read live numbers, categories and current deals from the kutablej homepage.

Posts then quote real figures ("279 432 produkte nga 157 dyqane") and real
discounted products instead of made-up claims. Every field is optional: if
the site cannot be reached, the bot falls back to config.yaml.
"""
from __future__ import annotations

import html
import io
import re
from dataclasses import dataclass, field, asdict

import requests
from PIL import Image

UA = {"User-Agent": "Mozilla/5.0 (compatible; kutablej-instagram-bot/1.0)"}


@dataclass
class Deal:
    name: str
    price: str
    old_price: str | None
    discount: int | None
    shop: str
    image_url: str | None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SiteData:
    products: str | None = None          # "279 432"
    shops: str | None = None             # "157"
    categories: list[tuple[str, str]] = field(default_factory=list)  # [("Elektronikë", "17 293")]
    deals: list[Deal] = field(default_factory=list)
    source: str | None = None            # which URL was read

    def summary(self) -> dict:
        return {"products": self.products, "shops": self.shops,
                "categories": [f"{n} ({c} produkte)" for n, c in self.categories]}


def _text(s: str) -> str:
    return html.unescape(re.sub(r"<!-- -->|<[^>]+>", "", s)).strip()


def fetch(urls: str | list[str]) -> SiteData:
    """Read the first URL that serves the Ku ta blej? homepage."""
    for url in [urls] if isinstance(urls, str) else urls:
        try:
            r = requests.get(url, headers=UA, timeout=30)
        except requests.RequestException:
            continue
        if r.ok and "produkte nga" in r.text:
            data = parse(r.text)
            data.source = url
            return data
    return SiteData()


def parse(page: str) -> SiteData:
    data = SiteData()

    m = re.search(r"([\d\s  ]+)\s*produkte nga\s*([\d\s  ]+)\s*dyqane", _text(page))
    if m:
        data.products = re.sub(r"\s+", " ", m.group(1)).strip()
        data.shops = re.sub(r"\s+", "", m.group(2))

    # Category tiles: <a href="/category/..."> ... <div>Elektronikë</div><div>17 293 produkte</div>
    for name, count in re.findall(r'href="/category/[^"]+".*?<div class="font-medium[^"]*">([^<]{3,40})</div>'
                                  r'<div[^>]*>([\d\s\u00a0\u202f]+?)(?:<!-- -->)?\s*produkte', page, re.S):
        item = (_text(name), re.sub(r"\s+", " ", count).strip())
        if item not in data.categories:
            data.categories.append(item)

    # Product cards: <a href="/out/..." title="Shiko te SHOP"> ... </a>
    for card in re.findall(r'<a href="/out/[^"]*"[^>]*title="Shiko te ([^"]+)"[^>]*>(.*?)</a>', page, re.S):
        shop, body = card
        name = re.search(r"<h3[^>]*>(.*?)</h3>", body, re.S)
        prices = re.findall(r"<span[^>]*>([^<]*(?:Lekë|€|CHF|MKD|den)[^<]*)</span>", body)
        if not name or not prices:
            continue
        img = re.search(r'<img[^>]+src="([^"]+)"', body)
        disc = re.search(r">-(?:<!-- -->)?(\d+)(?:<!-- -->)?%<", body)
        data.deals.append(Deal(
            name=_text(name.group(1)), price=_text(prices[0]),
            old_price=_text(prices[1]) if len(prices) > 1 else None,
            discount=int(disc.group(1)) if disc else None,
            shop=html.unescape(shop), image_url=html.unescape(img.group(1)) if img else None,
        ))
    return data


def download_image(url: str | None) -> Image.Image | None:
    if not url:
        return None
    # Ask for a larger size than the 300x300 thumbnail when the shop uses WordPress-style names.
    candidates = [re.sub(r"-\d{2,4}x\d{2,4}(\.\w+)$", r"\1", url), url]
    for u in dict.fromkeys(candidates):
        try:
            r = requests.get(u, headers=UA, timeout=30)
            if r.ok and r.headers.get("content-type", "").startswith("image"):
                return Image.open(io.BytesIO(r.content)).convert("RGBA")
        except (requests.RequestException, OSError):
            continue
    return None
