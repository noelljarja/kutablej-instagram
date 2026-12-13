"""Decide whether a post is due.

GitHub only starts scheduled workflows on a best-effort basis: runs come late or
not at all. So the workflow wakes up every hour and this module decides whether
the most recent posting slot still needs a post.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

DEFAULTS = {
    "timezone": "Europe/Tirane",
    "times_local": ["02:17", "08:17", "14:17", "20:17"],
    "min_gap_hours": 3,
}
EARLY = timedelta(minutes=30)  # a post this long before a slot still counts for it


def _settings(cfg: dict) -> dict:
    return {**DEFAULTS, **(cfg.get("schedule") or {})}


def latest_slot(now: datetime, cfg: dict) -> datetime:
    """The most recent posting time at or before `now`, in UTC."""
    s = _settings(cfg)
    tz = ZoneInfo(s["timezone"])
    local_now = now.astimezone(tz)
    best = None
    for days_back in (0, 1):
        day = (local_now - timedelta(days=days_back)).date()
        for t in s["times_local"]:
            hh, mm = (int(x) for x in t.split(":"))
            slot = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz)
            if slot <= local_now and (best is None or slot > best):
                best = slot
    return best.astimezone(timezone.utc)


def posted_times(history: list[dict]) -> list[datetime]:
    """UTC times of runs that actually put something on Instagram."""
    out = []
    for h in history:
        if not (h.get("feed_id") or h.get("story_id")):
            continue
        try:
            out.append(datetime.strptime(h["run_id"], "%Y-%m-%d-%H%M").replace(tzinfo=timezone.utc))
        except (KeyError, ValueError):
            pass
    return sorted(out)


def is_due(now: datetime, history: list[dict], cfg: dict) -> tuple[bool, str]:
    s = _settings(cfg)
    slot = latest_slot(now, cfg)
    posts = posted_times(history)
    last = posts[-1] if posts else None
    slot_txt = slot.astimezone(ZoneInfo(s["timezone"])).strftime("%H:%M")
    if last and last >= slot - EARLY:
        return False, f"slot {slot_txt} already posted (run {last:%Y-%m-%d %H:%M} UTC)"
    gap = timedelta(hours=float(s["min_gap_hours"]))
    if last and now - last < gap:
        return False, (f"slot {slot_txt} not posted, but the last post ({last:%H:%M} UTC) "
                       f"is under {s['min_gap_hours']} h old; waiting")
    return True, f"slot {slot_txt} ({s['timezone']}) has no post yet"
