"""Unit test fixtures: no network, no external services.

``pytest_configure()`` mocks Google auth so unit collection never touches real
credentials. Config tests stay off the real ``.env`` via ``isolated_environ``.
"""

from __future__ import annotations

import importlib.util
import json
import os
from collections.abc import Callable, Iterator
from itertools import count
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any

import pytest
from pytest_mock import MockerFixture, MockType

if TYPE_CHECKING:
    from google.adk.evaluation.eval_result import EvalCaseResult
    from langchain_core.embeddings import DeterministicFakeEmbedding

# Source root holding the single agent package (src/<package>/). The package name is
# derived from it so a consumer that renames the package reuses these fixtures
# with no edits — patch targets below build off PACKAGE_NAME rather than a literal.
SRC_DIR = Path(__file__).parents[2] / "src"

# The package directory name. The template has exactly one package under src/, so the
# lone dir with an __init__.py is unambiguous; the marker skips non-package entries
# (.DS_Store, *.egg-info).
PACKAGE_NAME = next(SRC_DIR.glob("*/__init__.py")).parent.name

# The eval lane's gate module and conftest. Tests have no __init__.py and run under
# --import-mode=importlib, so they are loaded by path rather than imported by name.
EVAL_LANE_DIR = Path(__file__).parents[1] / "eval"
EVAL_GATE_MODULE_PATH = EVAL_LANE_DIR / "test_agent_eval.py"
EVAL_CONFTEST_PATH = EVAL_LANE_DIR / "conftest.py"

# Names in telemetry.py that mock_telemetry_sdk replaces
TELEMETRY_SDK_NAMES = (
    "TracerProvider",
    "LoggerProvider",
    "MeterProvider",
    "BatchSpanProcessor",
    "BatchLogRecordProcessor",
    "PeriodicExportingMetricReader",
    "OTLPSpanExporter",
    "OTLPLogExporter",
    "OTLPMetricExporter",
    "LoggingInstrumentor",
    "build_resources",
    "build_sampler",
    "google_channel_credentials",
)


def pytest_configure(config: pytest.Config) -> None:
    """Set the test environment before collection imports any source module.

    Order: ``pytest_configure()`` -> collection (imports test and source modules)
    -> session setup (fixtures, including pytest-mock) -> tests. Source code that
    reads the environment or calls out at import time runs during collection, so
    its environment and patches belong here.

    - Assign variables directly: ``os.environ["VAR"] = "value"``, never ``setdefault``
    - Patch with ``unittest.mock.patch(...).start()``; pytest-mock is not loaded yet
    - Import source packages inside fixtures, never at this module's top level

    Agent modules can look up Google credentials at import time, so Google auth is
    patched here. This is the only place ``unittest.mock`` is used; fixtures and
    tests use pytest-mock. A top-level source import in this module runs when
    pytest loads it, before these patches start, and could reach real credentials.
    """
    from unittest.mock import Mock, patch

    # Patch google.auth.default to prevent Application Default Credentials lookup
    mock_credentials = Mock()
    mock_credentials.token = "test-mock-token-totally-not-real"  # noqa: S105
    mock_credentials.valid = True
    mock_credentials.expired = False
    mock_credentials.refresh = Mock()
    mock_credentials.universe_domain = "googleapis.com"

    # Patch both public and private auth paths (ADK uses private path internally)
    auth_patcher = patch(
        "google.auth.default", return_value=(mock_credentials, "test-project")
    )
    auth_patcher.start()

    auth_private_patcher = patch(
        "google.auth._default.default", return_value=(mock_credentials, "test-project")
    )
    auth_private_patcher.start()

    # Environment variables: No module in the test import graph reads env vars at
    # module level. server.py does (initialize_environment()), but it's
    # never imported during collection (PEP 562 lazy loading, coverage-excluded).
    # If a future import chain triggers env var reads at collection time, set
    # defaults here using direct assignment:
    # import os
    # os.environ["KEY"] = "value"


