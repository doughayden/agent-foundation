# AGENTS.md: Tests

Rules for writing and changing tests under `tests/`. Lane commands: `docs/getting-started.md` Test.

## Lanes and coverage

- Put each test in the lane its runtime needs: `tests/unit/` runs in-process with no network or credentials, `tests/integration/` runs against the real libraries and local services the project depends on (like a Postgres container), faking only remote calls that need the network or cost money; a test that needs a running stack, with nothing faked, belongs in `tests/smoke/`; add a lane folder for a runtime need none of these cover (like real credentials for a paid API)
- Folders select lanes: `testpaths` holds only `tests/unit`, so a bare `pytest` runs the unit lane alone and every other lane runs by its path (`uv run pytest tests/<lane>`); a lane that needs credentials fails without them, never skips, so a missing secret can't pass
- Markers label properties that cut across folders (like `slow`), never a lane; register each in `[tool.pytest.ini_options] markers`, since `--strict-markers` rejects unknown ones
- Unit tests make zero real API calls: patch each client so a real call fails, and assert on `caplog` records where the code logs its calls
- **100% coverage required on the unit lane:** exclude with `exclude_also` line patterns in `pyproject.toml` first; omit a whole file only when it's wiring another lane runs, named in its comment
- Test behaviors, error conditions and edge cases, not just statement coverage; close a coverage gap by testing real behavior or restructuring the code, never with a test that only exercises wiring

## Conftests and pytest_configure()

- **No shared `tests/conftest.py`, even for a benign shared value:** a later `pytest_configure` there could silently suppress a credentialed lane's credentials; duplicate a cross-lane value per lane instead
- Reusable fixtures live in each lane's `conftest.py`; after writing tests, check that shared setup moved into fixtures there
- Keep a lane to one test module where reasonable, with its fixtures in that module; add the lane's `conftest.py` only for a pytest hook (like `pytest_configure`) or for fixtures that several modules share
- **NEVER import from `conftest.py`** in a test module (mock classes, constants, helpers): use or add a fixture
- Set up the test environment in `pytest_configure()`, which runs before collection imports source modules; `unittest.mock` is right there (like patching `google.auth.default` before collection), since pytest-mock isn't loaded yet
- Assign test environment variables directly: `os.environ["VAR"] = "value"`, never `setdefault()`
- Type-hint every fixture definition, parameters and return type; mypy enforces annotations in conftest modules

## Fixtures and mocks

- Use the target package's own test fixtures when it ships them
- Otherwise mirror the real signature with pytest-mock and `spec=`: `mocker.Mock(spec=RealClient)`
- Return types use pytest-mock's aliases `MockType` and `AsyncMockType`, never `MagicMock` or `AsyncMock`; annotate a `mocker.Mock(...)` before returning it (`client: MockType = mocker.Mock(...)`), since mypy infers `Any`
- Factory pattern, not context managers: a factory fixture returns a `Callable` whose inner function is named `_factory`
- One-off environment override: `mocker.patch.dict(os.environ, {"VAR": "value"})`
- Patch with `mocker.patch.object`, never by assignment

## Naming

- Test functions: `test_<what>_<condition>_<expected>` by default (`test_create_user_with_duplicate_email_raises`); another descriptive pattern is fine when applied consistently
- Test-double classes: `Mock` prefix (`MockState`, `MockOAuthContextStore`), defined in `conftest.py`
- Instance fixtures: `mock_xxx`, returning one mock (`mock_chat_client`)
- Factory fixtures: `create_mock_xxx`, returning a `Callable` that builds mocks (`create_mock_tool_context`)
- Convenience fixtures: no prefix, returning real objects or test data (`valid_server_env`)

## Organization

- Mirror the source tree: `src/<pkg>/config.py` → `tests/unit/test_config.py`; nested source paths flatten with underscores (`<pkg>/sub/foo.py` → `test_sub_foo.py`)
- Group tests by feature in classes
- Parametrize when it removes repetition without hiding what each case checks

## Test typing

- `tests.*` relaxes mypy's `arg-type`, `no-untyped-def` and `no-untyped-call`; conftest modules re-enable the last two (`[[tool.mypy.overrides]]` in `pyproject.toml`)
- Don't annotate custom fixture parameters in test functions (pytest injects them by name); annotating built-ins like `mocker` and `caplog` is optional, for IDE help
- Prefer clear tests over strict typing: duck-typed mocks are fine, and relax a mypy or ruff rule for tests when it costs clarity
- Expect a Pydantic `ValidationError` at `model_validate()`

