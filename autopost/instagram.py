"""Publish a feed image and a story through the Instagram Graph API (content publishing).

Requires an Instagram Business account (stories cannot be published to Creator accounts).

Env vars:
  IG_ACCESS_TOKEN   access token with content-publish permission
  IG_USER_ID        the Instagram professional account ID
  IG_API_HOST       optional override. By default the host follows the token:
                    EAA... (Unified/Facebook login) -> graph.facebook.com,
                    IG...  (Instagram Login)        -> graph.instagram.com
  IG_API_VERSION    default v25.0
"""
from __future__ import annotations

import os
import time

import requests


class InstagramError(RuntimeError):
    pass


def api_host() -> str:
    explicit = os.environ.get("IG_API_HOST", "").strip()
    if explicit:
        return explicit
    return "graph.facebook.com" if _token().startswith("EAA") else "graph.instagram.com"


def _base() -> str:
    host = api_host()
    return f"https://{host}/{os.environ.get('IG_API_VERSION', 'v25.0')}"


def _token() -> str:
    # Tolerate copy-paste debris: spaces, newlines, quotes, a "Bearer " prefix.
    return os.environ["IG_ACCESS_TOKEN"].strip().strip('"\'').removeprefix("Bearer ").strip()


def _hint(message: str) -> str:
    if "access token" not in message.lower():
        return ""
    t, host = _token(), api_host()
    kind = ("an Instagram Login token (starts with IG)" if t.startswith("IG") else
            "a Facebook token (starts with EAA)" if t.startswith("EAA") else
            f"not a recognised token (starts with {t[:3]!r}, {len(t)} characters)")
    tip = ""
    if t.startswith("EAA") and host == "graph.instagram.com":
        tip = " Facebook tokens need the IG_API_HOST variable set to graph.facebook.com."
    elif t.startswith("IG") and host != "graph.instagram.com":
        tip = " Instagram Login tokens need IG_API_HOST=graph.instagram.com."
    elif not t.startswith(("IG", "EAA")):
        tip = " Copy the whole token again from the Meta app (API setup with Instagram login > Generate token)."
    return f" [The IG_ACCESS_TOKEN secret looks like {kind}; host is {host}.{tip}]"


def _call(method: str, path: str, **params) -> dict:
    params["access_token"] = _token()
    r = requests.request(method, f"{_base()}/{path}", data=params if method == "POST" else None,
                         params=params if method == "GET" else None, timeout=60)
    data = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in data:
        err = data.get("error", {})
        msg = err.get("message", r.text)
        raise InstagramError(f"{method} {path} -> {r.status_code}: {msg}{_hint(msg)}")
    return data


def _wait_ready(container_id: str, timeout_s: int = 600) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        status = _call("GET", container_id, fields="status_code,status").get("status_code")
        if status == "FINISHED":
            return
        if status in {"ERROR", "EXPIRED"}:
            detail = _call("GET", container_id, fields="status").get("status", "")
            raise InstagramError(f"Media container {container_id} failed: {status} {detail}".strip())
        time.sleep(5)
    raise InstagramError(f"Media container {container_id} not ready after {timeout_s}s")


def _publish(container_id: str) -> str:
    _wait_ready(container_id)
    return _call("POST", f"{os.environ['IG_USER_ID']}/media_publish", creation_id=container_id)["id"]


def post_image(image_url: str, caption: str) -> str:
    c = _call("POST", f"{os.environ['IG_USER_ID']}/media", image_url=image_url, caption=caption)
    return _publish(c["id"])


def post_story(image_url: str) -> str:
    c = _call("POST", f"{os.environ['IG_USER_ID']}/media", image_url=image_url, media_type="STORIES")
    return _publish(c["id"])


def whoami() -> dict:
    """Check the token and account ID without posting anything."""
    return _call("GET", os.environ["IG_USER_ID"], fields="id,username")


def refresh_token() -> str:
    """Extend a long-lived Instagram Login token by another 60 days; returns the new token."""
    r = requests.get("https://graph.instagram.com/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": _token()},
                     timeout=60)
    data = r.json()
    if "access_token" not in data:
        raise InstagramError(f"Token refresh failed: {data}")
    return data["access_token"]


def _upload_video(media_type: str, mp4, **params) -> str:
    """Resumable upload: create the container, then send the file bytes straight to Instagram
    (no public URL needed). Returns the container id."""
    c = _call("POST", f"{os.environ['IG_USER_ID']}/media", media_type=media_type, upload_type="resumable", **params)
    data = open(mp4, "rb").read()
    r = requests.post(c["uri"], data=data, timeout=300, headers={
        "Authorization": f"OAuth {_token()}", "offset": "0", "file_size": str(len(data))})
    if r.status_code >= 400:
        raise InstagramError(f"Video upload -> {r.status_code}: {r.text[:300]}")
    return c["id"]


def post_reel(mp4, caption: str, cover_url: str | None = None) -> str:
    extra = {"cover_url": cover_url} if cover_url else {}
    return _publish(_upload_video("REELS", mp4, caption=caption, share_to_feed="true", **extra))


def post_video_story(mp4) -> str:
    return _publish(_upload_video("STORIES", mp4))