# ADK Callback Mock Objects for testing callbacks
class MockState:
    """Mock State object for ADK callback testing.

    Supports both dictionary-style access and to_dict() method
    to match ADK's state interface.
    """

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        """Initialize mock state with optional data."""
        self._data = data if data is not None else {}

    def to_dict(self) -> dict[str, Any]:
        """Convert state to dictionary."""
        return self._data

    def get(self, key: str, default: Any = None) -> Any:
        """Get item from state with optional default."""
        return self._data.get(key, default)

    def __getitem__(self, key: str) -> Any:
        """Get item using dictionary syntax."""
        return self._data[key]

    def __setitem__(self, key: str, value: Any) -> None:
        """Set item using dictionary syntax."""
        self._data[key] = value

    def __contains__(self, key: str) -> bool:
        """Check if key exists in state."""
        return key in self._data


class MockContent:
    """Mock Content object for ADK callback testing.

    Used for user_content and llm_content in callbacks.
    """

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        """Initialize mock content with optional data."""
        self._data = data if data is not None else {"text": "test content"}

    def model_dump(self, **_kwargs: Any) -> dict[str, Any]:
        """Serialize content to dictionary."""
        return self._data


class MockSession:
    """Mock ADK Session for testing.

    Minimal mock used by MockReadonlyContext.
    """

    def __init__(self, user_id: str = "test_user_123") -> None:
        """Initialize mock session with user_id."""
        self.user_id = user_id


class MockMemoryCallbackContext:
    """Minimal mock CallbackContext for add_session_to_memory callback testing.

    Controls behavior through constructor parameters instead of rebuilding
    ADK's internal logic. This keeps tests independent of ADK implementation.
    """

    def __init__(
        self,
        should_raise: type[Exception] | None = None,
        error_message: str = "",
    ) -> None:
        """Initialize mock callback context with controlled behavior.

        Args:
            should_raise: Exception type to raise when add_session_to_memory is called.
                         None means the call succeeds.
            error_message: Message for the exception if should_raise is set.
        """
        self._should_raise = should_raise
        self._error_message = error_message
        self.add_session_to_memory_called = False

    async def add_session_to_memory(self) -> None:
        """Mock implementation that either succeeds or raises controlled exception.

        Raises:
            Exception: The exception type configured in __init__ if should_raise is set.
        """
        self.add_session_to_memory_called = True
        if self._should_raise:
            raise self._should_raise(self._error_message)


class MockLoggingCallbackContext:
    """Mock CallbackContext for LoggingCallbacks testing.

    Used for agent and model callbacks testing.
    """

    def __init__(
        self,
        agent_name: str = "test_agent",
        invocation_id: str = "test-invocation-123",
        state: MockState | None = None,
        user_content: MockContent | None = None,
    ) -> None:
        """Initialize mock callback context for logging callbacks."""
        self.agent_name = agent_name
        self.invocation_id = invocation_id
        self.state = state if state is not None else MockState()
        self.user_content = user_content


class MockLlmRequest:
    """Mock LlmRequest for model callbacks."""

    def __init__(self, contents: list[MockContent] | None = None) -> None:
        """Initialize mock LLM request."""
        if contents is None:
            contents = [
                MockContent({"text": "system prompt"}),
                MockContent({"text": "user message"}),
            ]
        self.contents = contents


class MockLlmResponse:
    """Mock LlmResponse for model callbacks."""

    def __init__(
        self,
        content: MockContent | None = None,
    ) -> None:
        """Initialize mock LLM response."""
        self.content = content


