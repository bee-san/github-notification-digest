---
name: github-notification-digest
description: Use when producing a bounded digest of unread GitHub issue and pull-request notifications, then marking exactly the reported threads read.
version: 1.1.0
author: Autumn (Bee) Skerritt and Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [github, notifications, digest, cron]
    related_skills: []
---

# GitHub Notification Digest

## Overview

Use `github_notification_digest.py` to fetch unread GitHub notifications, report only issue and pull-request threads, and mark exactly the reported threads read. Empty successful runs produce no output.

## When to Use

- A scheduled job should report new GitHub issue/PR activity.
- A morning briefing needs a compact GitHub section.
- A human wants a dry-run preview before mutating notification state.

Do not use it for releases, discussions, deployments, or changing issue/PR content.

## Authentication

Verify GitHub CLI authentication first:

```bash
gh auth status
```

The helper gets its token through `gh auth token`; it does not store credentials.

## Run

```bash
python3 github_notification_digest.py --dry-run
python3 github_notification_digest.py
```

Default cap: 12 newest matching unread threads. Override with `--max-items N` or `GITHUB_DIGEST_MAX_ITEMS`. There is no default age filter; use `--max-age-days N` or `GITHUB_DIGEST_MAX_AGE_DAYS` when stale backlog should stay unread but out of the scheduled digest.

## Mark-Read Contract

1. Build the digest before any mutation.
2. Mark only threads included in the digest.
3. Leave other notification types unread.
4. Leave matching backlog beyond the cap unread.
5. On any mark-read failure, print the digest plus warning and exit non-zero.

## Verification

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile github_notification_digest.py
```

- [ ] `gh auth status` succeeds.
- [ ] `--dry-run` fetches without marking read.
- [ ] Empty relevant inbox produces empty stdout.
- [ ] Live output contains repository, type, reason, title, URL, and timestamp.
