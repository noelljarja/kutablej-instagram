"""kutablej.com Instagram autopost.

  python -m autopost.main generate [--sample] [--layout search|dark|deal]
      Writes copy + images to posts/<run_id>/ and prints the run id.
  python -m autopost.main publish <run_id>
      Uploads the images and publishes the feed post + story.
  python -m autopost.main refresh-token
      Prints a refreshed long-lived Instagram token (Instagram Login tokens only).
  python -m autopost.main check
      Tests the Instagram token and account ID without posting.
  python -m autopost.main due [--history FILE]
      Prints true/false: does the latest posting slot still need a post?
  python -m autopost.main merge-history FILE
      Merges a saved copy of this run's history into state/history.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import content as content_mod
from . import hosting, instagram, render, schedule, site

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "posts"
HISTORY = ROOT / "state" / "history.json"


def load_cfg() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def load_history() -> list[dict]:
    return json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else []


def save_history(history: list[dict]) -> None:
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(history[-200:], ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_generate(args) -> str:
    cfg = load_cfg()
    history = load_history()
    run_id = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    out = POSTS / run_id
    out.mkdir(parents=True, exist_ok=True)

    live = site.fetch(cfg["brand"]["site_urls"])
    print(f"Site ({live.source or 'unreachable, using fallback numbers'}): {live.products} products, {live.shops} shops, {len(live.categories)} categories, "
          f"{len(live.deals)} deals", file=sys.stderr)
    if args.sample:
        post = content_mod.sample(cfg, live, deal=args.layout == "deal")
    else:
        post = content_mod.generate(cfg, history, live)

    if post.deal:
        layout = "deal"
    else:  # alternate the two other looks for a varied grid
        last = next((h.get("layout") for h in reversed(history) if h.get("layout") != "deal"), "dark")
        layout = args.layout if args.layout in ("search", "dark") else ("search" if last == "dark" else "dark")
    product_img = site.download_image(post.deal.get("image_url")) if post.deal else None
    render.render(post, cfg, out, layout, product_img)
    caption = post.full_caption(cfg["hashtags"]["core"], cfg["hashtags"].get("max", 5))
    (out / "caption.txt").write_text(caption, encoding="utf-8")
    (out / "content.json").write_text(json.dumps(post.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    history.append({"run_id": run_id, "status": "generated", "layout": layout, **post.to_dict()})
    save_history(history)
    print(run_id)
    return run_id


def cmd_publish(args) -> None:
    out = POSTS / args.run_id
    caption = (out / "caption.txt").read_text(encoding="utf-8")
    urls = hosting.publish_files([out / "feed.jpg", out / "story.jpg"], args.run_id)
    print("Image URLs:", urls, file=sys.stderr)

    result = {"feed_id": None, "story_id": None, "errors": []}
    try:
        result["feed_id"] = instagram.post_image(urls["feed"], caption)
    except Exception as e:  # keep going so the story still goes out
        result["errors"].append(f"feed: {e}")
    try:
        result["story_id"] = instagram.post_story(urls["story"])
    except Exception as e:
        result["errors"].append(f"story: {e}")

    history = load_history()
    for h in history:
        if h.get("run_id") == args.run_id:
            h.update(status="published" if not result["errors"] else "partial", **result)
    save_history(history)
    print(json.dumps(result, indent=2))
    if result["errors"]:
        sys.exit(1)


def cmd_refresh(_args) -> None:
    if not instagram._token().startswith("IG"):
        # Unified/Facebook login (EAA...) tokens can't be renewed this way; business
        # system-user tokens are normally created without an expiry date.
        print("Not an Instagram Login token; nothing to refresh.", file=sys.stderr)
        return
    print(instagram.refresh_token())


def cmd_check(_args) -> None:
    me = instagram.whoami()
    print(f"Instagram connection OK: @{me.get('username')} (id {me.get('id')}) "
          f"via {instagram.api_host()}")


def cmd_merge_history(args) -> None:
    """Add this run's entries (from a saved copy) to the freshly pulled history.

    Used instead of a git merge, which can leave conflict markers in the JSON."""
    mine = json.loads(Path(args.mine).read_text(encoding="utf-8"))
    merged = {h["run_id"]: h for h in load_history()}
    for h in mine:
        if h.get("run_id") not in merged or h.get("feed_id") or h.get("story_id") \
                or merged[h["run_id"]].get("status") == "generated":
            merged[h["run_id"]] = h
    save_history(sorted(merged.values(), key=lambda h: h.get("run_id", "")))


def cmd_due(args) -> None:
    history = json.loads(Path(args.history).read_text(encoding="utf-8")) if args.history else load_history()
    due, why = schedule.is_due(datetime.now(timezone.utc), history, load_cfg())
    print(why, file=sys.stderr)
    print("true" if due else "false")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--sample", action="store_true", help="use built-in sample copy, no API call")
    g.add_argument("--layout", choices=list(render.LAYOUTS))
    g.set_defaults(func=cmd_generate)
    pub = sub.add_parser("publish")
    pub.add_argument("run_id")
    pub.set_defaults(func=cmd_publish)
    sub.add_parser("refresh-token").set_defaults(func=cmd_refresh)
    sub.add_parser("check", help="test the Instagram token and account ID").set_defaults(func=cmd_check)
    mh = sub.add_parser("merge-history", help="merge a saved history copy into state/history.json")
    mh.add_argument("mine")
    mh.set_defaults(func=cmd_merge_history)
    d = sub.add_parser("due", help="is a post due now?")
    d.add_argument("--history", help="read this history file instead of state/history.json")
    d.set_defaults(func=cmd_due)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
