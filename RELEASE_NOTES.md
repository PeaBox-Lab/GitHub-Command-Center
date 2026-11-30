# GitHub Command Center 3.91.0 Release Notes

Forge review queue release.

## What was reviewed
The installed `gh` CLI (2.104.0) was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. Its command groups cover auth, browse, codespaces, discussions, gists, issues, organizations, pull requests, projects, releases, repositories, skills, Actions workflows/runs/caches, search, status, secrets, variables, labels, rulesets, keys, attestations and API access.

GCC will add GUI actions incrementally rather than mirroring every administrative or mutating command. This release takes the safest high-value part of that list: daily review queues.

## Changes
- The Forge view now shows an on-demand **Issues** queue for providers with the `issues` capability. GitHub reads it with `gh issue list`; GitLab, GitHub Enterprise and Gitea already expose the same normalized row shape.
- Pull requests and issues now share one background loader, error/retry handling and normalized columns.
- Select a loaded pull request or issue and press **Open selected**, or double-click it, to open that item in your browser. This is user-initiated only.
- No forge call happens while the Forge view renders, and no token is read or stored by GCC.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions and raw `gh api` access stay in the CLI. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.90 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.91.0.
