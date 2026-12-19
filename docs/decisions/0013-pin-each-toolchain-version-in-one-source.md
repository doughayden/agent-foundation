---
status: accepted
date: 2026-12-18
---

# 0013: Pin each toolchain version in one source

How the Python and uv versions are pinned, and what keeps the copies in step.

## Context

Decided in #264, 2026-11-02 (PR #277), for Python, and in #260, 2026-11-03 (PR #290), for uv.

The Python version was written in 11 places across 5 files, with nothing connecting them. The `Dockerfile` and `requires-python` pins mattered most: when they disagree, the image either fails `uv sync --locked` or runs an interpreter the lockfile was never resolved for.

uv was pinned in three kinds of place. Two had drifted a full minor version apart, and no `setup-uv` step pinned uv at all, so CI installed whatever uv was newest. The lockfile's format revision moves with uv releases, so a uv that rewrites it fails `uv sync --locked` on a pull request that changed no dependencies, or breaks the image build while every workflow stays green.

uv's `required-version` makes uv refuse to run when the running uv doesn't satisfy it. That check fires on every project command, `uv run` and `uv sync` included, in a shell, in CI and in the Docker build. With an exact pin, anyone whose uv moved, like through a routine `brew upgrade`, can't run anything in the project until every pin moves. `required-version` accepts any PEP 440 specifier, so a range avoids that ([uv settings: required-version](https://docs.astral.sh/uv/reference/settings/#required-version)).

## Options

### Pin every copy by hand

- Good, because nothing new to maintain
- Bad, because nothing notices when a copy drifts, and the failure doesn't name the cause

### One source per tool, copies checked by tests

- Good, because a drifted copy fails the unit lane and the failure names it
- Neutral, because some files can't read a shared source and keep their own copy

### Exact `required-version` for uv

- Good, because every environment runs the same uv
- Bad, because a contributor whose uv moved can't run any project command

### Minor-series range for `required-version`, exact pins for CI and the image

- Good, because any patch release in the series works locally
- Good, because CI and the image stay reproducible on one exact version
- Neutral, because a new uv minor release raises the range in a deliberate pull request

## Decision

Chosen option: "One source per tool, copies checked by tests", with "Minor-series range for `required-version`, exact pins for CI and the image" for uv, because each pin then sits where its failure blocks the fewest people, and a test catches the drift a person wouldn't.

- `.python-version` is the Python source: uv reads it locally, and every CI `uv python install` step runs without a version argument so CI reads it too
- `requires-python`, the ruff and mypy targets, and both `Dockerfile` `FROM` stages can't read the file, so they hold copies
- `[tool.uv] required-version` is a range covering one minor series, so uv refuses to run only outside that series
- The `Dockerfile` uv image and every `setup-uv` `version:` input hold one exact uv inside that range
- `tests/unit/test_pinned_versions.py` fails when a Python copy disagrees with `.python-version`, when a workflow sets its own Python version, when the exact uv pins disagree, when a `setup-uv` step has no `version:`, or when `required-version` stops being the exact pin's minor series

## Consequences

- Good, because a drifted pin fails the unit lane before it reaches CI or the image
- Good, because a contributor inside the current uv minor series never hits the version check
- Bad, because a version change still edits several files in one commit, guided by the test failures
- Bad, because `setup-uv` falls back to reading `required-version` when a step has no `version:`, which would float inside the range, so every step must pin explicitly
- Bad, because the exact uv must be one the pinned `setup-uv` release lists in its checksum table

## Sources

- #264, PR #277: Python source file and parity checks
- #260, PR #290: uv pin tiers and parity checks
- `.python-version`, `pyproject.toml`, `Dockerfile`, `tests/unit/test_pinned_versions.py`
- [uv settings: required-version](https://docs.astral.sh/uv/reference/settings/#required-version)
- [Development: Python version](../development.md#python-version) and [Development: uv version](../development.md#uv-version)

← [Back to Decisions](README.md) | [Documentation](../README.md)
