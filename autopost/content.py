"""Generate the copy for one Instagram post + story with a language model (Gemini or Claude)."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import holiday, llm
from .site import SiteData, Deal

SCHEMA = {
    "type": "object",
    "properties": {
        "headline_sq": {"type": "string", "description": "Albanian headline for the image, max 7 words"},
        "headline_en": {"type": "string", "description": "English version of the headline, max 7 words"},
        "subline_sq": {"type": "string", "description": "Albanian supporting line for the image, max 12 words"},
        "search_query": {"type": "string", "description": "A real product search a shopper would type, shown in the search bar on the image: a concrete product, brand or model, 1-4 words, lowercase, e.g. 'fshesë me korrent', 'iphone 15', 'atlete nike', 'karrige zyre'. Pick one that fits the post (for a category post, a typical product from that category; for a deal, the product). Never a phrase about the site itself such as 'krahaso dyqanet' or 'kërko produkte'."},
        "caption": {"type": "string", "description": "Full Instagram caption: Albanian first, blank line, English. Ends with a call to action pointing to the link in bio. No hashtags here."},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "2-4 extra hashtags most relevant to this post, each starting with #"},
        "story_headline_sq": {"type": "string", "description": "Very short Albanian story text, max 5 words"},
        "story_cta": {"type": "string", "description": "Story call to action, max 4 words, Albanian"},
    },
    "required": ["headline_sq", "headline_en", "subline_sq", "search_query", "caption",
                 "hashtags", "story_headline_sq", "story_cta"],
    "additionalProperties": False,
}

SYSTEM = """You are the social media copywriter for {name} ({url}).
Goal: grow the Instagram account and bring people to the site, from Albania, Kosovo, North Macedonia, Montenegro and the Albanian diaspora.

What it is:
{description}
Tagline: {tagline_sq} / {tagline_en}

Facts you may state (and nothing beyond these and the live data in the user message):
{facts}