## Lane selection

Lanes select by explicit path; `testpaths = ["tests/unit"]` keeps a bare `pytest` off Postgres. Only `unit` carries the `--cov` 100% gate. Credential posture is per lane (`docs/references/testing.md` Directory structure). Coverage exclusions: `docs/references/code-quality.md` Coverage configuration; mypy overrides: `docs/references/code-quality.md` Test suite typing strategy.

## Eval lane

Full surface: `docs/references/agent-evals.md`.

- **Runner:** pytest calling `AgentEvaluator.evaluate_eval_set` is the only gate runner; **NEVER gate CI on `adk eval`** (exits 0 on failed cases, authoring only)
- **Gates:** `deterministic` = PR gate (`test_config.json`, `ci.yml` `agent-eval`); `judge` = merge gate (`full_eval_config.json`, `judge-eval.yml`, blocking only in production mode); both run live inference with real Vertex creds; never put deterministic criteria in `full_eval_config.json`
- **NO run knobs:** eval set, configs and run counts are module constants in `tests/eval/test_agent_eval.py`; never add workflow inputs or env overrides
- **A judge threshold is not the number you typed** (resolution = `rubrics x num_runs x invocations`; rubric subsidy floors at `(R-1)/R`): recompute effective thresholds when adding a rubric, a run or a multi-turn case, using "How a judge score is built" (do not re-derive)
- **Judge config:** `judge_model` and `http_options.timeout` explicit on every criterion; ADK sampling defaults, never `temperature: 0` plus a vote; `JUDGE_MODEL` in `tests/unit/test_pinned_versions.py` pins every judge and simulator model (bump together); never couple it to `ROOT_AGENT_MODEL`
- **Gate integrity (Template Internals):** `_gate` turns unscored runs and non-assertion errors into `EVAL_ERROR_EXIT_CODE`, so exit 1 means only a scored sub-threshold verdict; liveness probes run first as their own always-blocking step ("The CI gates", "What each gate proves")
- **Failure reporting (Template Internals):** native pytest only; **NEVER `pytest.exit` or `capsys`**; never drive `AgentEvaluator` underscore methods or run `adk eval` beside the gate; pass `-s` on every eval command
- **Stress-test by looping the command**, not by raising `num_runs`
- `tests/unit/test_eval_gate.py` covers the gate offline; keep it in the unit lane; `agent.py` must keep exporting `app` (App-aware evals); cross-session memory is not eval-testable

## Smoke lane

Post-deploy only (`smoke.yml`, called from `cd.yml` after each env apply), never in `ci.yml`. Single module, no conftest, real creds; authenticates by impersonating the invoker SA in-process for an OIDC ID token (no token through env). Layers, auth, and CI wiring: `docs/references/smoke-tests.md`.

## Lane conftests

**pytest_configure()** in the unit conftest mocks Google auth before collection and sets no env vars. Detail: `docs/references/testing.md` pytest_configure().

Integration's conftest holds ONLY Docker setup, eval's ONLY the exit-status hook (`docs/references/integration-tests.md` Run it locally). Keep those docs runtime-agnostic: describe the context/socket mechanism, never a specific runtime or local shim.

## ADK mocks and patterns

**ADK mocks:** custom mocks mirror real ADK interfaces and live in `tests/unit/conftest.py` (readonly contexts, callback contexts, tool contexts, LLM request/response shapes). For edge cases requiring custom internal structure, add a specific named fixture.

- **InstructionProvider:** function `def fn(ctx: ReadonlyContext) -> str`; pass the function ref (not called) to `GlobalInstructionPlugin(fn)`; the plugin calls it at runtime; test with `MockReadonlyContext`
- **Async callbacks:** `asyncio_mode = "auto"` in `pyproject.toml`; verify with `caplog`
- **Controlled errors:** `MockMemoryCallbackContext(should_raise, error_message)`

## Package-name discovery

Lanes resolve the package at runtime (`next(SRC_DIR.glob("*/__init__.py")).parent.name`) instead of hard-coding it (unit `conftest.py`, integration `APP_NAME`, eval `AGENT_MODULE`), so a consumer that renames the package reuses every lane unedited. **Do not wrap the bare `next()`** (intentional fail-fast on the single-package invariant) and **do not centralize it** (duplicated per lane by design). Rationale: `docs/references/testing.md` Package-name discovery.