class MockEventActions:
    """Mock EventActions for tool callbacks."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        """Initialize mock event actions."""
        self._data = data if data is not None else {"action": "execute"}

    def model_dump(self, **_kwargs: Any) -> dict[str, Any]:
        """Serialize actions to dictionary."""
        return self._data


class MockToolContext:
    """Mock ToolContext for tool callbacks."""

    def __init__(
        self,
        agent_name: str = "test_agent",
        invocation_id: str = "test-invocation-456",
        state: MockState | None = None,
        user_content: MockContent | None = None,
        actions: MockEventActions | None = None,
    ) -> None:
        """Initialize mock tool context."""
        self.agent_name = agent_name
        self.invocation_id = invocation_id
        self.state = state if state is not None else MockState()
        self.user_content = user_content
        self.actions = actions if actions is not None else MockEventActions()


class MockBaseTool:
    """Mock BaseTool for tool callbacks."""

    def __init__(self, name: str = "test_tool") -> None:
        """Initialize mock tool."""
        self.name = name


class MockReadonlyContext:
    """Mock ReadonlyContext for testing InstructionProvider functions.

    Provides read-only access to invocation metadata and session state,
    matching the interface of google.adk.agents.readonly_context.ReadonlyContext.

    To customize user_id, pass a MockSession with the desired user_id:
        MockReadonlyContext(session=MockSession(user_id="custom_user"))
    """

    def __init__(
        self,
        agent_name: str = "test_agent",
        invocation_id: str = "test-inv-readonly",
        state: dict[str, Any] | None = None,
        user_content: MockContent | None = None,
        session: MockSession | None = None,
    ) -> None:
        """Initialize mock readonly context.

        Args:
            agent_name: Name of the agent.
            invocation_id: ID of the current invocation.
            state: Session state dictionary (read-only).
            user_content: Optional user content that started the invocation.
            session: Optional session object. If not provided, creates MockSession
                     with default user_id.
        """
        self._agent_name = agent_name
        self._invocation_id = invocation_id
        self._state = state if state is not None else {}
        self._user_content = user_content
        self._session = session if session is not None else MockSession()

    @property
    def agent_name(self) -> str:
        """The name of the agent that is currently running."""
        return self._agent_name

    @property
    def invocation_id(self) -> str:
        """The current invocation id."""
        return self._invocation_id

    @property
    def state(self) -> dict[str, Any]:
        """The state of the current session (read-only)."""
        return self._state.copy()  # Return a copy to enforce read-only

    @property
    def user_content(self) -> MockContent | None:
        """The user content that started this invocation."""
        return self._user_content

    @property
    def session(self) -> MockSession:
        """The current session for this invocation."""
        return self._session

    @property
    def user_id(self) -> str:
        """The user ID from the current session."""
        return self._session.user_id


# Fixtures for ADK callback testing
@pytest.fixture
def mock_state() -> MockState:
    """Create a mock state with test data."""
    return MockState({"user_id": "user123", "session_data": {"key": "value"}})


@pytest.fixture
def create_mock_state() -> Callable[..., MockState]:
    """Factory for MockState with custom data."""

    def _factory(data: dict[str, Any] | None = None) -> MockState:
        return MockState(data)

    return _factory


@pytest.fixture
def mock_content() -> MockContent:
    """Create a mock content with test data."""
    return MockContent({"text": "Hello, agent!"})


@pytest.fixture
def create_mock_content() -> Callable[..., MockContent]:
    """Factory for MockContent with custom data."""

    def _factory(data: dict[str, Any] | None = None) -> MockContent:
        return MockContent(data)

    return _factory


@pytest.fixture
def mock_logging_callback_context(
    mock_state: MockState, mock_content: MockContent
) -> MockLoggingCallbackContext:
    """Create a mock logging callback context with full data."""
    return MockLoggingCallbackContext(
        agent_name="my_agent",
        invocation_id="inv-789",
        state=mock_state,
        user_content=mock_content,
    )


@pytest.fixture
def create_mock_logging_context() -> Callable[..., MockLoggingCallbackContext]:
    """Factory for MockLoggingCallbackContext with custom parameters."""

    def _factory(**kwargs: Any) -> MockLoggingCallbackContext:
        return MockLoggingCallbackContext(**kwargs)

    return _factory


@pytest.fixture
def mock_llm_request() -> MockLlmRequest:
    """Create a mock LLM request with default messages."""
    return MockLlmRequest(
        contents=[
            MockContent({"text": "system prompt"}),
            MockContent({"text": "user message"}),
        ]
    )


@pytest.fixture
def create_mock_llm_request() -> Callable[..., MockLlmRequest]:
    """Factory for MockLlmRequest with custom contents."""

    def _factory(contents: list[MockContent] | None = None) -> MockLlmRequest:
        return MockLlmRequest(contents)

    return _factory


@pytest.fixture
def mock_llm_response() -> MockLlmResponse:
    """Create a mock LLM response with content."""
    return MockLlmResponse(
        content=MockContent({"text": "The answer is 42", "confidence": 0.95})
    )


@pytest.fixture
def create_mock_llm_response() -> Callable[..., MockLlmResponse]:
    """Factory for MockLlmResponse with custom content."""

    def _factory(content: MockContent | None = None) -> MockLlmResponse:
        return MockLlmResponse(content=content)

    return _factory


@pytest.fixture
def mock_event_actions() -> MockEventActions:
    """Create mock event actions with test data."""
    return MockEventActions({"action": "run", "params": ["arg1", "arg2"]})


@pytest.fixture
def mock_tool_context(
    mock_event_actions: MockEventActions,
) -> MockToolContext:
    """Create a mock tool context with full data."""
    return MockToolContext(
        agent_name="tool_agent",
        invocation_id="tool-inv-123",
        state=MockState({"tool_state": "active"}),
        user_content=MockContent({"text": "Execute tool"}),
        actions=mock_event_actions,
    )


@pytest.fixture
def create_mock_tool_context() -> Callable[..., MockToolContext]:
    """Factory for MockToolContext with custom parameters."""

    def _factory(**kwargs: Any) -> MockToolContext:
        return MockToolContext(**kwargs)

    return _factory


@pytest.fixture
def mock_tool_context_empty_state(
    mock_event_actions: MockEventActions,
) -> MockToolContext:
    """Create a mock tool context with empty state."""
    return MockToolContext(
        agent_name="tool_agent",
        invocation_id="tool-inv-empty",
        state=MockState({}),
        user_content=MockContent({"text": "Execute tool"}),
        actions=mock_event_actions,
    )


@pytest.fixture
def mock_base_tool() -> MockBaseTool:
    """Create a mock tool with default name."""
    return MockBaseTool(name="test_tool")


@pytest.fixture
def create_mock_base_tool() -> Callable[..., MockBaseTool]:
    """Factory for MockBaseTool with custom name."""

    def _factory(name: str = "test_tool") -> MockBaseTool:
        return MockBaseTool(name)

    return _factory


@pytest.fixture
def mock_memory_callback_context() -> MockMemoryCallbackContext:
    """Create a mock callback context that succeeds."""
    return MockMemoryCallbackContext()


@pytest.fixture
def create_mock_memory_callback_context() -> Callable[..., MockMemoryCallbackContext]:
    """Factory for MockMemoryCallbackContext with custom parameters."""

    def _factory(**kwargs: Any) -> MockMemoryCallbackContext:
        return MockMemoryCallbackContext(**kwargs)

    return _factory


@pytest.fixture
def mock_readonly_context() -> MockReadonlyContext:
    """Create a mock readonly context for InstructionProvider testing."""
    return MockReadonlyContext(
        agent_name="instruction_test_agent",
        invocation_id="readonly-inv-123",
        state={"user_tier": "premium", "language": "en"},
    )


# Config testing fixtures
@pytest.fixture
def valid_server_env() -> dict[str, str]:
    """Valid environment variables for ServerEnv model.

    Returns:
        Dictionary with minimal required fields for ServerEnv.
    """
    return {
        "GOOGLE_CLOUD_PROJECT": "test-project",
        "AGENT_NAME": "test-agent",
        "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "EVENT_ONLY",
    }


@pytest.fixture
def isolated_environ(mocker: MockerFixture) -> Callable[[dict[str, str]], None]:
    """Factory that sets ``os.environ`` to exactly the given variables.

    Also replaces ``load_dotenv`` in the config module with a no-op, so neither the
    developer's shell nor a local ``.env`` reaches the result. Tests exercising
    ``.env`` use ``create_dotenv`` instead.

    Returns:
        Function that replaces the environment with its argument.
    """
    mocker.patch(f"{PACKAGE_NAME}.config.load_dotenv")

    def _factory(variables: dict[str, str]) -> None:
        mocker.patch.dict(os.environ, variables, clear=True)

    return _factory


@pytest.fixture
def create_dotenv(mocker: MockerFixture, tmp_path: Path) -> Callable[[str], Path]:
    """Factory that writes a ``.env`` file above a temporary working directory.

    Restores the real ``load_dotenv`` in the config module and points the working
    directory two levels below the file, so the template's own lookup (upward from
    the working directory) and python-dotenv's precedence over ``os.environ`` both
    run for real. Use with ``isolated_environ``, called first, which this patch then
    replaces.

    Returns:
        Function taking the file content and returning the written path.
    """
    import dotenv

    def _factory(content: str) -> Path:
        env_file = tmp_path / ".env"
        env_file.write_text(content)
        working_directory = tmp_path / "app" / "src"
        working_directory.mkdir(parents=True)
        mocker.patch(f"{PACKAGE_NAME}.config.load_dotenv", dotenv.load_dotenv)
        mocker.patch("os.getcwd", return_value=str(working_directory))
        return env_file

    return _factory


@pytest.fixture
def mock_sys_exit(mocker: MockerFixture) -> MockType:
    """Mock sys.exit with SystemExit side effect for testing validation failures.

    Returns:
        Mock object for sys.exit that raises SystemExit(1).
    """
    return mocker.patch("sys.exit", side_effect=SystemExit(1))


@pytest.fixture
def mock_print_config(mocker: MockerFixture) -> Callable[[type], MockType]:
    """Factory fixture for mocking print_config on any model class.

    Returns:
        Function that patches print_config on a given model class.
    """

    def _mock_print_config(model_class: type) -> MockType:
        """Patch print_config on a model class.

        Args:
            model_class: The Pydantic model class to mock print_config on.

        Returns:
            Mock object for the print_config method.
        """
        return mocker.patch.object(model_class, "print_config", autospec=True)

    return _mock_print_config


def _load_module_by_path(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def eval_gate() -> ModuleType:
    """The eval lane's gate module, loaded by path for its offline helpers.

    Loading runs its module-level setup (package discovery, config and eval set
    validation), which reads only repo files. Its fixtures and tests are not
    registered, since pytest never collects this module object.
    """
    return _load_module_by_path("eval_gate_under_test", EVAL_GATE_MODULE_PATH)


@pytest.fixture(scope="session")
def eval_lane_conftest() -> ModuleType:
    """The eval lane's conftest, loaded by path to test its exit-status hook."""
    return _load_module_by_path("eval_lane_conftest_under_test", EVAL_CONFTEST_PATH)


