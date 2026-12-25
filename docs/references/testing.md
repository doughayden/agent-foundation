# Testing strategy

The lane taxonomy and the unit-test guide; the specialized lanes link to their own references.

## Test lanes

A test's lane is decided by its runtime requirements and determinism, not by how many components it touches.

| Lane | Needs | Deterministic | Cost | Local command |
|---|---|---|---|---|
| unit | in-process (mocks at boundaries), or a repo script run against fakes on `PATH` | yes | free/fast | `uv run pytest` (default) |
| integration | real external resource (Postgres) | yes | slower, no LLM/cloud | `uv run pytest tests/integration` |
| smoke | a live deployed URL | yes | needs a deploy | `uv run pytest tests/smoke` |
| eval | the real LLM | deterministic gate yes; judge gate no | costs money | `uv run pytest tests/eval` |

The unit and integration lanes never call the live model; the smoke and eval lanes do. The eval lane lives under `tests/` with the others: pytest uses importlib import mode (location-agnostic), and `adk eval` takes explicit evalset and config filepaths, so nothing depends on where the lane sits. A bare `uv run pytest` runs only the unit lane (`testpaths = ["tests/unit"]` in `pyproject.toml`); run the other lanes by explicit path, both locally and in CI. An explicit path argument overrides `testpaths`.

Only the unit lane runs `--cov` with the 100% gate. Why the lanes split this way: [0008: Split tests into lanes by runtime need](../decisions/0008-split-tests-into-lanes-by-runtime-need.md).

**Live output:** pytest captures output and shows it only for failing tests. Two flags stream it as the run happens, and they cover different streams:

- `-s` turns off capture, so anything printed to stdout appears live. In the eval lane that is ADK's own output: the logging plugin's per-event lines, progress bars, and results tables. Both CI eval steps pass it.
- `--log-cli-level=INFO` (lifecycle) or `--log-cli-level=DEBUG` (full detail) streams Python log records from the `logging` module, like the template's callbacks and library internals, in the timestamped format `pyproject.toml` sets. The flag is the switch; nothing streams by default. `DEBUG` includes model request and response content, so keep it out of CI logs for a consumer with real user data.

Eval-lane detail: [Agent evals](agent-evals.md) "Watching eval logs live".

```bash
uv run pytest tests/integration --log-cli-level=INFO
```

## Specialized lanes

The rest of this guide covers the unit lane. The non-unit lanes each carry their own reference doc:

- **Integration** (`tests/integration/`): the real FastAPI app against a real Postgres session service, with credentials and the model faked. See [Integration tests](integration-tests.md).
- **Smoke** (`tests/smoke/`): assertions against a live deployed URL, run post-deploy against a freshly applied Cloud Run revision. See [Smoke tests](smoke-tests.md).
- **Eval** (`tests/eval/`): real agent behavior scored against committed eval sets; the only lane that catches LLM behavioral regression. Cases split by pytest marker, and each marker is a CI gate: `deterministic` (exact tool-trajectory + ROUGE match) gates every PR, and `judge` (LLM-judged, non-deterministic) gates every merge to main, blocking in production mode. Inference runs the full `App` and its plugins, so evals score the same agent the deployed server runs. `tests/unit/test_eval_artifacts.py` schema-checks the eval data in the unit lane, with no LLM cost. See [Agent evals](agent-evals.md).

## Coverage requirements

**100% coverage required on production code.**

**Included:**
- All code in `src/` except explicitly excluded files (see below)