Rules:
- Ku ta blej? is a search engine, not a shop. Never say "order from us", "we deliver", "our products" or similar. People search here and buy at the shop.
- Write natural, warm, modern Albanian (standard Albanian, correct ë and ç), like a local brand would. English second.
- Quote numbers, prices and shop names exactly as given. Never invent prices, discounts, shops or counts.
- When you mention a price, add that prices can change ("Çmimet mund të ndryshojnë").
- Instagram captions cannot contain clickable links, so point people to the link in bio ({url}).
- Keep image text very short: it is read in under two seconds on a phone.
- At most 3 emoji in the caption, none in headlines or story text.
- Each post must feel different from the recent ones listed by the user."""


@dataclass
class PostContent:
    theme: str
    headline_sq: str
    headline_en: str
    subline_sq: str
    search_query: str
    caption: str
    hashtags: list[str]
    story_headline_sq: str
    story_cta: str
    stats: dict = field(default_factory=dict)        # {"products": "...", "shops": "..."}
    deal: dict | None = None                         # Deal.to_dict() for deal posts

    def full_caption(self, core_tags: list[str], max_tags: int = 5) -> str:
        tags: list[str] = []
        for t in [*core_tags, *self.hashtags]:
            t = "#" + t.lstrip("#").replace(" ", "")
            if t.lower() not in {x.lower() for x in tags}:
                tags.append(t)
        return f"{self.caption.strip()}\n\n{' '.join(tags[:max_tags])}"

    def to_dict(self) -> dict:
        return asdict(self)


def themes_for(cfg: dict, now: datetime | None = None) -> list[dict]:
    if holiday.active(cfg, now) and cfg["holiday"].get("themes"):
        return cfg["holiday"]["themes"]
    return cfg["themes"]


def pick_theme(cfg: dict, history: list[dict], site: SiteData, now: datetime | None = None) -> dict:
    recent = {h.get("theme") for h in history[-2:]}
    all_themes = themes_for(cfg, now)
    themes = [t for t in all_themes if t["id"] not in recent] or all_themes
    if not site.deals:
        themes = [t for t in themes if t["id"] != "deal_spotlight"] or themes
    return random.choices(themes, weights=[t.get("weight", 1) for t in themes])[0]


def pick_deal(site: SiteData, history: list[dict]) -> Deal | None:
    used = {(h.get("deal") or {}).get("name") for h in history}
    good = [d for d in site.deals if d.discount and d.discount >= 15 and d.name not in used and d.image_url]
    pool = good or [d for d in site.deals if d.name not in used] or site.deals
    if not pool:
        return None
    # Favour bigger discounts, keep some variety in shops.
    pool.sort(key=lambda d: d.discount or 0, reverse=True)
    return random.choice(pool[:12])


def stats_of(cfg: dict, site: SiteData) -> dict:
    fb = cfg["brand"].get("fallback_stats", {})
    return {"products": site.products or fb.get("products"), "shops": site.shops or fb.get("shops")}


def generate(cfg: dict, history: list[dict], site: SiteData, now: datetime | None = None) -> PostContent:
    now = now or datetime.now(timezone.utc)
    theme = pick_theme(cfg, history, site, now)
    festive = holiday.active(cfg, now)
    pool = cfg["hashtags"]["pool"] + (cfg["holiday"].get("hashtags", []) if festive else [])
    deal = pick_deal(site, history) if theme["id"] == "deal_spotlight" else None
    stats = stats_of(cfg, site)
    b = cfg["brand"]
    system = SYSTEM.format(
        name=b["name"], url=b["url"], description=b["description"].strip(),
        tagline_sq=b["tagline_sq"], tagline_en=b["tagline_en"],
        facts="\n".join(f"- {f}" for f in b["facts"]),
    )
    recent = [{"theme": h.get("theme"), "headline": h.get("headline_sq"), "caption_start": h.get("caption", "")[:120]}
              for h in history[-cfg.get("history_window", 12):]]
    live = {"products_total": stats["products"], "shops_total": stats["shops"],
            "categories": site.summary()["categories"]}
    user = (
        f"Now in Albania: {now.astimezone(ZoneInfo('Europe/Tirane')):%A %d %B %Y, %H:%M}.\n"
        f"Live data from the site right now: {json.dumps(live, ensure_ascii=False)}\n"
        + (f"Deal to feature: {json.dumps(deal.to_dict(), ensure_ascii=False)}\n" if deal else "")
        + (f"Holiday season: {holiday.stage(now)['brief']} The image already shows the greeting "
           f"'{holiday.stage(now)['greeting']}', so the headline should not repeat it. Give the caption a "
           "festive feel, but keep it about searching and comparing on the site.\n" if festive else "")
        + f"Theme for this post: {theme['id']}: {theme['brief']}\n"
        f"Hashtag ideas (pick at most 4{', include one holiday tag' if festive else ''}): {' '.join(pool)}\n\n"
        f"Recent posts (do not repeat their headlines or openings):\n{json.dumps(recent, ensure_ascii=False, indent=1)}\n\n"
        "Write one feed post and one matching story."
    )

    data = llm.complete_json(cfg, system, user, SCHEMA)
    return PostContent(theme=theme["id"], stats=stats, deal=deal.to_dict() if deal else None, **data)


def sample(cfg: dict, site: SiteData | None = None, deal: bool = False) -> PostContent:
    """Fixed copy for testing the design without calling the API."""
    site = site or SiteData()
    stats = stats_of(cfg, site)
    d = pick_deal(site, []) if deal else None
    if d:
        return PostContent(
            theme="deal_spotlight", stats=stats, deal=d.to_dict(),
            headline_sq="Oferta e ditës", headline_en="Deal of the day",
            subline_sq=f"Gjeta këtë te {d.shop}. Krahaso çmimet te kutablej.com.",
            search_query=d.name.lower()[:28],
            caption=(f"{d.name} te {d.shop}: {d.price}" + (f" në vend të {d.old_price}" if d.old_price else "")
                     + ". Çmimet mund të ndryshojnë, kontrollo te dyqani.\n\n"
                     f"{d.name} at {d.shop}: {d.price}. Prices can change.\n\n👉 Linku në bio / Link in bio"),
            hashtags=["#oferta", "#zbritje"], story_headline_sq="Oferta e ditës", story_cta="Kërko te kutablej.com")
    return PostContent(
        theme="search_hook", stats=stats,
        headline_sq="Ku ta blej? Kërkoje një herë.",
        headline_en="Where do I buy it? Search once.",
        subline_sq=f"{stats['products']} produkte nga {stats['shops']} dyqane online, në një vend.",
        search_query="fshesë me korrent",
        caption=("Po kërkon një fshesë me korrent dhe ke hapur 10 faqe dyqanesh? 🤯 "
                 f"Te Ku ta blej? kërkon një herë në {stats['shops']} dyqane online shqiptare "
                 "dhe blen direkt te dyqani.\n\n"
                 f"Looking for something and opened 10 shop tabs? Search {stats['shops']} Albanian "
                 "online shops at once on Ku ta blej?, then buy straight from the shop.\n\n👉 Linku në bio / Link in bio"),
        hashtags=["#blejonline", "#shqiptaret"],
        story_headline_sq="Ku ta blej?", story_cta="Kërko te kutablej.com")
