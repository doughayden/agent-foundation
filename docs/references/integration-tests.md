# Integration tests

The integration lane: the real FastAPI app exercised against a real Postgres session service.

## What it is

The integration lane (`tests/integration/`) exercises the real FastAPI app against a real Postgres session service, faking only what needs the network or costs money. It builds the production app via ADK `get_fast_api_app()` with a `postgresql+asyncpg://` URI (a real `DatabaseSessionService`) and drives it in-process with httpx `ASGITransport`. Two things are faked: Google credentials (with the `.env` lookup) are patched for the whole lane, and `root_agent.model` is replaced with a deterministic stub, so the run path persists and reads session state without a network call or cost. The smoke lane fakes nothing.

The lane is deterministic and runs only by explicit path (`uv run pytest tests/integration`); it never calls the live model.

## What it covers

- Session lifecycle through the API: create, get, list, delete
- An agent run that persists events and reads back session state
- Postgres dialect strictness: asyncpg rejects ISO strings for `timestamptz` where sqlite tolerates them, so direct SQL binds native Python objects via typed `bindparam`; these tests demonstrate the asyncpg strictness constraint that motivates the typed-bindparam convention in AGENTS.md; the session-lifecycle and agent-run tests are what actually catch dialect regressions through `DatabaseSessionService`

## Run it locally

The lane starts its own Postgres, so a running Docker daemon is the only prerequisite:

```bash
uv run pytest tests/integration
```

Any Docker daemon the `docker` CLI reaches through its active context works without extra setup, including one whose socket is not at `/var/run/docker.sock`. The lane's `conftest.py` runs `docker info` first, so an unreachable daemon fails the run immediately, then points testcontainers at the active context's socket and disables its Ryuk cleanup container, which cannot mount a socket that exists only on the host. A `DOCKER_HOST` you set yourself takes precedence, and the hook leaves Ryuk enabled in that case. Without Ryuk, a run killed before teardown can leave its Postgres container behind; list leftovers with `docker ps -a --filter label=org.testcontainers=true`.

The `database_uri` fixture starts a throwaway Postgres container via [testcontainers](https://testcontainers.com/) (image pinned by `POSTGRES_IMAGE` in the test module) and tears it down at session end. To point the lane at an already-running Postgres instead (and skip the container), set `INTEGRATION_DATABASE_URI`. The conftest's Docker setup is skipped too, so no Docker daemon is needed:

```bash
INTEGRATION_DATABASE_URI=postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/sessions \
  uv run pytest tests/integration
```

This is a test-harness variable, not application runtime config, so it lives here rather than in `docs/environment-variables.md`.

> [!NOTE]
> The lane needs no GCP credentials. An autouse session fixture (`_mock_gcp_credentials`) in the test module patches `dotenv.load_dotenv` and `google.auth.default`. A fixture suffices because the lane imports the source package lazily (inside `integration_app`, after collection), so the patch lands before any agent code runs.

## How CI provides Postgres

The `ci.yml` `integration` job needs no service container: `testcontainers` starts a throwaway Postgres on the runner's Docker daemon (present on `ubuntu-latest`), the same path a developer runs locally. The major version tracks the deployed Cloud SQL instance (`POSTGRES_18` in `terraform/main/database.tf`), so the lane exercises the dialect production actually runs, and pinning the image in one place (`POSTGRES_IMAGE` in the test module) keeps the CI workflow and the lane from drifting on the version. The job is gated on the `changes` job and folded into the always-runs `status` sentinel, so the single required check `status` covers it. It runs `uv run pytest tests/integration` without `--cov`: the 100% coverage gate is unit-lane-only.

← [Back to References](README.md) | [Documentation](../README.md)
