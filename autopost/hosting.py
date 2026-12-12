"""Put the rendered images at a public URL, because the Instagram API fetches images by URL.

Two options, chosen with the IMAGE_HOST environment variable:

  ftp     Upload to your own web hosting (e.g. Hostinger) over FTPS, so images are
          served from your domain, e.g. https://kutablej.com/ig/2026-12-12-1317/feed.jpg
          Needs: FTP_HOST, FTP_USER, FTP_PASSWORD, FTP_DIR (folder under the web root,
          e.g. public_html/ig) and PUBLIC_BASE_URL (e.g. https://kutablej.com/ig).

  github  Use the copy committed to this repository and serve it from
          raw.githubusercontent.com. Only works if the repository is PUBLIC.
          Needs: GITHUB_REPOSITORY (set automatically in Actions), optional MEDIA_BRANCH.
"""
from __future__ import annotations

import ftplib
import os
from pathlib import Path


def publish_files(files: list[Path], run_id: str) -> dict[str, str]:
    mode = (os.environ.get("IMAGE_HOST") or "github").lower()
    if mode == "ftp":
        return _ftp(files, run_id)
    if mode == "github":
        return _github(files, run_id)
    raise ValueError(f"Unknown IMAGE_HOST={mode!r} (use 'ftp' or 'github')")


def _ftp(files: list[Path], run_id: str) -> dict[str, str]:
    host = os.environ["FTP_HOST"]
    base_dir = os.environ.get("FTP_DIR", "public_html/ig").strip("/")
    base_url = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    if not base_url.startswith("http"):
        raise RuntimeError("IMAGE_HOST=ftp needs the PUBLIC_BASE_URL variable, e.g. https://kutablej.com/ig "
                           "(an address that serves the uploaded folder). Or use IMAGE_HOST=github.")
    ftp = ftplib.FTP_TLS(host, timeout=60)
    ftp.login(os.environ["FTP_USER"], os.environ["FTP_PASSWORD"])
    ftp.prot_p()
    for part in [*base_dir.split("/"), run_id]:
        try:
            ftp.cwd(part)
        except ftplib.error_perm:
            ftp.mkd(part)
            ftp.cwd(part)
    urls = {}
    for f in files:
        with f.open("rb") as fh:
            ftp.storbinary(f"STOR {f.name}", fh)
        urls[f.stem] = f"{base_url}/{run_id}/{f.name}"
    ftp.quit()
    return urls


def _github(files: list[Path], run_id: str) -> dict[str, str]:
    # The workflow commits posts/<run_id>/ and pushes before publishing.
    repo = os.environ["GITHUB_REPOSITORY"]
    branch = os.environ.get("MEDIA_BRANCH") or os.environ.get("GITHUB_REF_NAME", "main")
    return {f.stem: f"https://raw.githubusercontent.com/{repo}/{branch}/posts/{run_id}/{f.name}" for f in files}
