"""Publish a feed image and a story through the Instagram Graph API (content publishing).

Requires an Instagram Business account (stories cannot be published to Creator accounts).

Env vars:
  IG_ACCESS_TOKEN   long-lived access token with content-publish permission
  IG_USER_ID        the Instagram professional account ID
  IG_API_HOST       graph.instagram.com (Instagram Login, default) or graph.facebook.com
                    (if you connect the account through a Facebook Page)
  IG_API_VERSION    default v25.0
"""
from __future__ import annotations

import os
import time

import requests


class InstagramError(RuntimeError):
    pass


def _base() -> str:
    host = os.environ.get("IG_API_HOST", "graph.instagram.com")
    return f"https://{host}/{os.environ.get('IG_API_VERSION', 'v25.0')}"


def _call(method: str, path: str, **params) -> dict:
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    r = requests.request(method, f"{_base()}/{path}", data=params if method == "POST" else None,
                         params=params if method == "GET" else None, timeout=60)
    data = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in data:
        err = data.get("error", {})
        raise InstagramError(f"{method} {path} -> {r.status_code}: {err.get('message', r.text)}")
    return data


def _wait_ready(container_id: str, timeout_s: int = 300) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        status = _call("GET", container_id, fields="status_code,status").get("status_code")
        if status == "FINISHED":
            return
        if status in {"ERROR", "EXPIRED"}:
            raise InstagramError(f"Media container {container_id} failed: {status}")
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


def refresh_token() -> str:
    """Extend a long-lived Instagram Login token by another 60 days; returns the new token."""
    r = requests.get("https://graph.instagram.com/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": os.environ["IG_ACCESS_TOKEN"]},
                     timeout=60)
    data = r.json()
    if "access_token" not in data:
        raise InstagramError(f"Token refresh failed: {data}")
    return data["access_token"]
