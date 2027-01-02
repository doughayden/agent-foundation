# Environment variables

Complete configuration reference. Single source of truth.

See `.env.example` in the repository root for template configuration with inline comments.

> [!NOTE]
> A variable set in the environment (your shell, a command prefix like `LOG_LEVEL=DEBUG uv run server`, or the platform) always wins over the same key in `.env`. `.env` only fills in variables that are unset. See [Precedence](#precedence).

## Quick reference

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| **[GOOGLE_GENAI_USE_ENTERPRISE](#google-cloud-vertex-ai)** | ✅ | - | Enable Vertex AI authentication |
| **[GOOGLE_CLOUD_PROJECT](#google-cloud-vertex-ai)** | ✅ | - | GCP project ID |
| **[GOOGLE_CLOUD_LOCATION](#google-cloud-vertex-ai)** | ✅ | - | Vertex AI model endpoint location |
| **[AGENT_NAME](#agent-identification)** | ✅ | - | Unique agent identifier |
| **[OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT](#opentelemetry)** | ✅ | - | GenAI message content capture mode |
| **[BASTION_INSTANCE](#cloud-resources)** | Optional | - | Bastion host name for IAP tunnel (docker-compose) |
| **[BASTION_ZONE](#cloud-resources)** | Optional | - | Bastion host zone for IAP tunnel (docker-compose) |
| **[SESSION_SERVICE_URI](#cloud-resources)** | Optional | local SQLite | Session persistence |
| **[MEMORY_SERVICE_URI](#cloud-resources)** | Optional | in-memory | Memory persistence |
| **[ARTIFACT_SERVICE_URI](#cloud-resources)** | Optional | local files | Artifact storage |
| [LOG_LEVEL](#logging) | Optional | `INFO` | Logging verbosity |
| [OTEL_RESOURCE_ATTRIBUTES](#opentelemetry-export) | Optional | unset | Override or add resource attributes |
| [OTEL_TRACES_SAMPLER](#opentelemetry-export) | Optional | unset | Replace the template's trace sampler |
| [ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS](#opentelemetry) | Optional | `true` (deployed: `false` with `NO_CONTENT`) | ADK's live streaming content attribute |
| [SERVE_WEB_INTERFACE](#agent-features) | Optional | `FALSE` | Enable ADK web UI |
| [RELOAD_AGENTS](#agent-features) | Optional | `FALSE` | Hot-reload on file changes |
| [ALLOW_ORIGINS](#cors) | Optional | `["http://127.0.0.1:8000", "http://localhost:8000"]` | CORS allowed origins |
| [AGENT_DIR](#advanced) | Optional | Auto-detected | Override agent directory |
| [HOST](#advanced) | Optional | `127.0.0.1` | Server bind address |
| [PORT](#advanced) | Optional | `8000` | Server listening port |
| [ADK_EXPERIMENTAL_TELEMETRY](#advanced) | Optional | `FALSE` (template sets `TRUE`) | ADK's experimental metrics and span data |
| [ADK_SUPPRESS_EXPERIMENTAL_FEATURE_WARNINGS](#advanced) | Optional | `FALSE` | Suppress ADK warnings |

**Cloud Run auto-set:** [K_CONFIGURATION](#cloud-run-auto-set-read-only)

**CI/CD only:** [TF_VAR_*](#terraform-inputs-tf_var_) variables and [repository secrets](#repository-secrets) (GitHub Actions)

**Test lanes:** [test lane inputs](#test-lane-inputs) (set by CI, or as a prefix on a local test command)

---

## Required

These must be set for the agent to function.

### Google Cloud Vertex AI

**GOOGLE_GENAI_USE_ENTERPRISE**
- **Value:** `TRUE`
- **Purpose:** Enables Vertex AI authentication for Gemini models
- **Where:** Set locally in `.env`, auto-configured in Cloud Run
- **Note:** Replaces `GOOGLE_GENAI_USE_VERTEXAI`, deprecated in ADK 2.4.0; the old name still resolves, but every request that reads it emits a `DeprecationWarning`
- **Migration:** Update an existing local `.env` to silence the warning; when both are set, `GOOGLE_GENAI_USE_ENTERPRISE` wins

**GOOGLE_CLOUD_PROJECT**
- **Value:** Your GCP project ID (like `your-project-id`)
- **Purpose:** Identifies the Google Cloud project for Vertex AI and other GCP services
- **Where:** Set locally in `.env`, configured via Terraform for Cloud Run

**GOOGLE_CLOUD_LOCATION**
- **Value:** Vertex AI model endpoint location (like `global` or `us-central1`)
- **Purpose:** Routes Vertex AI model calls only; does not set the deployment region; infrastructure placement is controlled separately by the `region` Terraform variable (`REGION` GitHub Environment Variable)
- **Where:** Set locally in `.env`, configured via Terraform for Cloud Run (`TF_VAR_google_cloud_location`)

### Agent identification

**AGENT_NAME**
- **Value:** Unique identifier (like `your-agent`)
- **Purpose:** Identifies cloud resources, logs, and traces
- **Where:** Set locally in `.env`, set before bootstrap (used for Terraform resource naming)
- **Note:** Used as base name for Terraform resources (`{agent_name}-{environment}`)

### OpenTelemetry

**OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT**
- **Options** (exact, uppercase; `ServerEnv` rejects anything else, including `TRUE` and `FALSE`):
    - `NO_CONTENT` - No message content (pair with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` to keep live streaming content out too)
    - `EVENT_ONLY` - Put prompts and responses on `gen_ai.client.inference.operation.details` log records (GenAI events), shown in Cloud Trace's Input/Output view
    - `SPAN_ONLY` - Put them on span attributes: `gen_ai.input.messages` and `gen_ai.output.messages` on model calls, `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result` on tool calls
    - `SPAN_AND_EVENT` - Both
- **Purpose:** Controls whether and where ADK records GenAI message content, including tool arguments and results; live streaming content follows `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` instead
- **Where:** Set locally in `.env`; per environment in `terraform/main/env.tf` for Cloud Run ([Deployed values](#deployed-values-cloud-run)); required in every environment there, and the plan rejects any other value
- **Reference:** [Message content capture](observability.md#message-content-capture) (recommended values and why) and OpenTelemetry's [GenAI utilities](https://github.com/open-telemetry/opentelemetry-python-genai/tree/main/util/opentelemetry-util-genai)
- **Security:** For sensitive data, set `NO_CONTENT` and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`

**ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS**
- **Default:** `true` when unset (ADK's default, independent of the capture mode); the Cloud Run service sets `false` whenever its capture mode is `NO_CONTENT`
- **Purpose:** Read by ADK, not `ServerEnv`; under ADK's default telemetry schema it only controls live streaming (`/run_live`): the content sent to the model, on the `gcp.vertex.agent.data` span attribute
- **Legacy schema:** Also controls content on ADK's deprecated legacy schema (`ADK_TELEMETRY_SCHEMA_VERSION_OPT_IN=otel_semconv_1_36`); `false` leaves both empty
- **Where:** `.env` locally; derived from the environment's capture mode in `terraform/main/main.tf` on Cloud Run (an entry in `terraform/main/env.tf` overrides it)
- **Reference:** [Message content capture](observability.md#message-content-capture)

---

## Cloud resources

Deployed persistence for sessions, memory, and artifacts. Set locally to run against deployed resources: all of them for Docker Compose ([Development: Connect to deployed resources](development.md#connect-to-deployed-resources)), or individual URIs for `uv run server` ([Cloud backend options](references/cloud-backend-options.md)). `uv run server` and Compose read the same `.env`. Terraform sets the service URIs on Cloud Run; the bastion values are local only. Unset, ADK stores sessions and artifacts locally under `src/<package>/.adk/` and keeps memory in-process.

**BASTION_INSTANCE**
- **Value:** Bastion VM instance name (like `my-agent-dev-bastion`)
- **Purpose:** IAP tunnel target for docker-compose Cloud SQL connectivity
- **Where:** Set locally in `.env` for docker-compose (the IAP tunnel container uses this)
- **How to get:** GitHub Actions job summary or `terraform output bastion_instance`
- **Note:** Only used by docker-compose, not by the application; Cloud Run connects to Cloud SQL via direct VPC egress

**BASTION_ZONE**
- **Value:** GCE zone (like `us-central1-b`)
- **Purpose:** Zone of the bastion host for IAP tunnel
- **Where:** Set locally in `.env` for docker-compose
- **How to get:** GitHub Actions job summary or `terraform output bastion_zone`
- **Note:** Only used by docker-compose

**SESSION_SERVICE_URI**
- **Value:** Service-specific URI with protocol prefix (like `postgresql+asyncpg://sa-name@project.iam:@localhost:5432/agent_sessions`)
- **Purpose:** Session persistence (production-consistent behavior)
- **Where:** Set locally in `.env` for Docker Compose, auto-configured in Cloud Run
- **How to get:** GitHub Actions job summary (`gh run view <run-id>`) or `terraform output session_service_uri`
- **Note:** Database Session Service connects through Cloud SQL Auth Proxy on localhost; IAM database auth, no password needed
- **Unset:** SQLite under `src/<package>/.adk/`, kept across restarts

**MEMORY_SERVICE_URI**
- **Value:** Service-specific URI with protocol prefix (like `agentengine://projects/123/locations/us-central1/reasoningEngines/456`)
- **Purpose:** Memory persistence (production-consistent behavior)
- **Where:** Set locally in `.env` for Docker Compose, auto-configured in Cloud Run
- **How to get:** GitHub Actions job summary (`gh run view <run-id>`) or `terraform output memory_service_uri`
- **Note:** Unset: in-memory, reset on restart

**ARTIFACT_SERVICE_URI**
- **Value:** GCS bucket URI (like `gs://your-artifact-bucket`)
- **Purpose:** Artifact storage persistence (production-consistent behavior)
- **Where:** Set locally in `.env` for Docker Compose, auto-configured in Cloud Run
- **How to get:** GitHub Actions job summary (`gh run view <run-id>`) or GCP Console (Cloud Storage → Buckets)
- **Note:** Unset: files under `src/<package>/.adk/artifacts/`

---

## Runtime configuration (optional)

### Logging

**LOG_LEVEL**
- **Options:** `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`
- **Default:** `INFO`
- **Purpose:** Controls logging verbosity
- **Where:** Set locally via `.env` or command line; per environment in `terraform/main/env.tf` for Cloud Run
- **Usage:**
    ```bash
    LOG_LEVEL=DEBUG uv run server
    ```

### OpenTelemetry export

Every signal exports to the Google Cloud Telemetry API with Application Default Credentials. `telemetry.py` passes the endpoint to every exporter explicitly, so the SDK's `OTEL_EXPORTER_OTLP_*` endpoint variables have no effect. On Cloud Run, metrics go to Google automatically; locally they go only when you add `cloud.region=<region>` to `OTEL_RESOURCE_ATTRIBUTES`. The OpenTelemetry SDK reads these variables itself, from `.env` or the shell.

> [!NOTE]
> Only `uv run server` and the container entry point run the template's telemetry setup. `adk web`, `adk api_server` and `adk run` use ADK's own telemetry setup instead.

**OTEL_RESOURCE_ATTRIBUTES**
- **Default:** unset (no `service.namespace`)
- **Purpose:** Override or add resource attributes on every signal; a key set here wins over the template's value (like `service.name`); set `service.namespace` to a unique value, like your name, so teammates can filter to your local experiments
- **Where:** `.env` or the shell; Terraform sets `service.namespace=<environment>` on the Cloud Run service, and an entry in `terraform/main/env.tf` replaces that value ([Deployed values](#deployed-values-cloud-run))
- **Format:** comma-separated `key=value` pairs, like `OTEL_RESOURCE_ATTRIBUTES=service.name=my-agent,service.namespace=alice-local`
- **Metrics locally:** add `cloud.region=<region>` (like `cloud.region=us-central1`) to send metrics to Google from your machine; without a region, metrics are off
- **Note:** The SDK also honors the standard `OTEL_SERVICE_NAME`, which wins over `service.name` in `OTEL_RESOURCE_ATTRIBUTES`; the template neither sets nor prints it

**OTEL_TRACES_SAMPLER**
- **Default:** unset (the template's sampler records every span, including under Cloud Run's unsampled `traceparent`)
- **Purpose:** Replace the template's trace sampler with a standard SDK one, read with `OTEL_TRACES_SAMPLER_ARG`; pick one that ignores the parent's sampled flag, like `traceidratio`: a parent-based sampler drops most agent spans on Cloud Run
- **Why:** [OpenTelemetry architecture](references/opentelemetry-architecture.md#trace-context-and-sampling)
- **Where:** `.env` or the shell; on Cloud Run, add it per environment in `terraform/main/env.tf` (example in [Deployed values](#deployed-values-cloud-run))

The SDK reads its other standard variables too; the template sets none of them on Cloud Run. See the OpenTelemetry [SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/).

### Agent features

**SERVE_WEB_INTERFACE**
- **Default:** `FALSE`
- **Purpose:** Enables ADK web UI at http://127.0.0.1:8000
- **Where:** Set locally via `.env`; per environment in `terraform/main/env.tf` for Cloud Run
- **Options:**
    - `FALSE` - API-only mode
    - `TRUE` - Enable web interface

**RELOAD_AGENTS**
- **Default:** `FALSE`
- **Purpose:** Enable agent hot-reloading on file changes (development only)
- **Where:** Local development only
- **WARNING:** Set to `FALSE` in production (the template sets `FALSE` on Cloud Run in `terraform/main/main.tf`; an entry in `terraform/main/env.tf` overrides it)

### CORS

**ALLOW_ORIGINS**
- **Default:** `'["http://127.0.0.1:8000", "http://localhost:8000"]'`
- **Format:** JSON array string
- **Purpose:** Configure CORS allowed origins
- **Where:** Set by the template in `terraform/main/main.tf` for Cloud Run (an entry in `terraform/main/env.tf` overrides it), configurable locally via `.env`
- **Example:** `ALLOW_ORIGINS='["https://your-domain.com", "http://127.0.0.1:3000"]'`

### Advanced

**AGENT_DIR**
- **Default:** Auto-detected (the directory containing the agent package relative to `server.py`)
- **Purpose:** Override agent directory path for ADK
- **Where:** Rarely needed; the default resolves to `src/` locally and `/app/src` in the container
- **Note:** Only override if you need non-standard directory structure

**HOST**
- **Default:** `127.0.0.1`
- **Purpose:** Server bind address
- **Where:** Rarely needs override - defaults work for most use cases
- **Note:** The Dockerfile sets `0.0.0.0` so the container accepts connections from outside itself

**PORT**
- **Default:** `8000`
- **Purpose:** Server listening port
- **Where:** Rarely needs override - Cloud Run always uses 8000, Docker Compose maps to host port 8000
- **Note:** Only override if you have port conflicts on your local machine

**ADK_EXPERIMENTAL_TELEMETRY**
- **Default:** `FALSE` when unset; `.env.example` and the Cloud Run service (`terraform/main/main.tf`) set `TRUE`
- **Purpose:** Read by ADK, not `ServerEnv`; adds ADK's `adk.experimental.*` metrics (token breakdowns, workflow call counts, skill loads, compactions) and experimental span data; ADK's seven default `gen_ai.*` metrics need no flag
- **Where:** `.env` locally; set by the template wiring in `terraform/main/main.tf` on Cloud Run

**ADK_SUPPRESS_EXPERIMENTAL_FEATURE_WARNINGS**
- **Default:** `FALSE`
- **Purpose:** Suppress ADK experimental feature warnings
- **Where:** `.env` locally; per environment in `terraform/main/env.tf` for Cloud Run
- **Options:**
    - `FALSE` - Show warnings
    - `TRUE` - Suppress warnings

### Cloud Run auto-set (read-only)

These variables are automatically set by Cloud Run. Do not set manually.

**K_CONFIGURATION**
- **Default:** unset (local development)
- **Purpose:** Cloud Run configuration name; `telemetry.py` reads it for the `configuration_name` label that places OTLP logs on the `cloud_run_revision` resource; the GCP resource detector supplies the other labels
- **Where:** Auto-set by Cloud Run
- **Example:** `your-agent-dev`

---

## Deployed values (Cloud Run)

`terraform/main/env.tf` holds the Cloud Run service's environment variables per environment, in `local.run_app_env_config`. Terraform merges the deploying environment's entry over the template wiring in `terraform/main/main.tf` (service URIs, project, agent name, resource attributes and similar), so changes go through review. Pull requests plan dev only: a change to the dev entry shows in the PR's plan, while stage and prod changes first show in the merge run's plan (production mode) and the promotion's prod plan.

- **Capture mode:** required in every environment's entry; the plan fails, in any environment, when one entry omits it or sets a value outside the four modes
- **Recommended capture mode values per environment:** [Message content capture](observability.md#message-content-capture)
- **Overrides:** an entry wins over a template-wired key of the same name, like `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` or `ALLOW_ORIGINS`; overriding a service URI points the service at a different backend
- **Resource attributes:** an `OTEL_RESOURCE_ATTRIBUTES` entry replaces the whole template value, so keep `service.namespace=<environment>` in it or telemetry loses its environment filter
- **Plain values only:** keep secrets out of the map

**Add a variable to one environment**, like a ratio trace sampler in prod only ([OTEL_TRACES_SAMPLER](#opentelemetry-export)):

```hcl
prod = {
  # ...existing entries
  OTEL_TRACES_SAMPLER     = "traceidratio"
  OTEL_TRACES_SAMPLER_ARG = "0.1"
}
```

The plan for that environment shows an in-place update of its Cloud Run service only; the merge (or, for prod, the promotion) deploys it.

**Enable the web interface in dev:** set `SERVE_WEB_INTERFACE = "TRUE"` in the `dev` entry and merge. The interface is then at `http://localhost:8000` through `gcloud run services proxy`.

> [!NOTE]
> `env.tf` sits under the deploy path filter, so every change to it, a dev toggle included, runs the full merge pipeline: image build, the judge eval and, in production mode, the stage deploy. Batch toggles, or set the variable in `.env` to try it locally first.

---

## CI/CD only

These variables are used exclusively in GitHub Actions workflows. Do not set locally.

### Terraform inputs (TF_VAR_*)

GitHub Environment Variables are mapped to Terraform inputs via `TF_VAR_*` prefix:

**TF_VAR_project**
- **Source:** `${{ vars.GOOGLE_CLOUD_PROJECT }}` (GitHub Environment Variable)
- **Purpose:** GCP project ID for Terraform

**TF_VAR_region**
- **Source:** `${{ vars.REGION }}` (GitHub Environment Variable)
- **Purpose:** GCP region for compute resource placement

**TF_VAR_zone**
- **Source:** `${{ vars.ZONE }}` (GitHub Environment Variable)
- **Purpose:** GCP zone for bastion host placement

**TF_VAR_google_cloud_location**
- **Source:** `${{ vars.GOOGLE_CLOUD_LOCATION }}` (GitHub Environment Variable, optional)
- **Purpose:** Vertex AI model endpoint routing (recommended default `"global"` in bootstrap terraform.tfvars.example)

**TF_VAR_agent_name**
- **Source:** `${{ vars.IMAGE_NAME }}` (GitHub Environment Variable)
- **Purpose:** Agent name for resource naming

**TF_VAR_terraform_state_bucket**
- **Source:** `${{ vars.TERRAFORM_STATE_BUCKET }}` (GitHub Environment Variable)
- **Purpose:** GCS bucket for Terraform state

**TF_VAR_docker_image**
- **Source:** `${{ inputs.docker_image }}` (workflow input)
- **Purpose:** Immutable image digest for deployment

**TF_VAR_environment**
- **Source:** Set by workflow (dev/stage/prod)
- **Purpose:** Environment-specific resource naming

**TF_VAR_workload_identity_pool_principal_identifier**
- **Source:** `${{ vars.WORKLOAD_IDENTITY_POOL_PRINCIPAL_IDENTIFIER }}` (GitHub Environment Variable, auto-created by bootstrap)
- **Purpose:** WIF principal identifier for binding additional IAM roles in `terraform/main/iam.tf`

### Test lane inputs

Read by test lanes rather than by the application, so they never appear in `ServerEnv` or on Cloud Run. CI sets them from workflow inputs; set them locally only to run a lane by hand, as a prefix on the command itself.

> [!NOTE]
> `.env` does not set these. The smoke lane never loads `.env` at all and raises on an unset `SMOKE_*`. The eval lane takes no environment input: what it scores is fixed in constants in `tests/eval/test_agent_eval.py`, so a run cannot be reconfigured from outside the file it is defined in.

**SMOKE_BASE_URL**, **SMOKE_INVOKER_SA**
- **Source:** `smoke.yml`, from the apply job's `smoke_target_url` and `smoke_invoker_service_account_email` outputs
- **Purpose:** Deployed service URL and the invoker SA the smoke client impersonates; see [Smoke tests](references/smoke-tests.md)

**INTEGRATION_DATABASE_URI**
- **Source:** Not set in CI (the lane starts a throwaway `postgres:18` via testcontainers)
- **Purpose:** Point the integration lane at an already-running Postgres instead; see [Integration tests](references/integration-tests.md)

### Repository secrets

Set in GitHub Actions > Secrets and variables > Actions. Both select the model auth path for the `claude.yml` PR review; when neither is set, the review authenticates via Workload Identity Federation and calls Vertex AI. See [Claude PR review](references/claude-pr-review.md).

**ANTHROPIC_API_KEY**
- **Source:** Repository secret (optional, set manually)
- **Purpose:** Runs the review against the Anthropic API with an organization API key instead of Vertex AI; takes precedence over `CLAUDE_CODE_OAUTH_TOKEN`

**CLAUDE_CODE_OAUTH_TOKEN**
- **Source:** Repository secret (optional, set manually; generate with `claude setup-token`)
- **Purpose:** Runs the review against the Anthropic API with an individual account's Claude Code OAuth token instead of Vertex AI; ignored when `ANTHROPIC_API_KEY` is set; expires about a year after creation and must be rotated

> [!NOTE]
> These two names are also what the local Claude Code CLI reads for its own authentication. The "do not set locally" guidance above applies to the `TF_VAR_*` variables, not to these.

---

## Reference

### Where variables are set

**Local Development:**
- `.env` file in the directory where you run the server
- Command line (like `LOG_LEVEL=DEBUG uv run server`)
- `compose.yml` (Docker Compose)

**Cloud Run:**
- Template wiring in `terraform/main/main.tf`, merged with the per-environment entry in `terraform/main/env.tf` ([Deployed values](#deployed-values-cloud-run))

**CI/CD:**
- GitHub Environment Variables (auto-created by bootstrap)
- Workflow inputs and outputs

### Precedence

The environment wins over `.env`, everywhere `.env` is read ([0012: Load settings with pydantic-settings, the shell winning over .env](decisions/0012-load-settings-with-pydantic-settings.md)):

1. `initialize_environment()` (`config.py`) runs first in `server.py`. It finds `.env` by searching upward from the working directory and copies it into `os.environ` with python-dotenv's `load_dotenv()`, without overriding any variable already set. `ServerEnv` then reads `os.environ`; `.env` keys it does not define are ignored.
2. ADK's agent loader then finds `.env` by searching upward from the agent's package and loads it with `override=True`, but first snapshots every variable already in `os.environ` and restores those after loading. Everything `initialize_environment()` set is in that snapshot, so ADK only adds keys that neither the environment nor the working directory's `.env` set. `adk web`, `adk api_server` and `adk run` skip step 1, so there ADK's loader is the only one.
3. The eval lane loads `.env` with `python-dotenv` without overriding set variables.

Because `.env` reaches `os.environ` before anything else in startup, every reader sees it: `ServerEnv`, the OpenTelemetry SDK's `OTEL_*` variables, ADK, and the Google SDKs.

Cloud Run never reads `.env` (`.dockerignore` keeps it out of the image), and Docker Compose passes it to the container through `env_file:`, so the platform's values always apply there.

> [!NOTE]
> A variable exported in your shell profile, like a global `GOOGLE_CLOUD_PROJECT`, overrides this project's `.env`. Unset it or run the server from a shell without it when the two differ.

### Security

- **Never commit `.env` files** to version control - Already gitignored
- **Workload Identity Federation** - No service account keys needed for CI/CD
- **Sensitive data** - Set `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` when handling sensitive information

← [Back to Documentation](README.md)
