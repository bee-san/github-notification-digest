#!/usr/bin/env python3
"""Daily unread GitHub issue/PR notification digest.

Prints a Telegram-friendly digest only when unread Issue/PullRequest notifications
exist. After constructing the digest, marks exactly those reported notification
threads as read via GitHub's notifications API.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ISSUE_PR_TYPES = {"Issue", "PullRequest"}
API_ROOT = "https://api.github.com"
DEFAULT_MAX_ITEMS = 12


def github_token() -> str:
    proc = subprocess.run(
        ["gh", "auth", "token"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=15,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError("gh auth token failed; run `gh auth status` / `gh auth login`")
    return proc.stdout.strip()


def api_request(endpoint_or_url: str, token: str, method: str = "GET") -> tuple[Any, dict[str, str]]:
    url = endpoint_or_url if endpoint_or_url.startswith("https://") else API_ROOT + endpoint_or_url
    req = Request(
        url,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "hermes-github-notification-digest",
        },
    )
    try:
        with urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8")
            headers = {k.lower(): v for k, v in resp.headers.items()}
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API {method} {url} failed: HTTP {exc.code}: {body[:500]}") from exc
    except URLError as exc:
        raise RuntimeError(f"GitHub API {method} {url} failed: {exc}") from exc

    if not body.strip():
        return None, headers
    return json.loads(body), headers


def next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    for part in link_header.split(","):
        url_part, *params = part.split(";")
        if any('rel="next"' in p for p in params):
            return url_part.strip()[1:-1]
    return None


def endpoint_from_api_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.netloc == "api.github.com":
        return parsed.path + (f"?{parsed.query}" if parsed.query else "")
    if parsed.scheme == "" and url.startswith("/"):
        return url
    return None


def html_url_from_subject(notification: dict[str, Any]) -> str:
    subject = notification.get("subject") or {}
    endpoint = endpoint_from_api_url(subject.get("url"))
    if not endpoint:
        return ""
    path = endpoint.split("?", 1)[0]
    path = path.replace("/repos/", "/", 1)
    path = path.replace("/pulls/", "/pull/")
    return f"https://github.com{path}"


def fetch_unread_notifications(token: str) -> list[dict[str, Any]]:
    url = "/notifications?all=false&participating=false&per_page=100"
    notifications: list[dict[str, Any]] = []
    while url:
        payload, headers = api_request(url, token)
        if not isinstance(payload, list):
            raise RuntimeError(f"Unexpected GitHub notifications payload type: {type(payload).__name__}")
        notifications.extend(item for item in payload if isinstance(item, dict))
        url = next_link(headers.get("link"))
    return notifications


def mark_thread_read(thread_id: str, token: str) -> None:
    api_request(f"/notifications/threads/{thread_id}", token, method="PATCH")


def repo_name(notification: dict[str, Any]) -> str:
    repo = notification.get("repository") or {}
    return repo.get("full_name") or repo.get("name") or "unknown/repo"


def format_digest(
    items: list[dict[str, Any]],
    total_matching: int | None = None,
    older_omitted: int = 0,
    max_age_days: int | None = None,
) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = ["## New GitHub issue/PR notifications", "", f"Checked: {now}", ""]
    if older_omitted and max_age_days:
        lines.extend(
            [
                f"Ignored {older_omitted} matching unread threads older than {max_age_days} days.",
                "They remain unread in GitHub.",
                "",
            ]
        )
    if total_matching is not None and total_matching > len(items):
        lines.extend(
            [
                f"Showing the newest {len(items)} of {total_matching} matching unread notifications.",
                "Unreported threads remain unread for a future digest.",
                "",
            ]
        )
    for notification in items:
        subject = notification.get("subject") or {}
        typ = subject.get("type") or "Unknown"
        reason = notification.get("reason") or "unknown"
        title = subject.get("title") or "(untitled)"
        repo = repo_name(notification)
        url = html_url_from_subject(notification)
        updated = notification.get("updated_at") or "unknown"

        lines.append(f"- **{repo}** {typ} — {reason}")
        lines.append(f"  Title: {title}")
        if url:
            lines.append(f"  URL: {url}")
        lines.append(f"  Updated: {updated}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return parsed


def limit_to_recent(
    items: list[dict[str, Any]],
    max_age_days: int | None,
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], int]:
    if max_age_days is None:
        return items, 0
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=max_age_days)
    recent: list[dict[str, Any]] = []
    older = 0
    for item in items:
        raw = str(item.get("updated_at") or "")
        try:
            updated = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
        except ValueError:
            updated = None
        if updated is not None and updated < cutoff:
            older += 1
        else:
            recent.append(item)
    return recent, older


def parse_args(argv: list[str]) -> argparse.Namespace:
    env_default = os.environ.get("GITHUB_DIGEST_MAX_ITEMS", str(DEFAULT_MAX_ITEMS))
    env_age = os.environ.get("GITHUB_DIGEST_MAX_AGE_DAYS")
    parser = argparse.ArgumentParser(description="Digest unread GitHub issue and pull-request notifications")
    parser.add_argument("--dry-run", action="store_true", help="print without marking threads read")
    parser.add_argument(
        "--max-items",
        type=positive_int,
        default=positive_int(env_default),
        help=f"maximum threads to report and mark read (default: {DEFAULT_MAX_ITEMS})",
    )
    parser.add_argument(
        "--max-age-days",
        type=positive_int,
        default=positive_int(env_age) if env_age else None,
        help="ignore matching notifications older than this many days while leaving them unread",
    )
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args(sys.argv[1:])

    try:
        token = github_token()
        notifications = fetch_unread_notifications(token)
    except Exception as exc:
        print(f"GitHub notification digest failed: could not fetch notifications: {exc}", file=sys.stderr)
        return 1

    matching = [
        notification
        for notification in notifications
        if (notification.get("subject") or {}).get("type") in ISSUE_PR_TYPES
    ]

    matching, older_omitted = limit_to_recent(matching, args.max_age_days)
    if not matching:
        return 0

    matching.sort(key=lambda item: str(item.get("updated_at") or ""), reverse=True)
    selected = matching[: args.max_items]
    digest = format_digest(
        selected,
        total_matching=len(matching),
        older_omitted=older_omitted,
        max_age_days=args.max_age_days,
    )

    if args.dry_run:
        print(digest.rstrip())
        print("\n(Dry run: no GitHub notifications were marked read.)")
        return 0

    mark_errors: list[str] = []
    for notification in selected:
        thread_id = str(notification.get("id") or "")
        if not thread_id:
            mark_errors.append("missing thread id")
            continue
        try:
            mark_thread_read(thread_id, token)
        except Exception as exc:
            mark_errors.append(f"{thread_id}: {exc}")

    if mark_errors:
        print(digest.rstrip())
        print("\n⚠️ GitHub digest warning: some reported notifications could not be marked read:")
        for err in mark_errors:
            print(f"- {err}")
        return 1

    print(digest, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
