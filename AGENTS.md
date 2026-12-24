# AGENTS.md

Guidance for AI agents. **CRITICAL: Update this file when establishing project patterns.**

## How to maintain this file

**Pointer over enumeration.** Reference the source of truth instead of duplicating its contents. Lists of files, env vars, resources, workflows, dependencies, etc. go stale when implementations change but the concept does not. Stale lists waste tokens in every future session and mislead readers. Pointers stay valid as long as the source exists.

- ✅ "Required env vars: see `ServerEnv` in `config.py` and `docs/environment-variables.md`"
- ❌ "Required: GOOGLE_CLOUD_PROJECT, GOOGLE_CLOUD_LOCATION, AGENT_NAME, ..."
- ✅ "GCP APIs added in `terraform/main/services.tf`"
- ❌ "Enabled APIs: cloudsql, run, iam, ..."

**Enumerate only when:** the list itself IS the concept (like a security posture's guarantees), discoverability would be hard, or items are load-bearing rules every session must know without reading more files. Default to *concept + location*, not *contents*.

**Template internals vs. consumer extensions.** This is a base template from which downstream projects create new repositories. Mark sections describing template internals so consumers understand they carry higher upstream-sync cost if customized. Consumers may still modify anything, but expect merge complexity. Intended extension surfaces belong in **Consumer extension points** below.

**Root vs. directory files.** A rule that only matters while editing files in one directory goes in that directory's `AGENTS.md`; a rule a session can break without opening a file there (running a command, creating a file, changing another directory) stays here. Add new directory files to the table below.

**Decisions go in ADRs.** One line per fact here; the reasoning behind a decision goes in an ADR (`docs/decisions/README.md`).

## Directory instructions

Read the matching file before working in its directory. Claude Code also loads it on demand when a session reads a file there with the `Read` tool.

| File | Covers | Ownership |
|---|---|---|
| `.github/AGENTS.md` | Workflow patterns and header rule, orchestration, path filters, stage-success gate, required checks, pins, actionlint | Template Internals |
| `docs/AGENTS.md` | Doc structure, where content lives, writing style, Markdown, alerts | Template Internals |
| `src/AGENTS.md` | Module layout, typing, comments and docstrings, lint and coverage exclusions, monkey-patching, mypy imports, asyncpg binds | Consumer-owned |
| `scripts/AGENTS.md` | Shell scripts shared by CI, hooks and people: writing and testing rules | Template Internals |
| `terraform/AGENTS.md` | Pre-bootstrap, bootstrap roots, main module, Cloud Run env vars, Cloud Run probes | Template Internals (except `services.tf`/`iam.tf`/`env.tf`/`monitoring.tf` locals) |
| `tests/AGENTS.md` | Lanes, eval gate, smoke lane, conftests, fixtures, mocks, organization | Consumer-owned; eval-gate internals marked |

## Critical

- **Never commit to main** (branch protection enforced); workflow: feature branch → PR → merge
- **Never bump the version or edit released `CHANGELOG.md` entries by hand while the release App is set up:** release-please owns the version in `pyproject.toml`, `uv.lock` and `.release-please-manifest.json` and every new changelog entry; without the App, follow `docs/releasing.md` Release without the App
- **Commit and PR titles are release input:** the squash title becomes the changelog entry and picks the bump; the required `title` check and the `commit-msg` hook (`scripts/check-pr-title.sh`) enforce Conventional Commits; type → section map in `release-please-config.json`; unmapped types (`build`, `docs`, `chore`, ...) get no entry; retitle a dependency bump that changes what ships to `fix(deps)` at merge; **breaking = changes a surface in `docs/public-contract.md` Covered** (remove, rename or change meaning): mark it `!` plus a `BREAKING CHANGE:` footer with the migration steps, under a visible type; agent code (`agent.py`, `tools.py`, `callbacks.py`, `prompt.py`, `plugins.py`, shipped eval cases) is illustrative and never breaking; an additive change to a covered surface is a `feat`; new covered surface → add it to the contract in the same PR
- **`tests/eval/**` changes run the paid judge eval on merge**, comment edits included (`eval` filter in `cd.yml`'s `changes` job): keep them out of `docs:` and sweep PRs; bundle them with the next eval change
- **Never lose `terraform/bootstrap/pre/terraform.tfstate`** (pre-bootstrap is local state only)

## Template initialization (one-time)

Base template repo. Run `uv run init_template.py --dry-run` (preview) or `uv run init_template.py` (apply). Script docstring contains complete usage/cleanup instructions. After use, delete `init_template.py`, `./.log/init_template_*.md`, README Bootstrap step 0, and this Template Initialization section.

## Commands

```bash
# Local
uv run pre-commit install                   # First setup (uv run syncs the environment)
uv run server                               # API at 127.0.0.1:8000, local .adk/ storage
uv run build-index                          # Rebuild the knowledge base index after a corpus edit (Vertex AI creds)
LOG_LEVEL=DEBUG uv run server               # Debug mode
docker compose up --build --watch           # Against deployed resources (bastion tunnel)

# Tests
uv run pytest --cov --cov-report=term-missing  # Unit lane + 100% coverage required
uv run pytest tests/unit/test_x.py::TestY::test_z  # One test
uv run pytest tests/integration             # Postgres lane (needs Docker)
uv run pytest tests/eval -m "deterministic" # Deterministic agent eval gate (real LLM, Vertex AI creds)

# Checks on demand (the hooks run on commit)
uv run pre-commit run --all-files           # Every file hook, as CI runs them

# Dependencies
uv add pkg                                  # Runtime
uv add --group dev pkg                      # Dev
uv lock --upgrade                           # Update all

# Terraform (dev-only mode) - configure terraform.tfvars files first for pre and bootstrap
terraform -chdir=terraform/bootstrap/pre init && terraform -chdir=terraform/bootstrap/pre apply  # One-time state buckets (all envs)
terraform -chdir=terraform/bootstrap/dev init \           # One-time CI/CD setup — see backend.tf comment for full -backend-config command
  -backend-config="bucket=$(terraform -chdir=terraform/bootstrap/pre output -json terraform_state_buckets | jq -r '.dev')"
terraform -chdir=terraform/bootstrap/dev apply
terraform -chdir=terraform/main init/plan/apply           # Deploy (TF_VAR_environment=dev)
```

- The hooks run the file checks on each commit in the order `.pre-commit-config.yaml` sets; no hook runs the tests, so run `uv run pytest --cov` and the integration lane before pushing
- Run the eval lane too when agent behavior changes; smoke needs a deployed URL
- **`uv run server`:** local dev path, first run in `docs/getting-started.md` (before bootstrap); URIs unset → ADK `.adk/` storage (persistent sessions/artifacts, in-process memory)
- **Compose:** uses deployed resources (app + IAP tunnel → Cloud SQL at `localhost:5432`): `docs/development.md` Connect to deployed resources
- **Test deployed service:** `gcloud run services proxy <agent_name>-<environment> --project <project> --region <region> --port 8000`
- After `uv add <pkg>`, check that `uv export --no-dev --locked` lists every package the new code path imports, and `uv add` any it lacks: a library can import a package it doesn't declare, and the dev group can hide the gap from every test

## Architecture

**ADK App** (`agent.py`): `App` composes `LlmAgent` (LLM wrapper with instructions, subagent options, custom tools, callbacks) and the plugins from `build_plugins()` (`plugins.py`): `GlobalInstructionPlugin` (dynamic instruction generation via InstructionProvider), then `LoggingPlugin` (stdout lifecycle trace, only off Cloud Run, since it prints user content outside the capture settings). Exact model wiring in `agent.py`, plugin list in `plugins.py`.

**Package exports** (`__init__.py`): PEP 562 `__getattr__` lazy-loads `agent`, so ADK's loader puts `.env` into `os.environ` before `agent.py` runs module-level code.

**Module roles:** `agent.py` (composition), `tools.py` / `callbacks.py` / `prompt.py` / `plugins.py` (consumer extension points: see Consumer extension points), `server.py` (FastAPI + ADK via `get_fast_api_app()`), `config.py` (pydantic-settings `ServerEnv`, type-safe fail-fast), `telemetry.py` (OpenTelemetry init).

**Memory:** Read via the `load_memory` function tool (LLM queries on-demand; ADK auto-appends a usage instruction when the tool is registered). Write via the `add_session_to_memory` after-agent callback.

**Session Service:** Cloud SQL Postgres (private IP) via ADK `DatabaseSessionService`; `get_fast_api_app()` routes `postgresql://` URIs automatically (no application code). Auth Proxy sidecar, IAM auth, no passwords. Scaling (tier first, then pooling), retention sweep, posture: `docs/references/cloud-sql.md`, `docs/references/security-posture.md`.

**Networking:** private IP via Private Services Access, Cloud Run on direct VPC egress, COS bastion for IAP-tunnel developer access. Resources and bastion detail: `docs/references/deployment.md` Main module, `docs/references/security-posture.md`.

**Docker:** multi-stage, uv pinned, non-root. Layering and cache strategy: `docs/references/dockerfile-strategy.md`.

**Planning:** `openspec/` holds living specs in `specs/` and planned changes in `changes/`; `.agents/skills/` holds the repo's skills (OpenSpec's and the template's), each linked into `.claude/skills/` for Claude Code by a committed relative symlink.

**Observability:** `configure_telemetry()` (`telemetry.py`) must run **before** `get_fast_api_app()`: it owns all providers, and a monkey-patch of ADK's `api_server._setup_telemetry` only attaches the web UI processors. Google Cloud only: every signal goes to the Telemetry API over OTLP gRPC with scoped ADC, endpoint passed explicitly (`OTEL_EXPORTER_OTLP_*` endpoints ignored); other backends replace `telemetry.py`. Resource from the GCP detector plus `OTEL_RESOURCE_ATTRIBUTES`; on Cloud Run the `cloud_run_revision` log labels map from detected `faas.*`/`cloud.region` (plus `K_CONFIGURATION`, which the detector does not expose). Metrics only when the resource has `cloud.region`. `OTEL_SDK_DISABLED` is left to the SDK. **Sampler must record under an unsampled remote parent** (`build_sampler()`): ADK continues Cloud Run's `traceparent` (sampled at most 0.1 req/s per instance), so the SDK default records only turns that land on a sampled request; `OTEL_TRACES_SAMPLER` replaces it. Never put `gcp.resource_type` on the meter resource (Telemetry API drops the metrics). Only `server.py` configures telemetry; `adk web`/`api_server`/`run` don't. Design, precedence, metrics routing: `docs/references/opentelemetry-architecture.md`.

## Consumer extension points

Entry-point map for "I want to add X". Each row points to the file where the change should land.

> [!NOTE]
> Python file references use basenames only: the single package under `src/` makes them unambiguous (`Glob src/*/<basename>`), and consumers never rename paths here after `init_template.py`.

**Replace the example agent** (illustrative, not in the public contract: changes here never break consumers):

| To... | Edit | Notes |
|---|---|---|
| Add a custom tool | define `func` in `tools.py` + register in `agent.py` | `root_agent = LlmAgent(..., tools=[..., FunctionTool(func)])` |
| Add a plugin | `build_plugins()` in `plugins.py` | Returns the App's full plugin list; `agent.py` passes it as `App.plugins`. **Order matters**: ADK runs plugins in list order and a non-`None` return skips later plugins and the agent's callbacks. Cloud Run detection reads `K_CONFIGURATION` directly, never `ServerEnv` (`agent.py` stays settings-free for ADK's loader). The function is illustrative; the content strategy it implements (no user content on Cloud Run stdout) is contract |
| Add a callback | `callbacks.py` | ADK callbacks return `None` to observe, or a modified value to mutate/short-circuit; choose per intent |
| Customize agent instructions | `prompt.py` | InstructionProvider (signature and test pattern: `tests/AGENTS.md` ADK mocks and patterns). **Keep per-turn-volatile values (time, request IDs) out of it**: the string is the cached prefix, so volatility busts prompt caching every turn; expose time via a tool (`get_current_time`) |
| Change the model call timeout | `ROOT_AGENT_MODEL_TIMEOUT_MS` in `agent.py`; judge criteria's `judge_model_config.http_options.timeout` in every judge config in `tests/eval/data/` | Per-call cap (ms) in evals AND the deployed service; an agent call that times out is never retried, a judge call is. Size it per `docs/development.md` Model call timeout, not a template default; eval retries: `docs/references/agent-evals.md` Timeouts and retries |
| Change the knowledge base | Markdown in `knowledge_base/`, then `uv run build-index` | Commit the rebuilt `index.json` and `index.meta.json` with the corpus edit (the unit lane fails on a stale index); embedding model and size are constants in `retrieval.py`. Replacing the corpus also means the tool docstring, the prompt and the knowledge base eval cases: `docs/development.md` Knowledge base |
| Swap the LLM | `ROOT_AGENT_MODEL` in `agent.py` | A model string covers Gemini/Claude/Vertex-hosted; other connectors need the matching ADK extra and a connector instance ([ADK models](https://adk.dev/agents/models/)) |

**Contract surfaces** (covered by `docs/public-contract.md`: a change that removes, renames or changes the meaning of one is breaking):

| To... | Edit | Notes |
|---|---|---|
| Add an agent eval case | `tests/eval/data/*.evalset.json` | Mark the test `deterministic` (PR gate) or `judge` (merge gate); each gate test in `tests/eval/test_agent_eval.py` names its eval set and config. Criteria apply to a whole set, so a case needing different criteria gets its own set and config; user-sim files have no gate. Validate non-flaky: run `uv run pytest tests/eval -m "deterministic"` ≥3 times. Authoring and commands: `docs/references/agent-evals.md` |
| Add an env var | field on `ServerEnv` in `config.py` (name = env var lowercased) + `docs/environment-variables.md` | Documentation is mandatory: see Environment below |
| Enable a GCP API | `terraform/main/services.tf` | `google_project_service`; downstream resources `depends_on = [time_sleep.service_enablement_propagation["api.googleapis.com"]]` |
| Grant a WIF role | `terraform/main/iam.tf` | `google_project_iam_member`; downstream resources `depends_on = [time_sleep.wif_iam_propagation["roles/example"]]` |
| Tune or activate alerts | `alert_thresholds` / `alert_notification_channels` in `terraform/main/monitoring.tf` | Dry-run by default (no channel). Conditions read native Cloud Run metrics only, each mirroring a Metrics-tab chart: `docs/observability.md` Alerting |
| Override runtime config | `run_app_env_config` in `terraform/main/env.tf` | Cloud Run env vars per environment; merge and validation rules: `terraform/AGENTS.md` Main module |
| Add a CI lane for a subproject | new `.github/workflows/ci-<name>.yml` (copy `ci.yml`) | Unique top-level `name:` and a unique status job name (like `status-<name>`, since checks match by job name), scoped filters, that job name in `.github/rulesets/main.json` required checks: `docs/references/cicd.md` Subproject builds |
| Add a subproject Docker image to the deploy pipeline | new `build-<name>` job in `cd.yml` calling `docker-build.yml` with `image_name`/`context`; mirror the promote/resolve calls and pass the digest to `terraform-plan-apply.yml` as a new `TF_VAR_*` | Add the context path to the `changes` job's `deploy` filter or the job never fires. `.dockerignore` is read from the context root, so add `<context>/.dockerignore` if needed. Pattern and registry constraint: `docs/references/cicd.md` Subproject builds |

**Template internals** (higher upstream-sync cost if customized; consumers may still modify, but expect merge complexity on future upstream syncs):
- `terraform/bootstrap/`: bootstrap roots and shared modules
- `.github/workflows/`: CI/CD orchestration
- `terraform/main/` files other than `services.tf`, `iam.tf`, `env.tf` and the `monitoring.tf` locals

## Testing

Test-writing rules (lanes, eval gate, fixtures, mocks, organization): `tests/AGENTS.md`. These apply before you open a test file:

| Lane | Needs | Deterministic | Local command |
|---|---|---|---|
| `tests/unit` | in-process (mocks at boundaries), or a repo script run against fakes on `PATH` | yes | `uv run pytest` (default) |
| `tests/integration` | real external resource (Postgres) | yes | `uv run pytest tests/integration` |
| `tests/smoke` | live deployed URL | yes | `uv run pytest tests/smoke` |
| `tests/eval` | real LLM + Vertex AI creds (costs money) | `deterministic` yes; `judge` no | `uv run pytest tests/eval -m "deterministic"` |

- **Every `src/` change ships its tests**
- **Eval lane is not runnable as a sandboxed action** (Vertex egress + ADC read): run it in CI or your own terminal, never by widening the sandbox

## Environment

**CRITICAL:** Any new env var introduced to the codebase MUST be documented in `docs/environment-variables.md`. No exceptions. Include purpose, default, where to set, and required/optional. `ServerEnv` in `config.py` is the typed source of truth; `docs/environment-variables.md` is the canonical reference.

**Settings shape:** `ServerEnv(BaseSettings)` (`config.py`), field name = env var lowercased (no aliases), no `env_file`. `initialize_environment()` runs `load_dotenv(find_dotenv(usecwd=True))` (working directory, override off) as the single `.env` mechanism, so **the shell wins** and every `os.environ` reader sees `.env` (`docs/environment-variables.md` Precedence). Code outside the models takes settings as arguments, never `os.getenv`. Tests: `isolated_environ` (no-op `load_dotenv`), `create_dotenv` for `.env` cases (real lookup from a patched working directory).

## Workflow

- **Deployment modes:** dev-only (default, `production_mode: false` in `cd.yml`'s config job) deploys to dev on merge. Production mode (`production_mode: true`) deploys dev+stage on merge, prod on an admin-pushed `prod-vX.Y.Z` promotion tag (on the commit a `vX.Y.Z` release tag marks; `v*` alone deploys nothing) with approval gate: `docs/infrastructure.md`
- **Template Internals:** orchestration, the stage-success gate, required checks and workflow patterns: `.github/AGENTS.md`. Terraform bootstrap and main module: `terraform/AGENTS.md`
- **Pre-commit:** hooks live in `.pre-commit-config.yaml`; **`terraform validate` is deliberately NOT a hook** (per-root init; CI validates); version sources per hook (`autoupdate` is a no-op for `language: system`) and tenv: `docs/development.md` Pre-commit hooks
- **Pins:** a version pinned in two places follows `CONTRIBUTING.md` Versions (parity cases in `tests/unit/test_pinned_versions.py`)
- **Terraform version:** `.terraform-version` (exact `X.Y.Z`) is the single pin for tenv and every CI `setup-terraform` step; `TestTerraformVersionPin` fails on a hard-coded `terraform_version`; **NEVER set a Terraform version literal in a workflow**; `required_version` in each root stays a range
- **Python version:** `.python-version` is the source; `TestPythonVersionParity` asserts every other pin; **NEVER set a Python version in a workflow** (`uv python install X`, setup-uv `python-version:`, `UV_PYTHON`, `--python`); one interpreter, no CI matrix; pins and bump procedure: `docs/development.md` Python version
- **uv version:** `[tool.uv] required-version` is a RANGE (the exact pin's minor series; `==` blocks every uv command for anyone whose uv moved); the Dockerfile uv image and every `setup-uv` `version:` hold one exact version; `uv_build` in `[build-system]` moves with it (same minor series, ignored by Dependabot); every `setup-uv` sets `require-checksums: true`; `TestUvVersionPins` asserts all of it; the `uv-lock` hook is `language: system` (the developer's uv, CI's setup-uv uv), so it carries no pin; **pick a uv the pinned `setup-uv` lists in its checksum table**, never pass `checksum:`; bump procedure: `docs/development.md` uv version
- **OpenSpec:** plan changes that need it with OpenSpec; a change that alters specified behavior needs an OpenSpec change (`docs/spec-driven-changes.md` When to use it)
- **ADRs:** write a new one in the same pull request as the decision it records; an accepted ADR changes only its status and dated `## Updates` entries (`docs/decisions/README.md` How to record decisions)
- **Docs ship in the same PR as the change.** Writing rules, and where content lives (workflow header comment, directory `AGENTS.md` or guide): `docs/AGENTS.md`
- **README.md:** ~200 lines max, quick start only, points to `docs/`
