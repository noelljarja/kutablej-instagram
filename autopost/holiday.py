"""Holiday mode (Christmas / New Year): dates, greeting and copy focus by day."""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Tirane")


def _md(s: str) -> tuple[int, int]:
    m, d = s.split("-")
    return int(m), int(d)


def active(cfg: dict, now: datetime | None = None) -> bool:
    h = cfg.get("holiday") or {}
    if not h.get("enabled", True) or "start" not in h:
        return False
    today = (now or datetime.now(timezone.utc)).astimezone(TZ)
    md = (today.month, today.day)
    start, end = _md(h["start"]), _md(h["end"])
    if start <= end:
        return start <= md <= end
    return md >= start or md <= end          # window over New Year


def stage(now: datetime | None = None) -> dict:
    """Greeting on the image + what the copy should focus on today."""
    t = (now or datetime.now(timezone.utc)).astimezone(TZ)
    ny = t.year + 1 if t.month == 12 else t.year
    if t.month == 12 and t.day < 24:
        return {"greeting": "Gëzuar Festat!",
                "brief": f"Run-up to Christmas and New Year {ny}: gift ideas and gift shopping. In Albania "
                         "New Year (Viti i Ri) is the big gift night, so mention both. Warm, festive tone."}
    if t.month == 12 and t.day <= 26:
        return {"greeting": "Gëzuar Krishtlindjet!",
                "brief": "It is Christmas (24-26 December). Wish everyone 'Gëzuar Krishtlindjet', then a light "
                         f"nudge: New Year {ny} gifts and preparations are next."}
    if t.month == 12:
        return {"greeting": f"Drejt {ny}!",
                "brief": f"Last days before New Year {ny}: last-minute gifts, party outfits, decorations, "
                         "kitchen and drinks for the New Year's Eve dinner. Festive, a little urgent."}
    if t.day <= 2:
        return {"greeting": f"Gëzuar {t.year}!",
                "brief": f"Wish everyone 'Gëzuar Vitin e Ri {t.year}!'. Light, warm, thank followers; "
                         "product angle: what you want to treat yourself to in the new year."}
    if t.day <= 5:
        return {"greeting": "Gëzuar Festat!",
                "brief": "Right after New Year: January sales are starting, compare prices before buying, "
                         "returning-to-routine products (sport, home, school/office)."}
    return {"greeting": "Gëzuar Krishtlindjet!",
            "brief": "6-7 January: Orthodox Christmas, wish 'Gëzuar Krishtlindjet' to those celebrating "
                     "(Albania has both traditions). Product angle: January sales, compare prices."}
