---
status: accepted
date: 2026-12-18
---

# 0016: Split the Docker image into venv and source layers

How the runtime image lays out dependencies and source, so a source edit rebuilds and pushes as little as possible.

## Context

Decided in #258, 2026-11-06.

The runtime stage copied the builder's whole `/app` in one layer, and the builder installed the project into `.venv` with a second `uv sync`. Each `COPY` produces one layer that any change to its content invalidates, and the project install writes the source into `.venv`, so every source edit invalidated the dependency layer too. Measured at `105edfe`, a one-line source edit re-exported 324 MB (71.4 MB compressed) for a 598 MB image.

Once images build in CI and push to a registry, the cost of a change is the bytes it pushes, not local build time. Splitting the copy alone changes nothing while the project install still writes into `.venv`, so the two changes go together.

## Options

### One COPY of /app with the project installed

- Good, because the image runs the installed package and its console scripts
- Bad, because a source edit re-exports and re-pushes the whole venv layer

### Separate venv and source layers, no project install

- Good, because a source edit invalidates only the `src` layer, measured at 69.6 kB (11.5 kB compressed), while the venv layer stays cached locally and in the registry
- Good, because the runtime image no longer ships uv, `pyproject.toml`, `uv.lock` or an empty `README.md`
- Bad, because the container has no `[project.scripts]` entry points or package metadata, so it starts with `python -m` and imports from `PYTHONPATH=/app/src`

### Bind-mount the dependency files instead of copying them

- Neutral, because BuildKit tracks bind-mounted files, so the sync step invalidates the same way as with `COPY`
- Bad, because it saves only about 435 kB in a builder layer that never ships, at the cost of a less familiar pattern

## Decision

Chosen option: "Separate venv and source layers, no project install", because it makes a source edit cost kilobytes instead of tens of megabytes per push. The builder copies `pyproject.toml` and `uv.lock` and runs one `uv sync --locked --no-install-project --no-dev`. The runtime stage copies `.venv` from the builder and `src/` from the build context as two layers, and sets `PYTHONPATH=/app/src`. Dependency files are copied, not bind-mounted, because the two invalidate the same way and `COPY` is the plainer pattern.

## Consequences

- Good, because source-only changes rebuild and push one small layer; local rebuilds after a source edit dropped from 11.3s to 1.8s in one sample
- Good, because changes outside `pyproject.toml`, `uv.lock` and `src/` never invalidate an image layer
- Bad, because runtime code cannot read the project's version from installed metadata or call a console script
- Neutral, because the total image size is unchanged

## Sources

- [#258](https://github.com/doughayden/agent-foundation/issues/258): measurements and design
- [uv: Using uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/)
- `Dockerfile`
- [Dockerfile strategy](../references/dockerfile-strategy.md)

← [Back to Decisions](README.md) | [Documentation](../README.md)