@pytest.fixture
def create_eval_case_result() -> Callable[..., EvalCaseResult]:
    """Factory for one run's ``EvalCaseResult`` shaped like ADK's real results.

    Returns:
        Function taking ``scores`` (gating metric name to overall score, ``None``
        for unscored), ``efficiency`` (auto-added efficiency metric name to score;
        ``None`` mimics a crashed one, which ADK reports as not evaluated),
        ``rubrics`` (rubric metric name to its configured rubric ids) and
        ``rubric_scores`` (rubric metric name to judged rubric id and score; an id
        left out was never judged), and ``turns`` (one dict per turn, metric name to
        that turn's score; a name also in ``efficiency`` is non-gating there too). A
        rubric metric's overall score is the mean of its judged rubric scores, as ADK
        computes it.
    """
    from google.adk.evaluation.eval_case import Invocation
    from google.adk.evaluation.eval_metrics import (
        BaseCriterion,
        EvalMetricResult,
        EvalMetricResultDetails,
        EvalMetricResultPerInvocation,
        EvalStatus,
        RubricScore,
    )
    from google.adk.evaluation.eval_result import EvalCaseResult
    from google.genai import types

    threshold = 0.5

    def _factory(
        scores: dict[str, float | None] | None = None,
        efficiency: dict[str, float | None] | None = None,
        rubrics: dict[str, list[str]] | None = None,
        rubric_scores: dict[str, dict[str, float | None]] | None = None,
        turns: list[dict[str, float | None]] | None = None,
        eval_id: str = "case",
        session_id: str = "session",
    ) -> EvalCaseResult:
        metrics = [
            EvalMetricResult(
                metric_name=name,
                score=score,
                threshold=threshold,
                eval_status=(
                    EvalStatus.NOT_EVALUATED if score is None else EvalStatus.PASSED
                ),
            )
            for name, score in (scores or {}).items()
        ]
        metrics += [
            EvalMetricResult(
                metric_name=name,
                score=score,
                eval_status=(
                    EvalStatus.NOT_EVALUATED
                    if score is None
                    else EvalStatus.INFORMATIONAL
                ),
            )
            for name, score in (efficiency or {}).items()
        ]
        for name, rubric_ids in (rubrics or {}).items():
            judged = (rubric_scores or {}).get(name, {})
            values = [score for score in judged.values() if score is not None]
            metrics.append(
                EvalMetricResult(
                    metric_name=name,
                    score=sum(values) / len(values) if values else None,
                    threshold=threshold,
                    criterion=BaseCriterion.model_validate(
                        {
                            "threshold": threshold,
                            "rubrics": [{"rubric_id": rid} for rid in rubric_ids],
                        }
                    ),
                    eval_status=EvalStatus.PASSED,
                    details=EvalMetricResultDetails(
                        rubric_scores=[
                            RubricScore(rubric_id=rid, score=score)
                            for rid, score in judged.items()
                        ]
                    ),
                )
            )
        return EvalCaseResult(
            eval_set_id="set",
            eval_id=eval_id,
            final_eval_status=EvalStatus.PASSED if metrics else EvalStatus.FAILED,
            overall_eval_metric_results=metrics,
            eval_metric_result_per_invocation=[
                EvalMetricResultPerInvocation(
                    actual_invocation=Invocation(
                        invocation_id=f"turn_{index}",
                        user_content=types.Content(role="user", parts=[]),
                    ),
                    eval_metric_results=[
                        EvalMetricResult(
                            metric_name=name,
                            score=score,
                            threshold=None if name in (efficiency or {}) else threshold,
                            eval_status=(
                                EvalStatus.NOT_EVALUATED
                                if score is None
                                else EvalStatus.PASSED
                            ),
                        )
                        for name, score in turn.items()
                    ],
                )
                for index, turn in enumerate(turns or [], start=1)
            ],
            session_id=session_id,
        )

    return _factory


