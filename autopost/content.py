"""Generate the copy for one Instagram post + story with Claude."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import anthropic

SCHEMA = {
    "type": "object",
    "properties": {
        "headline_sq": {"type": "string", "description": "Albanian headline for the image, max 7 words"},
        "headline_en": {"type": "string", "description": "English version of the headline, max 7 words"},
        "subline_sq": {"type": "string", "description": "Albanian supporting line for the image, max 12 words"},
        "badge": {"type": "string", "description": "1-3 word sticker text, e.g. 'E RE', 'DHURATË', 'DIASPORA'"},
        "caption": {"type": "string", "description": "Full Instagram caption: Albanian first, blank line, English. Ends with a call to action pointing to the link in bio. No hashtags here."},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "2-4 extra hashtags most relevant to this post, each starting with #"},
        "story_headline_sq": {"type": "string", "description": "Very short Albanian story text, max 5 words"},
        "story_cta": {"type": "string", "description": "Story call to action, max 4 words, Albanian"},
    },
    "required": ["headline_sq", "headline_en", "subline_sq", "badge", "caption",
                 "hashtags", "story_headline_sq", "story_cta"],
    "additionalProperties": False,
}

SYSTEM = """You are the social media copywriter for {name} ({url}), an Albanian e-commerce site.
Goal: grow the Instagram account and send visitors to the site, from Albania, Kosovo and the Albanian diaspora abroad.

About the brand:
{description}
Tagline: {tagline_sq} / {tagline_en}
Categories: {categories}

Facts you may state (state nothing beyond these):
{facts}

Rules:
- Write natural, warm, modern Albanian (standard Albanian with correct ë and ç), like a local brand would, not a translation. English second.
- Never invent prices, discounts, promo codes, delivery times, free shipping or other promises that are not in the facts.
- Instagram captions cannot contain clickable links, so point people to the link in bio ({url}).
- Keep image text very short: it is read in under two seconds on a phone.
- Use at most 3 emoji in the caption. Use no emoji in headlines, badges or story text.
- Each post must feel different from the recent ones listed by the user."""


@dataclass
class PostContent:
    theme: str
    headline_sq: str
    headline_en: str
    subline_sq: str
    badge: str
    caption: str
    hashtags: list[str]
    story_headline_sq: str
    story_cta: str

    def full_caption(self, core_tags: list[str], max_tags: int = 5) -> str:
        tags: list[str] = []
        for t in [*core_tags, *self.hashtags]:
            t = "#" + t.lstrip("#").replace(" ", "")
            if t.lower() not in {x.lower() for x in tags}:
                tags.append(t)
        return f"{self.caption.strip()}\n\n{' '.join(tags[:max_tags])}"

    def to_dict(self) -> dict:
        return asdict(self)


def pick_theme(cfg: dict, history: list[dict]) -> dict:
    recent = [h.get("theme") for h in history[-3:]]
    choices = [t for t in cfg["themes"] if t["id"] not in recent] or cfg["themes"]
    return random.choice(choices)


def generate(cfg: dict, history: list[dict], now: datetime | None = None) -> PostContent:
    now = now or datetime.now(timezone.utc)
    theme = pick_theme(cfg, history)
    b = cfg["brand"]
    system = SYSTEM.format(
        name=b["name"], url=b["url"], description=b["description"].strip(),
        tagline_sq=b["tagline_sq"], tagline_en=b["tagline_en"],
        categories=", ".join(b["categories"]),
        facts="\n".join(f"- {f}" for f in b["facts"]),
    )
    recent = [
        {"theme": h.get("theme"), "headline": h.get("headline_sq"), "caption_start": h.get("caption", "")[:120]}
        for h in history[-cfg.get("history_window", 12):]
    ]
    user = (
        f"Now in Albania: {now.astimezone(ZoneInfo('Europe/Tirane')):%A %d %B %Y, %H:%M}.\n"
        f"Theme for this post: {theme['id']}: {theme['brief']}\n"
        f"Hashtag ideas (pick at most 4): {' '.join(cfg['hashtags']['pool'])}\n\n"
        f"Recent posts (do not repeat their headlines or openings):\n{json.dumps(recent, ensure_ascii=False, indent=1)}\n\n"
        "Write one feed post and one matching story."
    )

    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=cfg.get("model", "claude-opus-5-5"),
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={
            "effort": cfg.get("effort", "medium"),
            "format": {"type": "json_schema", "schema": SCHEMA},
        },
        # If the main model declines, the API retries on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined to write this post: {response.stop_details}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Claude's answer was cut off (max_tokens)")
    text = next(blk.text for blk in response.content if blk.type == "text")
    data = json.loads(text)
    return PostContent(theme=theme["id"], **data)


def sample(cfg: dict) -> PostContent:
    """Fixed content for testing the design without calling the API."""
    return PostContent(
        theme="brand_hook",
        headline_sq="Ku ta blej? Këtu, me një klik.",
        headline_en="Where do I buy it? Right here.",
        subline_sq="Gjithçka që kërkon, në një vend, me dorëzim në shtëpi.",
        badge="E RE",
        caption=("Sa herë e ke pyetur veten \"ku ta blej?\" 🤔 Tani përgjigjja është e thjeshtë: "
                 "kutablej.com. Porosit online dhe merre në derë.\n\n"
                 "How many times have you asked \"where do I buy it?\" Now the answer is easy: "
                 "kutablej.com. Order online, delivered to your door.\n\n👉 Linku në bio / Link in bio"),
        hashtags=["#tirana", "#kosova", "#diaspora", "#shoponline", "#dhurata", "#shqiptaret",
                  "#onlineshopping", "#albanian"],
        story_headline_sq="Ku ta blej?",
        story_cta="Vizito kutablej.com",
    )
