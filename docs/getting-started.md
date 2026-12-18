# Getting started

First-time setup: from a fresh repository to an agent running locally, then deployed.

> [!NOTE]
> Bootstrap is a one-time setup per GitHub Environment. After the first deployment, use the feature branch workflow described in [Development](development.md).

## Prerequisites

**Required:**
- [tenv](https://github.com/tofuutils/tenv) to install Terraform at the version pinned in `.terraform-version` (run `tenv terraform install` from the repo root)
- [Google Cloud SDK](https://cloud.google.com/sdk/docs/install) (gcloud CLI)
- [GitHub CLI](https://cli.github.com/) (gh)
- [uv](https://docs.astral.sh/uv/), within the `required-version` range in `pyproject.toml` (it installs the Python version in `.python-version`)
- `jq` command-line JSON processor (for parsing Terraform output)

> [!WARNING]
> Install Terraform through tenv, not on its own. CI installs exactly the version in `.terraform-version`, and a standalone `terraform` ignores that file, so your local version drifts from CI's and `terraform fmt` and plans can differ from what CI produces.

**GCP Project:**
- Create a new GCP project (or use existing)
- Enable billing
- Owner role

**GitHub Repository:**
- Create a new repository from this template
- Admin access (for GitHub Environments and Variables)

## Set up the project

### 1. Authenticate

Choose your dev project ID now. Use the same ID for `GOOGLE_CLOUD_PROJECT` in `.env` below, and for `projects.dev` in pre-bootstrap and `project` in the dev bootstrap configuration later.

```bash
gcloud auth login
gcloud config set project YOUR_DEV_PROJECT_ID
gcloud auth application-default login
gcloud auth application-default set-quota-project YOUR_DEV_PROJECT_ID
gh auth login
```

ADC login can set the quota project automatically; the explicit command confirms the intended project. For quota and billing errors, see [Troubleshooting](troubleshooting.md#adc-quota-project-and-billing-errors).

### 2. Enable the APIs for a local run

The local agent calls Gemini through Vertex AI and exports traces and logs through the Telemetry API.

```bash
gcloud services enable aiplatform.googleapis.com telemetry.googleapis.com
```

### 3. Install and test

```bash
uv sync                      # Create .venv with runtime and dev dependencies
uv run pre-commit install    # Run the CI quality checks on each commit
uv run pytest --cov          # Unit tests, 100% coverage required
```

### 4. Configure .env

```bash
cp .env.example .env
```

Set `GOOGLE_CLOUD_PROJECT` to your dev project ID. Leave the deployed-resource block commented out: with those URIs unset, the agent stores sessions and artifacts locally.

## Set up your AI assistant

`AGENTS.md` at the root and in `src/`, `tests/`, `docs/`, `scripts/`, `terraform/` and `.github/` holds the rules for AI assistants; most assistants read it without setup.

Claude Code reads `AGENTS.md` only while the repo has no `CLAUDE.md`. To load both, set **Project instructions** in `/config` to read CLAUDE.md and AGENTS.md together, or add this to `~/.claude/settings.json`. Claude Code ignores it in a project's `.claude/settings.json`, so each contributor sets it once ([AGENTS.md in Claude Code](https://code.claude.com/docs/en/memory)):

```json
{
  "pluginConfigs": {
    "cc-plugin-agents-md@builtin": {
      "options": { "instructionFiles": "claude-md-and-agents-md" }
    }
  }
}
```

The repo's skills live in `.agents/skills/`, which [Antigravity](https://antigravity.google/docs/skills/) reads directly, and each one is linked into `.claude/skills/` for Claude Code by a committed relative symlink, so a fresh clone needs no setup. On Windows, the links check out only where Git can create symlinks (like with Developer Mode on); otherwise Git checks them out as plain files that hold the link path ([`core.symlinks`](https://git-scm.com/docs/git-config#Documentation/git-config.txt-coresymlinks)).

## Run the agent locally

```bash
SERVE_WEB_INTERFACE=TRUE uv run server
```

The web interface is at `http://localhost:8000`. Sessions persist in SQLite under `src/<package>/.adk/` (gitignored), so you can stop the server and return to a previous conversation, like with `adk web`. Memory is in-process only and resets on restart.

> [!TIP]
> Add `RELOAD_AGENTS=TRUE` to reload the agent, tools, callbacks and prompt when you edit them, with no restart. Changes to `server.py`, `config.py`, `telemetry.py` or `.env` still require a restart.

Local options and connecting to deployed resources: [Development](development.md).

## Test

| Lane | Command | What it checks |
| --- | --- | --- |
| Unit | `uv run pytest` | The agent, server and scripts in-process, with no network or credentials; the default run |
| Integration | `uv run pytest tests/integration` | Session storage against a real Postgres; needs Docker |
| Eval | `uv run pytest tests/eval -m "deterministic"` | The agent against the real model; needs Vertex AI credentials and costs money |
| Smoke | `uv run pytest tests/smoke` | A deployed service, end to end; needs its URL ([Smoke tests](references/smoke-tests.md)) |

`uv run pytest --cov` runs the unit lane and requires 100% coverage. Add `--log-cli-level=DEBUG` to any run for live logs. Lane details: [Testing strategy](references/testing.md).

## Bootstrap CI/CD

Bootstrap creates the one-time CI/CD infrastructure for the dev environment: keyless GitHub Actions authentication, the image registry, and the GitHub Environment and its variables. [Bootstrap reference](references/bootstrap.md) lists every resource and covers production mode.

### 1. Create state buckets (pre-bootstrap)

Pre-bootstrap creates the GCS state buckets used by bootstrap and the main module.

```bash
cp terraform/bootstrap/pre/terraform.tfvars.example terraform/bootstrap/pre/terraform.tfvars
# Edit terraform.tfvars: set agent_name and GCP project IDs

terraform -chdir=terraform/bootstrap/pre init
terraform -chdir=terraform/bootstrap/pre apply
```

See [Bootstrap reference: Pre-bootstrap](references/bootstrap.md#pre-bootstrap) for scope options (dev-only, full production, incremental) and how to skip pre-bootstrap if you already have a GCS bucket.

### 2. Configure

Dev-only mode (default): bootstrap only the dev environment.

```bash
cp terraform/bootstrap/dev/terraform.tfvars.example terraform/bootstrap/dev/terraform.tfvars
```

Fill in every value under the `REQUIRED` header in `terraform.tfvars`; the comments in the file describe each one. `agent_name` must match pre-bootstrap, and `terraform_state_bucket` comes from the pre-bootstrap `terraform_state_buckets` output.

> [!NOTE]
> For production mode (dev → stage → prod), see [Infrastructure](infrastructure.md).

### 3. Bootstrap

```bash
terraform -chdir=terraform/bootstrap/dev init \
  -backend-config="bucket=$(terraform -chdir=terraform/bootstrap/pre output -json terraform_state_buckets | jq -r '.dev')"
terraform -chdir=terraform/bootstrap/dev apply
```

Confirm the GitHub Environment variables exist:

```bash
gh variable list --env dev  # or GitHub repo Settings > Environments > dev
```

### 4. Set up Claude PR review

Opening a pull request triggers an automated Claude code review. It needs a one-time setup before the first PR: install the Claude GitHub App, then pick a model auth path, either Vertex AI in the dev project or a direct Anthropic credential. See [Claude PR review](references/claude-pr-review.md).

## Deploy

Merging to `main` deploys the agent's infrastructure and Cloud Run service to dev. [Infrastructure: Terraform structure](infrastructure.md#terraform-structure) lists what the main module creates.

### 1. Create pull request

```bash
git checkout -b feat/initial-setup
git add .
git commit -m "feat: initial setup"
git push origin feat/initial-setup
gh pr create --title "feat: initial setup" --body "Initial agent deployment"
```

### 2. Review and merge

1. Review the Terraform plan in the PR comments
2. Merge the PR (triggers deployment to dev)

### 3. Monitor deployment

```bash
gh run list --workflow=cd.yml --limit 5
gh run view <run-id> --web   # Job summary: Cloud Run URL and resource URIs
gh run view <run-id> --log   # Full logs
```

The job summary lists the deployed resource values. You need them only to run a local agent against deployed resources ([Development: Connect to deployed resources](development.md#connect-to-deployed-resources)).

## Run the deployed agent

Proxy the deployed Cloud Run service to your machine:

```bash
# Service name format: ${AGENT_NAME}-${environment} (like your-agent-dev)
gcloud run services proxy <service-name> --project <project-id> --region <region> --port 8000

# In another terminal
curl http://localhost:8000/health  # Expected: {"status": "ok"}
```

The deployed service serves the web interface only when `SERVE_WEB_INTERFACE` is `TRUE` in `terraform/main/env.tf`; see [Environment variables](environment-variables.md#deployed-values-cloud-run).

## Next steps

- [Development](development.md): feature branch workflow, testing, and code quality
- [Infrastructure](infrastructure.md): deployment modes, pipeline behavior, and operations
- [GitHub setup](github-setup.md): the `main` ruleset, code owners and the release App
- [Release a version](releasing.md): release pull requests and hotfixes
- [Promote to production](promoting.md): production promotion and rollback
- [Spec-driven changes](spec-driven-changes.md): plan, build and archive a change with OpenSpec and your AI assistant
- [Decisions](decisions/README.md): why the project is built the way it is
- [Observability](observability.md): traces and logs in Cloud Trace and Cloud Logging, with query examples

← [Back to Documentation](README.md)