@pytest.fixture
def create_mock_evaluate_eval_set(
    mocker: MockerFixture, eval_gate: ModuleType
) -> Callable[..., MockType]:
    """Factory patching ``AgentEvaluator.evaluate_eval_set`` with a scripted run.

    Returns:
        Function taking ``runs`` (``EvalCaseResult`` objects saved to the gate's
        results manager, as ADK saves them before raising) and ``raises``
        (exception raised after saving). Returns the patch mock.
    """

    def _factory(
        runs: list[EvalCaseResult] | None = None,
        raises: BaseException | None = None,
    ) -> MockType:
        async def _evaluate(**kwargs: Any) -> None:
            kwargs["eval_set_results_manager"].save_eval_set_result(
                app_name=kwargs["app_name"],
                eval_set_id="set",
                eval_case_results=list(runs or []),
            )
            if raises is not None:
                raise raises

        return mocker.patch.object(
            eval_gate.AgentEvaluator,
            "evaluate_eval_set",
            new_callable=mocker.AsyncMock,
            side_effect=_evaluate,
        )

    return _factory


@pytest.fixture
def mock_set_exit_status(mocker: MockerFixture) -> MockType:
    """Stand-in for the eval lane's ``set_exit_status`` fixture."""
    set_exit_status: MockType = mocker.Mock(spec=lambda code: None)
    return set_exit_status


