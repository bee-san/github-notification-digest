<div align="center">

# 🔔 GitHub Notification Digest

**Turn unread GitHub issue and pull-request threads into one quiet, readable digest.**

[![Tests](https://github.com/bee-san/github-notification-digest/actions/workflows/tests.yml/badge.svg)](https://github.com/bee-san/github-notification-digest/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE) [![Discord](https://img.shields.io/discord/754001738184392704?logo=discord&label=Discord)](https://characterdictionary.tokyo/discord)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Scheduling](#scheduling) · [Contributing](CONTRIBUTING.md)

</div>

## Why this exists

GitHub's notification inbox gets noisy quickly. This small script keeps the useful part:

- unread **issues** and **pull requests** only
- compact repository, reason, title, URL, and timestamp output
- exact thread-level mark-as-read behaviour
- no output when there is nothing relevant
- a bounded digest, so a long backlog does not become a giant chat message

It works well in cron, CI-free personal automation, and Hermes Agent script jobs.

## Quick start

You need [GitHub CLI](https://cli.github.com/) authenticated for the account whose notifications you want to read.

```bash
gh auth login
git clone https://github.com/bee-san/github-notification-digest.git
cd github-notification-digest
python3 github_notification_digest.py --dry-run
```

A dry run fetches and formats live notifications but does **not** mark anything read.

When the output looks right:

```bash
python3 github_notification_digest.py
```

## Example

```text
## New GitHub issue/PR notifications

Checked: 2026-08-30 08:00 UTC

- **owner/repo** PullRequest - review_requested
  Title: Make retries bounded
  URL: https://github.com/owner/repo/pull/42
  Updated: 2026-08-30T07:40:00Z
```

## How it works

1. Gets the current token from `gh auth token`.
2. Fetches every unread GitHub notification page.
3. Keeps `Issue` and `PullRequest` subjects.
4. Optionally filters out stale matching threads by age while leaving them unread.
5. Sorts remaining matches newest-first and reports at most 12 by default.
6. Builds the complete digest.
7. Marks **only the reported threads** as read.

If mark-as-read fails, the digest is still printed with a warning and the process exits non-zero.

Other notification types, plus issue/PR threads beyond the current cap, remain unread.

## Options

```text
--dry-run             Print without marking threads read
--max-items N         Maximum threads to report and mark read (default: 12)
--max-age-days N      Ignore older matching threads while leaving them unread
```

You can also set defaults with:

```bash
export GITHUB_DIGEST_MAX_ITEMS=20
export GITHUB_DIGEST_MAX_AGE_DAYS=7
```

There is no age filter unless the option or environment variable is supplied. A seven-day window is useful when re-enabling a digest after a long pause.

## Scheduling

A normal crontab entry at 09:00:

```cron
0 9 * * * /usr/bin/python3 /absolute/path/github_notification_digest.py
```

For Hermes Agent, use a script-only `no_agent` cron job. Empty stdout stays silent, non-empty stdout becomes the digest, and non-zero exit status surfaces failures.

## Safety contract

- No token is stored by this project.
- Tokens are obtained from the existing GitHub CLI login.
- A digest is constructed before any thread is marked read.
- Only threads included in the output are mutated.
- `--dry-run` performs no GitHub mutations.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile github_notification_digest.py
```

## Licence

MIT. See [LICENSE](LICENSE).
