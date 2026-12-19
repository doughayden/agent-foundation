---
status: accepted
date: 2026-12-18
---

# 0019: Cut releases with release-please through an App token

How a version bump, its changelog entry and its release tag get made.

## Context

Decided in #320, 2026-11-13 (PR #376), and extended by the title check in #375, 2026-12-06 (PR #440). An earlier proposal, #17, was closed as not planned on 2026-04-06, when the manual process was enough for the project's scale.

Releases were cut by hand: bump the version in `pyproject.toml`, run `uv lock`, convert the changelog's unreleased section, merge, then create and push the tag. Each step was a place to forget something or mistype a version.

release-please keeps a release pull request open on `main` with the next version and a changelog generated from Conventional Commits titles, and merging it tags the release. Two constraints shaped the setup:

- A pull request opened with the workflow's `GITHUB_TOKEN` starts no workflow runs, so the required checks never report and the release pull request can't merge ([release-please-action](https://github.com/googleapis/release-please-action))
- release-please's Python strategy bumps `pyproject.toml` but not the project's own version in `uv.lock` ([googleapis/release-please#2561](https://github.com/googleapis/release-please/issues/2561)), so `uv sync --locked` fails on every release pull request without a fix

The squash commit title becomes the changelog entry and picks the version bump, so a title with the wrong type drops the change from the changelog or skips the bump.

## Options

### Hand-cut releases

- Good, because no tooling or credentials to set up
- Bad, because every release repeats several manual steps that are easy to get wrong

### release-please with `GITHUB_TOKEN`

- Good, because it needs no extra credentials
- Bad, because the release pull request never gets its required checks, so it can't merge

### release-please with a personal access token

- Good, because its pull requests start workflow runs
- Bad, because the token is long-lived and tied to one person's account

### release-please with a GitHub App token

- Good, because its pull requests start workflow runs
- Good, because the token is short-lived and belongs to no person
- Bad, because a consumer registers and installs an App before releases run

## Decision

Chosen option: "release-please with a GitHub App token", because it automates the version and changelog and still runs the required checks on the release pull request.

- `release.yml` runs release-please on every push to `main` with a token from `actions/create-github-app-token`, in its own workflow since its trigger and permissions differ from the deploy pipeline; it has `permissions: {}` and makes every write through the App token
- `release.yml` skips until the App's repository variable exists, so a consumer without the App sees no failures
- An `extra-files` entry in `release-please-config.json` bumps the project's version line in `uv.lock`, until release-please ships built-in `uv.lock` support ([googleapis/release-please#2693](https://github.com/googleapis/release-please/pull/2693))
- release-please owns the version in `pyproject.toml`, `uv.lock` and `.release-please-manifest.json`, and every new changelog entry
- The `title` required check and a `commit-msg` hook run `scripts/check-pr-title.sh`, which rejects a title that isn't a Conventional Commit with an allowed type or has a spelling error (#375)

## Consequences

- Good, because a release is one merge of a generated pull request
- Good, because breaking-change migration steps reach the release notes from `BREAKING CHANGE:` footers
- Bad, because pull request titles become release input, so every title must follow Conventional Commits before it merges
- Bad, because the `uv.lock` workaround stays until upstream support ships

## Sources

- #320, PR #376: release-please through an App token
- #375, PR #440: pull request title and commit message checks
- #17: the earlier proposal, closed as not planned
- `.github/workflows/release.yml`, `release-please-config.json`, `scripts/check-pr-title.sh`
- [release-please-action](https://github.com/googleapis/release-please-action)
- [Release a version](../releasing.md)

← [Back to Decisions](README.md) | [Documentation](../README.md)