@pytest.fixture
def create_mock_session(mocker: MockerFixture) -> Callable[..., MockType]:
    """Factory for a ``pytest.Session`` double with a real stash.

    Returns:
        Function taking ``exitstatus`` and an optional ``stash_entries`` mapping
        of stash key to value.
    """

    def _factory(
        exitstatus: int = 1, stash_entries: dict[Any, Any] | None = None
    ) -> MockType:
        session: MockType = mocker.Mock(spec=pytest.Session, exitstatus=exitstatus)
        session.config.stash = pytest.Stash()
        for key, value in (stash_entries or {}).items():
            session.config.stash[key] = value
        return session

    return _factory


# Telemetry fixtures
@pytest.fixture
def mock_telemetry_sdk(mocker: MockerFixture) -> dict[str, MockType]:
    """Replace the SDK classes, globals and loggers ``configure_telemetry`` touches.

    Global provider setters are patched so no test changes process-wide providers,
    and the ``opentelemetry`` and root loggers are restored after each test.

    Returns:
        Mocks keyed by the patched name in the telemetry module (the
        ``uvicorn.access`` filters are restored after each test), the three
        ``set_*_provider`` setters keyed by their function names, and the root
        logger's ``setLevel`` as ``root_set_level``.
    """
    telemetry = importlib.import_module(f"{PACKAGE_NAME}.telemetry")
    mocks: dict[str, MockType] = {
        name: mocker.patch.object(telemetry, name) for name in TELEMETRY_SDK_NAMES
    }
    empty = telemetry.Resource.get_empty()
    mocks["build_resources"].return_value = (empty, empty)
    mocks["set_tracer_provider"] = mocker.patch.object(
        telemetry.trace, "set_tracer_provider"
    )
    mocks["set_logger_provider"] = mocker.patch.object(
        telemetry.logs, "set_logger_provider"
    )
    mocks["set_meter_provider"] = mocker.patch.object(
        telemetry.metrics, "set_meter_provider"
    )
    sdk_logger = telemetry.logging.getLogger("opentelemetry")
    mocker.patch.object(sdk_logger, "handlers", [])
    mocker.patch.object(sdk_logger, "propagate", True)
    access_logger = telemetry.logging.getLogger("uvicorn.access")
    mocker.patch.object(access_logger, "filters", [])
    mocks["root_set_level"] = mocker.patch.object(
        telemetry.logging.getLogger(), "setLevel"
    )
    return mocks


