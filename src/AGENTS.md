# AGENTS.md: Source

Rules for code under `src/`. Ruff and mypy enforce type hints on every function, pathlib over `os.path`, modern syntax, import order, simplifications and bandit security checks; don't hand-check what they report (rule sets: `[tool.ruff.lint]` and `[tool.mypy]` in `pyproject.toml`). These rules cover what they don't.

## Module layout

- Order every module: imports → module constants → helpers → classes and functions; **NEVER define a module constant mid-module**
- Keep `__init__.py` a thin package marker: a docstring, re-exports and optionally a PEP 562 `__getattr__` lazy loader; no configuration or logging setup, since it runs on every import of the package
- Put startup and configuration in one entry-point module (like `main.py`), exposed in `[project.scripts]` (`name = "pkg.main:main"`); add `__main__.py` for `python -m pkg`

## Typing

- **NEVER use `cast()`:** narrow with `isinstance()`, which mypy follows and which also checks at runtime; where `isinstance()` can't (like `list[str]` or a `TypedDict`), write a `TypeIs` function
- `|` for unions and lowercase generics (`list[str]`, `dict[str, int]`)
- async/await for I/O
- Pydantic models for structured data that needs validation, serialization and type safety; they validate at `model_validate()`, not at attribute access
- Frozen dataclasses or Pydantic `frozen=True` for immutable data
- `Protocol` over ABCs when duck typing fits
- Inject dependencies (loggers, clients, config) into classes instead of creating them inside, so tests can swap them

## Comments and docstrings

- Descriptive names and clear logic document the code; comment only a non-obvious why
- Prefer docstrings (module, class, function) to comments; a code comment follows PEP 8, terse, no trailing period: `# Retry once because the API drops the first call after idle`
- **NEVER write a multi-line comment inside a function body:** the rationale goes in the docstring or the exception message
- Comment a module constant only when its meaning affects several symbols and can't live in their docstrings
- Docstrings in one consistent style per project (like Google or NumPy): args, returns, raises and any non-obvious contract; never narrate the task or name callers ("added for X", "used by Y")

## Lint and coverage exclusions

- `# noqa` always names the code and says why: `# noqa: S104  # bind all interfaces inside the container`; common: S105 (test credentials), S104 (`0.0.0.0` in a container), E501 (long URLs)
- `# type: ignore[code]` only where the fix belongs upstream, with the reason on the line above
- `# pragma: no cover` only for provably unreachable defensive code (like a branch Pydantic validation rules out); never for code that's hard to test or for normal error handling

## Monkey-patching third-party code

- `from X import Y` creates a local binding: patch the consumer's binding (`consumer.name = new_impl`), never the source module, which leaves every `from` import calling the original; if a patch "succeeds" but nothing changes → grep consumers for `from ... import <name>` and patch each binding
- Patch the smallest surface: a leaf function over a class method, the consumer binding over the source module, a wrapper that delegates to the original over a rewrite
- Capture the original under a module-private name (`_original_name`) and apply the patch at import time, near the affected subsystem's top-level config, never lazily or in a utils module
- Use the specific ignore code for a method replacement: `# type: ignore[method-assign]`
- Mark every patch, **NEVER patch silently**:

```python
# --- Monkey-patch: <one-line summary> ---
# <What breaks without it>
# Upstream: https://github.com/<owner>/<repo>/issues/<n>
# TODO: Remove when <upstream fix condition>.
_original_target = module.target
def _patched(...): ...
module.target = _patched
# --- End monkey-patch ---
```

- Test that the patch is applied (the patched name is your replacement) and that it behaves as intended; restore it per test with `mocker.patch` when leakage between tests matters

## mypy

- `strict = true` plus `warn_unreachable` and the `pydantic.mypy` plugin, over `src/` and `tests/`; never re-enumerate flags `--strict` already implies; `no_implicit_reexport` rejects names a package doesn't re-export (ADK's lazy `google.adk.tools`, `google.adk.models`): import from the defining submodule

## Session database SQL

- Direct SQL against the session DB binds typed columns as native Python objects; asyncpg's codecs reject ISO strings for `timestamptz` (and other typed columns) with `DataError`, and sqlite via aiosqlite tolerates them, so sqlite-only tests miss the bug; force dialect-aware conversion with `text(...).bindparams(bindparam("x", type_=DateTime(timezone=True)))`
