#!/usr/bin/env python3
"""Refresh data/github.json and assets/avatar.* from the GitHub REST API."""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USER = "mcxiaoyang-dev"
ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "github.json"
ASSETS = ROOT / "assets"
TZ = timezone(timedelta(hours=8))
PROXY = os.environ.get("GITHUB_API_PROXY", "http://127.0.0.1:38457").strip()
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
UA = f"{USER}.github.io static site (github.com/{USER})"


def fetch(url: str) -> tuple[bytes, str]:
    headers = {
        "User-Agent": UA,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(url, headers=headers)

    handlers = []
    if PROXY:
        handlers.append(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
    handlers.append(urllib.request.ProxyHandler({}))

    last_error: Exception | None = None
    for handler in handlers:
        opener = urllib.request.build_opener(handler)
        try:
            with opener.open(request, timeout=30) as response:
                return response.read(), response.headers.get("Content-Type", "")
        except Exception as exc:  # try the next route
            last_error = exc
    raise SystemExit(f"GitHub API request failed: {last_error}")


def fetch_json(url: str) -> dict | list:
    body, _ = fetch(url)
    return json.loads(body)


def main() -> None:
    print(f"Syncing @{USER} from the GitHub API …")
    user = fetch_json(f"https://api.github.com/users/{USER}")
    if not isinstance(user, dict) or user.get("message"):
        raise SystemExit(f"GitHub user lookup failed: {user}")

    repos = fetch_json(
        f"https://api.github.com/users/{USER}/repos"
        "?per_page=100&sort=pushed&direction=desc&type=owner"
    )
    if not isinstance(repos, list):
        raise SystemExit(f"GitHub repo lookup failed: {repos}")

    keep = (
        "id", "name", "full_name", "html_url", "description", "fork",
        "language", "stargazers_count", "forks_count", "open_issues_count",
        "topics", "pushed_at", "updated_at", "archived", "homepage",
        "default_branch",
    )
    cleaned = []
    for repo in repos:
        item = {key: repo.get(key) for key in keep}
        item["description"] = (repo.get("description") or "").strip()
        item["license"] = (repo.get("license") or {}).get("spdx_id")
        item["topics"] = repo.get("topics") or []
        cleaned.append(item)

    avatar_rel = "/assets/avatar.png"
    avatar_url = user.get("avatar_url") or ""
    avatar_path = None
    avatar_bytes = b""
    if avatar_url:
        separator = "&" if "?" in avatar_url else "?"
        avatar_bytes, content_type = fetch(f"{avatar_url}{separator}s=256")
        extension = ".png"
        if "jpeg" in content_type or "jpg" in content_type:
            extension = ".jpg"
        elif "webp" in content_type:
            extension = ".webp"
        avatar_path = ASSETS / f"avatar{extension}"
        avatar_rel = f"/assets/{avatar_path.name}"

    user_block = {
        key: user.get(key)
        for key in ("login", "name", "bio", "html_url", "public_repos",
                    "followers", "following", "location", "created_at")
    }

    previous = {}
    if DATA_FILE.exists():
        try:
            previous = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previous = {}

    def comparable(repo_list: list) -> list:
        """Ignore the site repo's own push times, or every sync triggers the next."""
        site_repo = f"{USER}.github.io"
        out = []
        for repo in repo_list:
            item = dict(repo)
            if item.get("name") == site_repo:
                item.pop("pushed_at", None)
                item.pop("updated_at", None)
            out.append(item)
        return out

    avatar_same = False
    if avatar_path is not None:
        try:
            avatar_same = avatar_path.read_bytes() == avatar_bytes
        except OSError:
            avatar_same = False

    unchanged = (
        previous.get("user") == user_block
        and comparable(previous.get("repos") or []) == comparable(cleaned)
        and previous.get("avatar") == avatar_rel
        and avatar_same
    )
    if unchanged:
        print(f"@{USER} is already up to date (last sync {previous.get('synced_at', '?')})")
        return

    if avatar_path is not None:
        for old in ASSETS.glob("avatar.*"):
            old.unlink()
        avatar_path.write_bytes(avatar_bytes)

    payload = {
        "synced_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "avatar": avatar_rel,
        "user": user_block,
        "repos": cleaned,
    }
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")

    stars = sum(repo.get("stargazers_count") or 0 for repo in cleaned)
    print(f"  repos:  {len(cleaned)}")
    print(f"  stars:  {stars}")
    print(f"  avatar: {avatar_rel}")
    print(f"  saved:  {DATA_FILE.relative_to(ROOT)}")
    for repo in cleaned:
        print(f"    - {repo['name']}")


if __name__ == "__main__":
    main()
