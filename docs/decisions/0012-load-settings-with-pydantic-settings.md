---
status: accepted
date: 2026-12-18
---

# 0012: Load settings with pydantic-settings, the shell winning over .env

How the server reads its configuration, and which value wins when the environment and `.env` set the same key.

## Context

Decided in #254, 2026-11-02, and refined by #224, 2026-11-06.

`ServerEnv` was a plain Pydantic `BaseModel` with one `Field(alias="ENV_VAR")` per setting. `initialize_environment()` called `load_dotenv(override=True)`, then `model_validate(os.environ)`, so `.env` beat any variable already set in the environment. That broke the documented `LOG_LEVEL=DEBUG uv run server` as soon as `.env` set `LOG_LEVEL`, and the server disagreed with the two other readers of `.env`: ADK's agent loader keeps variables set before it runs, and the eval lane calls `load_dotenv()` without override.

pydantic-settings is the Pydantic team's library for typed settings read from the environment, and its default precedence lets the environment win. Every consumer inherits the config module and the path for adding an environment variable, so a conventional shape is worth more here than in an application repo.

The telemetry setup read some values with `os.getenv` at import, and the OpenTelemetry SDK reads its own `OTEL_*` variables from `os.environ`. A settings model that reads `.env` only into itself would hide those values from every other reader.

## Options

### Keep BaseModel with manual environment reads

- Good, because it already works and is fully tested
- Bad, because `override=True` lets `.env` beat the shell, unlike ADK and the eval lane
- Bad, because every field carries an alias that repeats its variable name

### BaseSettings with env_file

- Good, because field names map to variable names and the environment wins by default
- Bad, because `env_file` feeds only the model and never writes `os.environ`, so the OpenTelemetry SDK and other direct readers miss `.env` values

### BaseSettings plus one load_dotenv without override

- Good, because field names map to variable names, with no aliases
- Good, because `.env` reaches `os.environ` before anything else in startup, so every reader sees it
- Good, because the shell wins everywhere `.env` is read: the server, ADK's loader and the eval lane
- Neutral, because python-dotenv stays a direct runtime dependency

## Decision

Chosen option: "BaseSettings plus one load_dotenv without override", because it gives typed, fail-fast settings with no aliases and one precedence rule for every reader. `ServerEnv(BaseSettings)` has no `env_file`, and each field name is its variable name lowercased. `initialize_environment()` runs `load_dotenv(find_dotenv(usecwd=True))` first in `server.py`, filling only variables the environment leaves unset, then builds `ServerEnv` from `os.environ`, prints the validation error and exits 1 when it fails. Code outside the settings models takes values as arguments instead of calling `os.getenv`.

## Consequences

- Good, because a value in the shell, a command prefix or the platform always beats `.env`, matching ADK and most CLIs
- Good, because the OpenTelemetry SDK, ADK and the Google SDKs all see `.env` values
- Good, because adding a setting is one typed field and its documentation
- Bad, because a variable exported in a developer's shell profile, like a global `GOOGLE_CLOUD_PROJECT`, now overrides the project's `.env`
- Neutral, because Cloud Run and Docker Compose behave the same as before: `.env` never enters the image, and Compose passes it through `env_file:`

## Sources

- [#254](https://github.com/doughayden/agent-foundation/issues/254): evaluation and decision
- [#224](https://github.com/doughayden/agent-foundation/issues/224): the single `load_dotenv` so `OTEL_*` variables work from `.env`
- [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- `ServerEnv` and `initialize_environment()` in `config.py`
- [Environment variables: Precedence](../environment-variables.md#precedence)

← [Back to Decisions](README.md) | [Documentation](../README.md)
