---
status: accepted
date: 2026-12-18
---

# 0008: Split tests into lanes by runtime need

How the test suite is divided, and what a bare `uv run pytest` runs.

## Context

Decided in #177, 2026-06-04 (PR #187). The integration lane followed in #102, 2026-06-15 (PR #202), per-lane conftests in PR #209, 2026-06-19, the integration lane's faking line in #428, 2026-12-18 (PR #461), and the scope of a bare run in #280, 2026-12-18.

The template's tests need very different things to run. Some run in process with mocks at the boundaries. One set needs a real Postgres. One needs a live deployed URL. The agent evals call the real model and cost money. Only some of them are deterministic, and a 100% line coverage gate can't sensibly span tests that hit a live model or a remote service.

Credential handling differs by lane too. Unit tests must never reach real credentials, while smoke tests need them. A shared `tests/conftest.py` that mocked authentication for every lane would have suppressed the credentials the smoke lane needs.

Python templates built on the same conventions set `testpaths = ["tests"]` and exclude smoke by marker, so a bare call runs unit and integration together.

## Options

### One flat suite selected by markers

- Good, because one directory and one command
- Bad, because a forgotten marker runs a paid or Docker-dependent test from a bare call
- Bad, because one conftest has to serve lanes with opposite credential needs

### Lanes by directory, bare run limited to the unit lane

- Good, because a bare call is free, fast and needs no Docker
- Good, because each lane owns its conftest and its credential handling
- Bad, because the integration lane runs only when someone asks for it

### Lanes by directory, bare run collects all of `tests/`

- Good, because it matches the sibling templates' command shape
- Bad, because the documented `uv run pytest` then needs Docker, a breaking change under the public contract
- Bad, because the eval lane needs its own exclusion once `testpaths` reaches it

## Decision

Chosen option: "Lanes by directory, bare run limited to the unit lane", because a lane is defined by what it needs to run and whether it is deterministic, not by how many components it touches.

- `tests/unit/` runs in process with no network or credentials; it is the only lane under the 100% `--cov` gate
- `tests/integration/` runs against the real libraries and local services the project depends on, like a Postgres container, faking only remote calls that need the network or cost money
- `tests/smoke/` runs against a deployed service with nothing faked; there is no local-stack smoke lane
- `tests/eval/` calls the real model and gates by marker (`deterministic` on pull requests, `judge` on merges)
- `testpaths = ["tests/unit"]` scopes a bare `uv run pytest`; every other lane runs by explicit path, locally and in CI, or by its registered marker
- Each lane owns its `conftest.py` and there is no shared `tests/conftest.py`, so a lane's credential handling can't leak into another

Integration stays outside the coverage gate, so the CI `quality` and `integration` jobs stay separate. Running integration from a bare call waits for v2.0.0 (#465).

## Consequences

- Good, because a bare run can't start Postgres or spend money on the model
- Good, because the coverage gate measures deterministic code only
- Good, because the smoke lane uses real credentials with no per-test workarounds
- Bad, because developers run the integration lane by path before pushing, and CI catches it when they don't
- Bad, because values shared across lanes, like package-name discovery, are duplicated in each lane
- Unverified: whether a smoke lane against the local `docker compose` stack would catch failures that neither integration nor deployed smoke does; a failure only the compose stack shows would settle it

## Sources

- #177, PR #187: lane directories and the unit-only bare run
- #102, PR #202: the Postgres integration lane
- PR #209: per-lane conftests
- #428, PR #461: what the integration lane fakes
- #280: bare run scope, coverage and smoke decisions; #465 holds the v2.0.0 switch
- `pyproject.toml` `[tool.pytest.ini_options]`, `tests/AGENTS.md`
- [Public contract](../public-contract.md)

## Updates

- 2026-12-19: Integration and smoke lose their `integration` and `smoke` markers, so folders alone select those lanes; markers now label only properties that cut across folders, like the eval lane's `deterministic` and `judge`. Sibling Python templates adopted the unit-only bare run, so the v2.0.0 switch in #465 no longer converges anything

← [Back to Decisions](README.md) | [Documentation](../README.md)