@pytest.fixture
def create_mock_gh(tmp_path: Path) -> Callable[..., Path]:
    """Build a fake ``gh`` for the promotion summary script's two API reads.

    The fake serves GitHub-shaped JSON for ``repos/<repo>/commits/<ref>`` and pipes it
    through ``jq`` with the caller's ``--jq`` filter, so the script's own filters run.
    The factory returns a directory to put first on ``PATH``.

    Args:
        sha: The commit the files read answers for.
        files: Filenames the commit changes.
        tag_sha: Commit the version tag resolves to; ``None`` answers 404.
        fail: ``"files"`` or ``"tag"`` makes that read fail with HTTP 502.
    """

    def _factory(
        *,
        sha: str,
        files: list[str],
        tag_sha: str | None,
        fail: str | None = None,
    ) -> Path:
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "files.json").write_text(
            json.dumps({"sha": sha, "files": [{"filename": f} for f in files]})
        )
        (bin_dir / "tag.json").write_text(json.dumps({"sha": tag_sha}))
        script = bin_dir / "gh"
        script.write_text(
            "#!/bin/sh\n"
            f'dir="{bin_dir}"; fail="{fail}"; tag_sha="{tag_sha}"\n'
            'path="$2"; filter="$4"\n'
            'bad() { echo "HTTP 502: Bad Gateway" >&2; exit 1; }\n'
            'missing() { echo "Not Found (HTTP 404)" >&2; exit 1; }\n'
            'case "$path" in\n'
            f"  */commits/{sha})\n"
            '    [ "$fail" = files ] && bad\n'
            '    jq -r "$filter" "$dir/files.json" ;;\n'
            "  */commits/*)\n"
            '    [ "$fail" = tag ] && bad\n'
            '    [ "$tag_sha" = None ] && missing\n'
            '    jq -r "$filter" "$dir/tag.json" ;;\n'
            '  *) echo "unexpected gh call: $*" >&2; exit 2 ;;\n'
            "esac\n"
        )
        script.chmod(0o755)
        return bin_dir

    return _factory