**Excluded:**
- `server.py` (FastAPI entrypoint - validate server behavior with integration tests)
- `**/agent.py` (pure ADK configuration - tests are the upstream project's responsibility)
- `**/prompt.py` (prompt templates - validate agent behavior with evaluations)
- `**/__init__.py` (module initialization)

## Test organization

### Directory structure

Lanes are top-level directories; unit test modules mirror source structure:

```
tests/
  eval/                          # LLM eval lane (real model, deterministic + judge markers)
  unit/
    conftest.py                  # Shared fixtures, mocks, and unit test environment setup
    test_callbacks.py            # Tests for src/your_agent/callbacks.py
    test_tools.py                # Tests for src/your_agent/tools.py
    test_config.py               # Tests for src/your_agent/config.py
    ...
  integration/                   # Postgres + FastAPI lane
    conftest.py                  # Docker setup for testcontainers only
    test_server_integration.py   # Fixtures, mocks, and tests
  smoke/                         # Live deployed-URL lane
```

Each lane owns its credential posture: the unit lane's `tests/unit/conftest.py` mocks credentials within the `pytest_configure` hook; the integration lane mocks credentials in an autouse session fixture; the smoke lane uses real credentials. The eval lane loads the real `.env` itself (an autouse fixture in the test module). There is deliberately no shared `tests/conftest.py`; its absence keeps the unit lane's credential mocking out of the eval and smoke lanes, which run against real credentials.

### Naming conventions

- **Files:** test module path mirrors source path: `src/<pkg>/config.py → tests/unit/test_config.py`; nested source paths flatten with underscores (`<pkg>/sub/foo.py → test_sub_foo.py`)
- **Functions:** `test_<what>_<condition>_<expected>`
- **Classes:** Group related tests for the same module/class (style preference)

### Shared fixtures

All reusable unit-lane fixtures go in `tests/unit/conftest.py`:
- Type hint fixture definitions with both parameters and return types
- Use pytest-mock type aliases for returns: `MockType`, `AsyncMockType`
- Factory pattern (not context managers)

### Package-name discovery

Lanes that reference the source package resolve its name at runtime from `src/` instead of hard-coding it: `next(SRC_DIR.glob("*/__init__.py")).parent.name`. The unit `conftest.py` uses it for mock patch targets, the integration lane for `APP_NAME`, and the eval lane for `AGENT_MODULE` (resolving `SRC_DIR` as `Path(__file__).parents[2]`). A consumer that renames the package reuses every lane with no edits, and `init_template.py` skips the unit conftest because it carries no literal package name.

The bare `next()` is intentional. The template has exactly one package under `src/`, so a violation raises `StopIteration` at import with a traceback on the exact line. A guard would trade one crash for another and would not catch the multiple-package case, where `next()` takes the first match. Discovery is duplicated per lane because there is no shared `tests/conftest.py` to hold it.

## Fixture patterns

### Test double naming

Test double classes and fixtures follow a strict naming convention (established in `tests/unit/conftest.py`):

| Kind | Prefix | Example | Returns |
|---|---|---|---|
| Test double class | `Mock` | `MockState`, `MockOAuthContextStore` | n/a (defined in conftest) |
| Instance fixture | `mock_` | `mock_state`, `mock_chat_client` | Single mock instance |
| Factory fixture | `create_mock_` | `create_mock_state`, `create_mock_oauth_store` | `Callable` that builds instances |
| Convenience fixture | (none) | `oauth_flow_config`, `valid_server_env` | Real objects / test data |

Factory fixtures use `_factory` as their inner function name:

```python
@pytest.fixture
def create_mock_state() -> Callable[..., MockState]:
    def _factory(data: dict | None = None) -> MockState:
        return MockState(data)

    return _factory
```

### Type hints

**Fixture definitions (strict in conftest.py):**
```python
from pytest_mock import MockerFixture
from pytest_mock.plugin import MockType


@pytest.fixture
def mock_session(mocker: MockerFixture) -> MockType:
    """Create a mock ADK session."""
    return mocker.MagicMock(spec=...)
```

**Test functions (relaxed):**
- Don't type hint custom fixtures (pytest handles DI by name)
- Optional type hints on built-in fixtures for IDE support

### Environment mocking

**No base env vars in `pytest_configure()`:** No module in the test import graph reads env vars at module level. `server.py` does (module-level `initialize_environment()`), but it's never imported during collection (PEP 562 lazy loading, coverage-excluded). Environment variables are set in test fixtures using `mocker.patch.dict`:

```python
def test_config_with_custom_region(mocker: MockerFixture) -> None:
    """Test configuration with non-default region."""
    mocker.patch.dict(os.environ, {"GOOGLE_CLOUD_LOCATION": "us-west1"})
    # Test config loading with custom region
```

`ServerEnv` tests build settings through the `isolated_environ` factory fixture, which sets `os.environ` to exactly the given variables and replaces the config module's `load_dotenv` with a no-op, so neither the developer's shell nor a local `.env` leaks in. Tests that exercise `.env` loading use the `create_dotenv` factory, which writes a temporary `.env` and points `load_dotenv` at it.

If a future import chain triggers env var reads at collection time, add direct `os.environ` assignments in `pytest_configure()` (see section below).

## ADK mock strategy

### Using conftest fixtures

Prefer fixtures from `conftest.py` for standard mocks:
- `mock_state` - ADK state object
- `mock_session` - ADK session
- `mock_context` - ReadonlyContext with user_id

### Never import mock classes

Never import mock classes directly in test files. Always use or add a fixture in `conftest.py`. For edge cases requiring custom internal structure, add a specific named fixture (like `mock_event_non_text_content`) rather than importing the class.

### Mirror real interfaces

ADK mocks must exactly mirror real ADK interfaces:
- Use `spec=` parameter to enforce interface
- Include all properties and methods used in code
- Match return types and signatures

## pytest_configure()

**Special case: unittest.mock before pytest-mock available**

`pytest_configure()` runs before test collection, so pytest-mock isn't available yet.
Use `unittest.mock` here for setup that must happen before tests load:

```python
def pytest_configure() -> None:
    """Configure test environment before test collection."""
    from unittest.mock import Mock, patch

    # Patch google.auth.default to prevent ADC lookup
    mock_creds = Mock(token="fake", valid=True, expired=False)
    patch("google.auth.default", return_value=(mock_creds, "test-project")).start()
    patch(
        "google.auth._default.default", return_value=(mock_creds, "test-project")
    ).start()

    # Environment variables: No module in the test import graph reads env vars at
    # module level. server.py does (initialize_environment()), but it's
    # never imported during collection (PEP 562 lazy loading, coverage-excluded).
    # If a future import chain triggers env var reads at collection time, set
    # defaults here using direct assignment:
    # import os
    # os.environ["KEY"] = "value"
```

See `tests/unit/conftest.py` for the complete implementation with detailed lifecycle comments.

## Pydantic validation testing

### Validation timing

Pydantic validates at model creation, not at property access:

```python
# Validation happens here ✓
config = ServerEnv.model_validate(env_dict)

# NOT here ✗
value = config.some_property
```

### Testing validation

Expect `ValidationError` at model creation:

```python
import pytest
from pydantic import ValidationError


def test_config_invalid_project_id():
    """Test that empty project ID raises validation error."""
    env_dict = {"GOOGLE_CLOUD_PROJECT": ""}

    with pytest.raises(ValidationError):
        ServerEnv.model_validate(env_dict)
```

## What to test

### Behaviors

Test function outputs and state changes:
- Return values are correct
- State is modified as expected
- Side effects occur (logging, callbacks)

### Error conditions

Test invalid inputs and edge cases:
- Invalid parameter types
- Missing required values
- Boundary conditions (empty, max, negative)

### Integration points

App and agent wiring (callbacks registered, tools attached, configuration flow) is validated by the integration lane against a real server.

## Mypy scope

mypy checks `tests/` alongside `src/` in strict mode. A `tests.*` override relaxes only fixture-parameter annotations and duck-typed mock arguments, and a `tests.*.conftest` override re-enables the annotation checks so fixture definitions stay fully typed. The override and the test patterns it shapes are in [Code quality → Test suite typing strategy](code-quality.md#test-suite-typing-strategy).

## Running tests

```bash
# Unit lane (default) with full coverage report
uv run pytest --cov --cov-report=term-missing

# HTML report for detailed view
uv run pytest --cov --cov-report=html
open htmlcov/index.html

# Other lanes by explicit path
uv run pytest tests/integration
uv run pytest tests/smoke
uv run pytest tests/eval

# Specific tests
uv run pytest tests/unit/test_callbacks.py -v
uv run pytest tests/unit/test_file.py::test_name -v

# Watch mode (requires pytest-watch)
uv run ptw
```

## Examples

See `tests/unit/conftest.py` and existing test files for complete patterns:
- Fixture factories
- ADK mocks
- Environment mocking
- Pydantic validation tests
- Async test patterns (with pytest-asyncio)

← [Back to References](README.md) | [Documentation](../README.md)
