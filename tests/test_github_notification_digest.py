#!/usr/bin/env python3
"""Unit tests for the GitHub notification digest."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import importlib.util
import io
from pathlib import Path
import sys
import unittest
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / "github_notification_digest.py"
SPEC = importlib.util.spec_from_file_location("github_notification_digest", SCRIPT)
assert SPEC and SPEC.loader
DIGEST = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DIGEST)


def notification(thread_id: str, updated: str, *, typ: str = "Issue") -> dict:
    endpoint_kind = "pulls" if typ == "PullRequest" else "issues"
    return {
        "id": thread_id,
        "reason": "mention",
        "updated_at": updated,
        "repository": {"full_name": "owner/repo"},
        "subject": {
            "type": typ,
            "title": f"Example {thread_id}",
            "url": f"https://api.github.com/repos/owner/repo/{endpoint_kind}/{thread_id}",
        },
    }


class GitHubNotificationDigestTests(unittest.TestCase):
    def test_html_url_converts_pull_api_path(self) -> None:
        item = notification("42", "2026-08-30T08:00:00Z", typ="PullRequest")
        self.assertEqual(DIGEST.html_url_from_subject(item), "https://github.com/owner/repo/pull/42")

    def test_format_digest_explains_capped_backlog(self) -> None:
        rendered = DIGEST.format_digest([notification("2", "2026-08-30T08:00:00Z")], total_matching=9)
        self.assertIn("newest 1 of 9", rendered)
        self.assertIn("Unreported threads remain unread", rendered)

    def test_age_filter_ignores_old_threads_without_dropping_unknown_dates(self) -> None:
        items = [
            notification("recent", "2026-08-29T08:00:00Z"),
            notification("old", "2026-08-01T08:00:00Z"),
            notification("unknown", "not-a-date"),
        ]
        recent, older = DIGEST.limit_to_recent(
            items,
            7,
            now=datetime(2026, 8, 30, 8, 0, tzinfo=timezone.utc),
        )
        self.assertEqual([item["id"] for item in recent], ["recent", "unknown"])
        self.assertEqual(older, 1)

    def test_dry_run_caps_newest_items_and_marks_nothing(self) -> None:
        items = [
            notification("1", "2026-08-28T08:00:00Z"),
            notification("3", "2026-08-30T08:00:00Z"),
            notification("2", "2026-08-29T08:00:00Z"),
            notification("99", "2026-08-31T08:00:00Z", typ="Release"),
        ]
        output = io.StringIO()
        with (
            mock.patch.object(DIGEST, "github_token", return_value="fixture-token"),
            mock.patch.object(DIGEST, "fetch_unread_notifications", return_value=items),
            mock.patch.object(DIGEST, "mark_thread_read") as mark_read,
            mock.patch.object(sys, "argv", [str(SCRIPT), "--dry-run", "--max-items", "2"]),
            redirect_stdout(output),
        ):
            status = DIGEST.main()

        self.assertEqual(status, 0)
        self.assertIn("Example 3", output.getvalue())
        self.assertIn("Example 2", output.getvalue())
        self.assertNotIn("Example 1", output.getvalue())
        self.assertNotIn("Example 99", output.getvalue())
        mark_read.assert_not_called()

    def test_live_run_marks_exactly_the_reported_threads(self) -> None:
        items = [
            notification("1", "2026-08-28T08:00:00Z"),
            notification("3", "2026-08-30T08:00:00Z"),
            notification("2", "2026-08-29T08:00:00Z"),
        ]
        output = io.StringIO()
        with (
            mock.patch.object(DIGEST, "github_token", return_value="fixture-token"),
            mock.patch.object(DIGEST, "fetch_unread_notifications", return_value=items),
            mock.patch.object(DIGEST, "mark_thread_read") as mark_read,
            mock.patch.object(sys, "argv", [str(SCRIPT), "--max-items", "2"]),
            redirect_stdout(output),
        ):
            status = DIGEST.main()

        self.assertEqual(status, 0)
        self.assertEqual(mark_read.call_args_list, [mock.call("3", "fixture-token"), mock.call("2", "fixture-token")])
        self.assertNotIn("Example 1", output.getvalue())

    def test_mark_read_failure_is_visible_and_nonzero(self) -> None:
        output = io.StringIO()
        errors = io.StringIO()
        with (
            mock.patch.object(DIGEST, "github_token", return_value="fixture-token"),
            mock.patch.object(
                DIGEST,
                "fetch_unread_notifications",
                return_value=[notification("7", "2026-08-30T08:00:00Z")],
            ),
            mock.patch.object(DIGEST, "mark_thread_read", side_effect=RuntimeError("fixture failure")),
            mock.patch.object(sys, "argv", [str(SCRIPT), "--max-items", "1"]),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            status = DIGEST.main()

        self.assertEqual(status, 1)
        self.assertIn("could not be marked read", output.getvalue())
        self.assertIn("fixture failure", output.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
