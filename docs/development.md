# Development

Day-to-day development workflow, code quality, testing, and connecting to deployed resources.

## Local development

Start the agent with `uv run server`. It reads `.env` (setup: [Getting started](getting-started.md)) and needs no containers or deployed infrastructure.

```bash
SERVE_WEB_INTERFACE=TRUE uv run server                     # API and ADK web UI at 127.0.0.1:8000
SERVE_WEB_INTERFACE=TRUE RELOAD_AGENTS=TRUE uv run server  # Reload the agent on edits under src/
LOG_LEVEL=DEBUG uv run server                              # Debug logging
```

With the service URIs in `.env` unset, ADK stores sessions and artifacts locally under `src/<package>/.adk/` and keeps memory in-process ([Environment variables: Cloud resources](environment-variables.md#cloud-resources)). `.env` is shared with Docker Compose: with the URIs set, `uv run server` uses the deployed services instead, and reaching the session database needs an IAP tunnel: Compose starts one, or start it yourself ([Cloud backend options](references/cloud-backend-options.md)).

`RELOAD_AGENTS` reloads the agent, tools, callbacks and prompt; restart the server after changing `server.py`, `config.py`, `telemetry.py` or `.env`. Local runs export traces and logs to Google Cloud like the deployed service; metrics go to Google locally only with `cloud.region` in `OTEL_RESOURCE_ATTRIBUTES` ([Agent observability with OpenTelemetry: Viewing telemetry in Google Cloud](observability.md#viewing-telemetry-in-google-cloud)). Set `OTEL_RESOURCE_ATTRIBUTES=service.namespace=<your-name>` in `.env` so teammates can filter to your traces when reviewing experiments. Full variable reference: [Environment variables](environment-variables.md).

## Feature branch workflow

Branch names, commit titles, signing and pull request rules: `CONTRIBUTING.md` at the repo root.

```bash
# Create branch <type>/<name>, the type a Conventional Commits type
git checkout -b feat/your-feature-name

# Develop locally
SERVE_WEB_INTERFACE=TRUE RELOAD_AGENTS=TRUE uv run server

# Commit with a Conventional Commits title; the hooks run lint, format and type checks
git add . && git commit -m "feat: add new tool"

# Before pushing: unit tests (100% coverage) and the Postgres integration lane (needs Docker)
# Add --log-cli-level=DEBUG to any run for live logs
uv run pytest --cov
uv run pytest tests/integration

# Push and create PR
git push origin feat/your-feature-name
gh pr create --fill

# After merge to main, monitor deployment
gh run list --workflow=cd.yml --limit 5
gh run view --log
```

GitHub Actions automatically builds, tests, and deploys to Cloud Run. Check job summary for deployment details.

## Code quality & testing

The pre-commit hooks lint, format, and type-check every commit. Run the unit tests (100% coverage required) and the integration lane before pushing, and the agent evals when agent behavior changes. The smoke lane needs a deployed service: CI runs it after each deploy, and you can run it against a deployed URL yourself ([Smoke tests](references/smoke-tests.md)).

**Standards:**
- **Type Hints:** Strict mypy, modern Python syntax (`|` unions, lowercase generics)
- **Code Style:** Ruff enforced (88-char lines, `Path` objects, security checks)
- **Docstrings:** Google-style format (args, returns, exceptions)
- **Testing:** 100% coverage on production code, exclusions for configuration modules, fixtures in `conftest.py`, test behaviors and errors

### Pre-commit hooks

Pre-commit runs lint, format, type, and spelling checks as a fix-in-place git hook on every `git commit`.

CI runs the same hooks with `uv run pre-commit run --all-files --show-diff-on-failure`. Run `uv run pre-commit run --all-files` to check the whole tree the way CI does, like after changing a hook or pulling in upstream changes. In CI, any hook that would modify a file fails the job and prints the diff it would have applied.

Coverage spans Python (ruff, mypy), Terraform (`terraform fmt`), GitHub Actions workflows (actionlint), shell scripts (shellcheck, plus shebang and executable-bit agreement), the YAML/TOML/JSON config files, and spelling in every text file (codespell). codespell reads `[tool.codespell]` in `pyproject.toml`; add a word to `ignore-words-list` only for a confirmed false positive, with a comment saying why.

Ruff's linter runs before its formatter. `ruff check --fix` can change layout (removing an `else` de-indents a block), and the formatter has to see that result. The fix runs only where `--fix` is passed explicitly; `pyproject.toml` deliberately does not set `fix = true`, so a bare `ruff check` reports instead of rewriting.

`terraform validate` is deliberately not a hook: it needs `terraform init` per root, which is too slow for a commit. CI validates instead.

**Local tooling:** the Terraform hook calls the `terraform` binary that tenv provides (a [prerequisite](getting-started.md#prerequisites)). tenv reads `.terraform-version`, the same pin CI installs, so the hook formats exactly as CI does. After the pin changes, run `tenv terraform install` to fetch the new version. pre-commit builds actionlint itself, using the Go toolchain on `PATH` if there is one and otherwise downloading one into its own cache. The `shellcheck` hook and actionlint's shellcheck pass over workflow `run:` scripts both use the `shellcheck-py` dev dependency: their hooks run through `uv run`, which puts it on `PATH` in the commit hook, in `uv run pre-commit run` and in CI alike. Keep `shellcheck-py` in the dev group: without a shellcheck on `PATH`, actionlint skips that pass without an error.

**One-time setup** (writes `.git/hooks/pre-commit` and `.git/hooks/commit-msg`; the `commit-msg` hook checks each message as a Conventional Commit, the same check CI runs on pull request titles):

```bash
uv run pre-commit install
```

**Manual invocation:**

```bash
uv run pre-commit run --all-files              # All hooks on all tracked files
uv run pre-commit run --files path/to/file     # Scope to specific files
uv run pre-commit run ruff-check               # Run a single hook
```

Hooks are configured in `.pre-commit-config.yaml`. `pre-commit autoupdate` is a no-op for the `language: system` hooks, so update those at their own source:

| Hook | Version comes from | Update with |
|---|---|---|
| ruff, mypy, codespell, shellcheck | `uv.lock` (shellcheck through `shellcheck-py`) | a Dependabot PR, or `uv lock --upgrade` |
| terraform fmt | `.terraform-version`, installed by setup-terraform in CI and by tenv locally (tenv provides the `terraform` on `PATH`) | edit `.terraform-version`, then `tenv terraform install` |
| uv-lock | your installed uv, held inside `required-version` (CI uses its pinned `setup-uv` uv) | [uv version](#uv-version) |
| everything else | the `rev` in `.pre-commit-config.yaml`, a commit SHA with a `# frozen: vX.Y.Z` comment | a Dependabot PR, or `uv run pre-commit autoupdate --freeze` |

### Agent evals

Run the deterministic agent eval gate before merging changes that touch agent behavior (instructions, tools, callbacks, model):

```bash
uv run pytest tests/eval -m "deterministic"     # real model inference, deterministic scoring; needs Vertex creds from .env
uv run pytest tests/eval -m "deterministic" -s  # same, streaming ADK output as each run happens
```

See [Agent evals](references/agent-evals.md) for the full evaluation suite reference.

See [Testing strategy](references/testing.md) and [Code quality](references/code-quality.md) references for detailed patterns, tool usage, and exclusion strategies.

## Connect to deployed resources

Run the local agent against the deployed dev session database (Cloud SQL), memory (Agent Engine) and artifact bucket. Docker Compose starts everything this needs: the app container and an IAP tunnel container that reaches Cloud SQL's private IP through the bastion host, so the app connects to `localhost:5432` as on Cloud Run.

> [!IMPORTANT]
> This path needs a completed [deploy](getting-started.md#deploy), plus `roles/iap.tunnelResourceAccessor` (IAP tunnel) and `compute.instances.start` (Compose starts the stopped bastion) on your Google account. Grant them via `gcloud projects add-iam-policy-binding` or the GCP Console ([Bastion and IAP tunnel: Developer access](references/bastion.md#developer-access)).

1. Open the deploy run's job summary (`gh run view <run-id> --web`). In the deployed-resource block of `.env`, uncomment and fill in `BASTION_INSTANCE`, `BASTION_ZONE`, `SESSION_SERVICE_URI`, `MEMORY_SERVICE_URI` and `ARTIFACT_SERVICE_URI`, plus any variables you added for your own resources. Set `SERVE_WEB_INTERFACE=TRUE` in `.env` too: Compose reads only `.env`, not your shell. [Environment variables: Cloud resources](environment-variables.md#cloud-resources) says where to find each value.
2. Start the stack and leave it running:

    ```bash
    docker compose up --build --watch   # Stop: Ctrl+C or docker compose down
    ```

    Edits under `src/` sync into the container and restart the app; changes to `pyproject.toml` or `uv.lock` rebuild the image.

To go back to local storage, comment the service URIs out again and use `uv run server`. To connect `uv run server` to individual backends without Compose, see [Cloud backend options](references/cloud-backend-options.md). Watch mode, volumes and the tunnel: [Docker Compose workflow](references/docker-compose-workflow.md); image layout: [Dockerfile strategy](references/dockerfile-strategy.md).

## Common tasks

### Dependencies

On the schedule in `.github/dependabot.yml`, Dependabot opens a pull request with minor and patch updates to `uv.lock`, and a separate one for each major update, which also widens the upper bound in `pyproject.toml`. Security fixes skip that schedule and the cooldown: Dependabot opens them when an advisory is published, with all open fixes in one pull request. They still resolve under `exclude-newer` in `pyproject.toml`, so a fix younger than that window opens only once it ages past it. Dependabot runs its own bundled uv and ignores `[tool.uv] required-version` ([dependabot-core#13199](https://github.com/dependabot/dependabot-core/issues/13199)), so once that uv leaves the range, uv refuses to run and every `uv.lock` update fails, security fixes included, until the range moves. `google-adk` stays out of every group, so each ADK bump, version or security, gets its own pull request. OpenTelemetry version updates share one pull request, separate from the other packages, and wait until ADK's cap on the OpenTelemetry SDK allows them. The CI checks don't cover exported telemetry, so after that pull request deploys, confirm that a new trace reaches Cloud Trace ([Agent observability with OpenTelemetry: Viewing telemetry in Google Cloud](observability.md#viewing-telemetry-in-google-cloud)). Lower bounds stay where they are; to raise one, re-run `uv add` with the full new constraint, like `uv add "pydantic>=2.14.2,<3.0.0"` ([CI/CD: Action and hook pinning](references/cicd.md#action-and-hook-pinning)). To add or update by hand:

```bash
# Add runtime dependency
uv add package-name

# Add dev dependency
uv add --group dev package-name

# Update all dependencies
uv lock --upgrade

# Update specific package
uv lock --upgrade-package package-name

# After updating pyproject.toml or uv.lock:
# - Locally: Restart server or Docker Compose (auto-rebuild with watch)
# - CI/CD: Commit both files together (required for --locked to pass)
```

### Python version

`.python-version` names the interpreter. uv reads it locally, and every CI `uv python install` step runs without a version argument so CI reads it too. Four pins can't read the file and must match it: `requires-python`, ruff `target-version` and mypy `python_version` in `pyproject.toml`, and both `FROM python:<version>-slim` stages in the `Dockerfile`. To move versions, update those pins first (`uv python pin` rejects a version outside `requires-python`), run `uv python pin X.Y`, then `uv lock` and commit everything together. `tests/unit/test_pinned_versions.py` fails if any pin drifts, or if a workflow sets its own Python version ([0013: Pin each toolchain version in one source](decisions/0013-pin-each-toolchain-version-in-one-source.md)).

### uv version

uv is pinned in two tiers:

- **Your uv:** `[tool.uv] required-version` in `pyproject.toml` is a range covering one minor series (`>=X.Y,<X.(Y+1)`); uv refuses every project command, `uv run` included, when the running uv falls outside it, so any patch of that minor works locally; the `uv-lock` pre-commit hook runs this uv
- **CI and the image:** the `Dockerfile` uv image tag and the `version:` input on every `setup-uv` step hold one exact version inside that range

`tests/unit/test_pinned_versions.py` fails if the exact pins disagree, if a `setup-uv` step has no `version:` or `require-checksums: true`, or if `required-version` or the `uv_build` range in `[build-system]` stops being the exact pin's minor series.

To move uv:

1. Check the `setup-uv` release pinned in the workflows: its checksum table (`src/download/checksum/known-checksums.json` in the action's repo, at that tag) must list the new uv, or `require-checksums` fails every CI job that installs it; if it doesn't, move `setup-uv` to a release that does; don't pass the action's `checksum:` input instead: it replaces the per-platform table with one string
2. Set the new version in the `Dockerfile` and every `setup-uv` `version:` input
3. On a minor bump, move `required-version` and the `uv_build` range to the new minor series; Dependabot ignores `uv-build`, so nothing else moves it
4. Run `uv run pytest tests/unit/test_pinned_versions.py`, then the full suite

When your installed uv is outside the range and you don't want to change it, run a pinned uv ad hoc: `uvx uv@X.Y.Z <command>` uses the pin without touching your install.

### Custom GCP services or IAM roles

Need a new GCP API or WIF IAM role for your feature? Add it to the designated main module extension points, with no bootstrap re-run or admin required.

- **`terraform/main/services.tf`:** add to the `services` set to enable a GCP API
- **`terraform/main/iam.tf`:** add to the `wif_additional_roles` set to grant the GitHub Actions WIF principal a new role

Add the roles or services AND the resources that use them in the same PR. The `time_sleep` resources handle propagation within the apply; declare `depends_on` on the correct sleep instance(s) for any resource that requires a newly-enabled service or role.

See [Extending the main module](references/bootstrap.md#extending-the-main-module) for the full pattern, code examples, and rationale.

### Model call timeout

`ROOT_AGENT_MODEL_TIMEOUT_MS` in `agent.py` caps each model call the agent makes, in evals and in the deployed service. A call that exceeds it raises `TimeoutError` and is not retried. The limit covers the whole call, including a streamed reply, not just the time to the first token. Size it to your agent's longest legitimate model response, not its whole turn: a long-running workload may also need a longer Cloud Run [request timeout](https://docs.cloud.google.com/run/docs/configuring/request-timeout), or a background task or queue instead of a synchronous request. The value travels in the agent's `generate_content_config` (ADK [LLM agent configuration](https://adk.dev/agents/llm-agents/#fine-tune-ai-model-operation)) as `google-genai`'s [`HttpOptions.timeout`](https://googleapis.github.io/python-genai/genai.html#genai.types.HttpOptions.timeout), in milliseconds; retries are [`HttpRetryOptions`](https://googleapis.github.io/python-genai/genai.html#genai.types.HttpRetryOptions) on the same object.

### Knowledge base

The agent's `search_knowledge_base` tool searches the Markdown handbook in `src/<package>/knowledge_base/`. Each `##` section becomes one searchable chunk, so put every fact under a `##` heading; text before a document's first `##` is dropped. The corpus vectors live in the committed `index.json`, with its fingerprint in `index.meta.json`, so searching embeds only the query.

After you edit the corpus, rebuild the index and commit both files with the change:

```bash
uv run build-index
```

The command embeds every section with Vertex AI, so it needs the same `.env` and Application Default Credentials as `uv run server`. A failed build leaves the committed files untouched. The unit lane fails while the index is out of step with the corpus, the embedding model or the vector size, and the failure names this command.

- **Replace the corpus:** delete the shipped documents, add your own, update the tool's docstring in `tools.py` and the search instruction in `prompt.py`, rebuild, rewrite the knowledge base eval cases in `tests/eval/data/`, and change `SEARCH_PROMPT` in `tests/smoke/test_smoke.py` to a question your corpus answers
- **Change the embedding model or size:** edit `EMBEDDING_MODEL` or `EMBEDDING_DIMENSIONS` in `retrieval.py`, then rebuild; a larger vector size grows the committed index toward the `check-added-large-files` hook's limit
- **Move to a managed search service:** the tool returns the same result shape as ADK's `DiscoveryEngineSearchTool` (`status`, then `results` with `title`, `url` and `content`), so a corpus too large to commit can move to Vertex AI Search without changing the prompt or the eval cases. Why the template ships its own index: [ADR 0025](decisions/0025-retrieve-from-an-in-repo-index-with-langchain.md)

### Test deployed service

Proxy Cloud Run service to test locally:

```bash
# Service name format: ${agent_name}-${environment}
gcloud run services proxy <service-name> \
  --project <project-id> \
  --region <region> \
  --port 8000

# Test
curl http://localhost:8000/health

# With web UI (if SERVE_WEB_INTERFACE=TRUE)
open http://localhost:8000

# Stop proxy: Ctrl+C
```

See [Cloud Run proxy documentation](https://cloud.google.com/run/docs/authenticating/developers#proxy).

### Observability

**Server Logs:**
- Print to stdout (via LoggingPlugin callbacks)
- Basic request/response logging for immediate feedback

**OpenTelemetry Traces and Logs:**
- Detailed traces → Cloud Trace
- Application logs and GenAI events → Cloud Logging, correlated with traces
- ADK metrics → Cloud Monitoring on Cloud Run (locally with `cloud.region` set)

See [Observability](observability.md) for querying, filtering, and trace analysis.

## Project structure

```
your-agent-name/
  src/your_agent_name/
    agent.py              # ADK App and LlmAgent configuration
    callbacks.py          # Agent lifecycle callbacks (logging, safety, tool augmentation)
    prompt.py             # Agent instructions (InstructionProvider pattern)
    retrieval.py          # Knowledge base index: build, fingerprint, load
    knowledge_base/       # Handbook corpus plus its committed search index
    config.py             # Typed env-var validation (Pydantic ServerEnv)
    telemetry.py          # OpenTelemetry initialization
    server.py             # FastAPI composition root (services, DI, routing)
    tools.py              # Custom FunctionTools for agent use
  tests/                  # Test suite (unit/integration/smoke/eval lanes)
    unit/conftest.py      # Unit-lane fixtures, mocks, and test env setup
    unit/test_*.py        # Default lane; modules mirror source structure
  terraform/              # Infrastructure as code
    bootstrap/{env}       # One-time CI/CD setup per environment
    main/                 # Agent cloud resource deployment
  docs/                   # Documentation
  .env.example            # Environment template
  pyproject.toml          # Project configuration
  compose.yml             # Local agent against deployed resources
  Dockerfile              # Container image
  AGENTS.md               # AI coding agent instructions (plus tests/, terraform/, .github/workflows/)
  README.md               # Main documentation
```

> [!NOTE]
> Claude Code skips `AGENTS.md` when a `CLAUDE.md`, `.claude/CLAUDE.md`, or `CLAUDE.local.md` sits in your working directory or above it, and on older versions. See [When AGENTS.md support is unavailable](https://code.claude.com/docs/en/memory#when-agents-md-support-is-unavailable) for the version floor and the setting that keeps a personal `CLAUDE.local.md` alongside it.

← [Back to Documentation](README.md)