@pytest.fixture
def create_commit_message_file(tmp_path: Path) -> Callable[[str], Path]:
    """Return a factory that writes the message file git passes to commit-msg."""
    counter = count()

    def _factory(message: str) -> Path:
        path = tmp_path / f"COMMIT_EDITMSG-{next(counter)}"
        path.write_text(message)
        return path

    return _factory


# Knowledge base fixtures: a temporary corpus and index, embedded offline
SAMPLE_CORPUS = {
    "handbook.md": (
        "# Sample handbook\n\n"
        "Text before the first section is dropped.\n\n"
        "## Meal allowance\n\nThe meal allowance is 68 US dollars per day.\n\n"
        "## Lodging limits\n\nHotel stays are capped at 210 US dollars per night.\n"
    ),
    "history.md": (
        "# Sample history\n\n"
        "## Founding\n\nThe company was founded in 2009 in Duluth.\n\n"
        "## Growth\n\nThe company runs 37 stores.\n"
    ),
}


class MockFailingEmbeddings:
    """Embeddings double whose every call raises, like a client without credentials."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error or RuntimeError("Could not find default credentials")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise self.error

    def embed_query(self, text: str) -> list[float]:
        raise self.error

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        raise self.error

    async def aembed_query(self, text: str) -> list[float]:
        raise self.error


@pytest.fixture
def fake_embeddings() -> DeterministicFakeEmbedding:
    """Deterministic offline embeddings at the configured vector size."""
    from langchain_core.embeddings import DeterministicFakeEmbedding

    retrieval = importlib.import_module(f"{PACKAGE_NAME}.retrieval")
    return DeterministicFakeEmbedding(size=retrieval.EMBEDDING_DIMENSIONS)


@pytest.fixture
def failing_embeddings() -> MockFailingEmbeddings:
    """Embeddings double that raises on every call."""
    return MockFailingEmbeddings()


@pytest.fixture
def create_corpus(tmp_path: Path) -> Callable[..., Path]:
    """Factory that writes Markdown documents into a temporary corpus folder.

    Returns:
        Function taking ``{file name: text}`` (default ``SAMPLE_CORPUS``) and
        returning the folder.
    """

    def _factory(documents: dict[str, str] | None = None) -> Path:
        corpus_dir = tmp_path / "knowledge_base"
        corpus_dir.mkdir(exist_ok=True)
        for name, text in (documents or SAMPLE_CORPUS).items():
            (corpus_dir / name).write_text(text)
        return corpus_dir

    return _factory


@pytest.fixture
def isolated_knowledge_base(
    mocker: MockerFixture,
    create_corpus: Callable[..., Path],
    fake_embeddings: DeterministicFakeEmbedding,
) -> Iterator[Path]:
    """Build an index of ``SAMPLE_CORPUS`` and point the retrieval module at it.

    Replaces the embeddings client with ``fake_embeddings`` and clears the module's
    cached client and index before and after the test.

    Returns:
        The temporary corpus folder holding the index and fingerprint.
    """
    retrieval = importlib.import_module(f"{PACKAGE_NAME}.retrieval")
    corpus_dir = create_corpus()
    index_file = corpus_dir / "index.json"
    fingerprint_file = corpus_dir / "index.meta.json"
    retrieval.write_index(fake_embeddings, corpus_dir, index_file, fingerprint_file)
    mocker.patch.object(retrieval, "KNOWLEDGE_BASE_DIR", corpus_dir)
    mocker.patch.object(retrieval, "INDEX_FILE", index_file)
    mocker.patch.object(retrieval, "FINGERPRINT_FILE", fingerprint_file)
    retrieval.load_index.cache_clear()
    mocker.patch.object(retrieval, "default_embeddings", return_value=fake_embeddings)
    yield corpus_dir
    retrieval.load_index.cache_clear()
