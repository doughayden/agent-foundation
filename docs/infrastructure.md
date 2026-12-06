# Infrastructure

Deployment, CI/CD, and infrastructure management.

> [!IMPORTANT]
> Complete bootstrap setup and configure protection rules before deploying in Production Mode.

## Bootstrap Setup

Bootstrap creates CI/CD infrastructure one time per environment:
- Workload Identity Federation (keyless GitHub Actions auth)
- Artifact Registry (Docker images with cleanup policies)
- Terraform State Bucket (remote state for main module)
- GitHub Environments and Variables
- Tag protection and cross-project IAM (production mode)

First time? See [Getting Started](getting-started.md) for complete walkthrough including prerequisites.

Setting up production mode or need full detail? See [Bootstrap Reference](references/bootstrap.md).

## Protection Strategies

Configure protection rules after bootstrap (manual setup):

**Branch Protection (main):** set these by hand, or set `protect_main_branch = true` in the dev bootstrap root to create them as a ruleset ([Protection Strategies: Opt In](references/protection-strategies.md#opt-in-bootstrap-ruleset)).
1. Settings → Branches → Add rule for `main`
2. Require PR with 1 approval, dismiss stale reviews
3. Require status checks: `CI / status` and `title` (`Conventional PR`)
4. No force pushes, no deletions

**Squash Title (main):**

The `title` check validates the pull request title, and release-please reads the squash commit title to pick the next version and changelog entry. By default GitHub fills in the squash title from the commit when a pull request has one commit, which can differ from the checked title. Make the merge dialog default to the pull request title, and keep the default body of commit messages. First see the current values:

```bash
gh api repos/{owner}/{repo} --jq '{squash_merge_commit_title, squash_merge_commit_message}'
```

Then set them:

```bash
gh api --method PATCH repos/{owner}/{repo} -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=COMMIT_MESSAGES
```

The same setting is under **Settings → General → Pull Requests → Allow squash merging → Default commit message** ([Configuring commit squashing](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-squashing-for-pull-requests), [Update a repository](https://docs.github.com/en/rest/repos/repos#update-a-repository)).

**Tag Protection (production mode, automated):**
- Bootstrap creates a ruleset that lets only repository admins create `prod-v*` promotion tags
- Verify: Settings → Rules → Rulesets

**Environment Protection (production mode, automated):**
- Set the `prod_apply_*` variables in `terraform/bootstrap/prod/terraform.tfvars` (reviewers, self-review, admin bypass, wait timer), then apply the prod bootstrap root
- Bootstrap also limits the `prod` and `prod-apply` environments to `prod-v*.*.*` tags, and `stage` to `main` plus those tags. Each environment's WIF provider accepts only tokens from those environments, so no other ref can authenticate to stage or prod (except on private GitHub Free repositories, which lack deployment policies: [Protection Strategies](references/protection-strategies.md#private-repositories))

See [Protection Strategies](references/protection-strategies.md) for the settings, verification and rationale.

## Deployment Modes

**Dev-Only Mode:**
- Single GCP project, single environment
- Workflow: PR → plan, Merge → deploy to dev
- Use: Experiments, prototypes, internal tools

**Production Mode:**
- Three GCP projects (dev/stage/prod)
- Workflow: PR → plan, Merge → dev+stage, `prod-vX.Y.Z` promotion tag → prod (approval required)
- Release steps: [Release a Version](releasing.md)
- Use: Production services, staged deployment, compliance

**Switch modes:** Edit `production_mode` in `.github/workflows/ci-cd.yml`

See [Deployment Modes](references/deployment.md) for mode comparison, workflow details, and switching instructions.

## Workflow Behavior

What GitHub Actions does at each trigger:

**PR Flow:**
- Builds Docker image → pushes to dev registry as `pr-{number}-{sha}`
- Runs Terraform plan for dev
- Comments plan on PR
- No deployment

**Merge Flow (dev-only mode):**
- Builds image → pushes as `{sha}`, `latest`
- Deploys to dev

**Merge Flow (production mode):**
- Builds image → pushes to dev registry
- Deploys to dev and stage (parallel after build)

**Tag Flow (production mode):**
- Resolves image from stage registry
- Promotes to prod registry
- Deploys to prod (requires approval in prod-apply environment)

See [CI/CD Workflows](references/cicd.md) for workflow architecture, job details, and customization.

## Deployment Operations

### Deploy to Dev (Automatic)

Create PR and merge to main:
```bash
# Create feature branch
git checkout -b feat/your-feature

# Make changes, commit
git add .
git commit -m "feat: add new feature"

# Push and create PR
git push origin feat/your-feature
gh pr create

# After approval, merge PR (via GitHub UI or CLI)
gh pr merge --squash
```

GitHub Actions automatically builds and deploys to dev (+ stage in production mode) when PR is merged.

Monitor: Actions tab → CI/CD Pipeline

### Enable Dev Deployment on Pull Request (Optional)

> [!NOTE]
> By default, the pipeline deploys to dev only on merge to main. Enable PR deploys to deploy dev on every PR for immediate feedback in live environment.

**Impact:**
- Every PR and commit deploys to dev (concurrency prevents simultaneous deploys: new commits cancel in-progress PR deploys)
- Dev becomes unstable (last PR wins)
- Requires team coordination for concurrent PRs
- Useful for complex integrations requiring live environment testing

**Enable:** Change the `dev-apply` job's condition in `.github/workflows/ci-cd.yml`:
```yaml
# From:
if: github.ref_type == 'branch' && github.event_name == 'push'

# To:
if: github.ref_type == 'branch'
```

### Release and Promote to Production

Releases, production promotion, hotfixes and rollback: [Release a Version](releasing.md).

### Tear Down an Environment

Deletion protection keeps stage and prod from being destroyed by accident, and some resources refuse deletion while they hold data. To destroy one environment on purpose, follow [Environment Teardown](references/environment-teardown.md).

## Monitoring Deployments

### View Workflow Status

**GitHub Actions UI:**
1. Actions tab → CI/CD Pipeline
2. Click run to view:
   - Job summaries (deployment outputs, Cloud Run URL, resources)
   - Individual job logs
   - PR plan comments

**GitHub CLI:**
```bash
# List recent runs
gh run list --workflow=ci-cd.yml --limit 5

# View specific run
gh run view <run-id>

# View logs
gh run view <run-id> --log
```

### Trace Deployed Image

```bash
# Get deployed image
IMAGE=$(gcloud run services describe <service> \
  --region <region> \
  --format='value(spec.template.spec.containers[0].image)')

# Get commit SHA (first tag)
gcloud artifacts docker images describe "$IMAGE" \
  --format="value(tags)" | cut -d',' -f1
```

### View Traces and Logs

**Cloud Console:**
- Cloud Trace → Trace Explorer
- Logs Explorer

See [Observability](observability.md) for query examples and trace analysis.

## Terraform Structure

**Bootstrap Module** (`terraform/bootstrap/{dev,stage,prod}/`):
- One-time CI/CD infrastructure per environment (WIF, Artifact Registry, GitHub environments/variables)
- Remote state in GCS (buckets created by pre-bootstrap, which keeps local state), runs manually by infrastructure owners

**Main Module** (`terraform/main/`):
- VPC networking: VPC + subnet + Private Services Access, Cloud NAT, IAP firewall rules
- Bastion host (COS) with an Auth Proxy that impersonates the app SA for developer database access ([Bastion and IAP Tunnel](references/bastion.md))
- Application deployment: Cloud Run (Auth Proxy sidecar + direct VPC egress), app SA, Cloud SQL Postgres (private IP), Agent Engine, GCS bucket
- Remote state (bucket created by bootstrap), runs automatically in CI/CD
- Extend with custom GCP APIs (`services.tf`) and WIF IAM roles (`iam.tf`) via Pull Requests — see [Extending the Main Module](references/bootstrap.md#extending-the-main-module)
- Set the Cloud Run service's runtime config per environment (log level, content capture mode, web interface, variables you add) in `env.tf` via Pull Requests — see [Environment Variables](environment-variables.md#deployed-values-cloud-run)

See [Deployment Modes: Terraform Structure](references/deployment.md#terraform-structure) for resource details and naming conventions.

### Upgrading Provider Lockfiles

Dependabot keeps providers current through two `terraform` entries in `.github/dependabot.yml`, both with the same cooldown as actions and hooks. Constraints allow any release below the next major, so minor and patch releases need no constraint edit.

- **`terraform/main`:** one pull request with every provider update. Its Plan Dev shows what the new version changes, and merging applies it to dev, so confirm the plan before you merge.
- **Bootstrap roots and modules:** one pull request per provider across all of them. CI never runs bootstrap, so before merging, check out the pull request branch, run `terraform init` and `terraform plan` in each bootstrap root, and confirm the plan, so a bad provider bump never reaches `main`. After merging, apply any root whose plan showed changes.

> [!TIP]
> If you don't plan to re-run bootstrap after the initial setup, delete the bootstrap entry from `.github/dependabot.yml` to stop those pull requests. Upgrade the bootstrap lockfiles by hand before you next run it.

To bump by hand, regenerate the lockfiles:

**Main module** (`terraform/main/`) runs in CI/CD on `linux_amd64`, so its lockfile needs both local and CI platform hashes:

```bash
cd terraform/main
terraform init -upgrade -backend=false
terraform providers lock -platform=darwin_arm64 -platform=linux_amd64
```

**Bootstrap modules** (`terraform/bootstrap/`) only run locally, so a single-platform init is sufficient:

```bash
cd terraform/bootstrap/dev
terraform init -upgrade -backend=false
# Copy updated lockfile to stage and prod (same providers, same versions)
cp .terraform.lock.hcl ../stage/.terraform.lock.hcl
cp .terraform.lock.hcl ../prod/.terraform.lock.hcl
```

> [!NOTE]
> `terraform/bootstrap/pre/` uses different providers (random instead of github) — upgrade it separately with `terraform init -upgrade -backend=false`.

## Cloud SQL Scaling

The template ships with `db-custom-1-3840` (1 vCPU, 3.75 GB RAM) — should handle ~100 concurrent database connections. Each Cloud Run instance maintains a connection pool (default 5 + 10 overflow = 15 max), so this supports ~6 concurrent instances comfortably.

**Scaling path:**

1. **Bump instance tier** — change `tier` in `database.tf` (e.g., `db-custom-2-7680` for ~200 connections). One-line change, applies via in-place restart (~5 minutes).
2. **Managed connection pooling** — if autoscaling demands exceed tier capacity, enable [Cloud SQL connection pooling](https://cloud.google.com/sql/docs/postgres/connection-pooling) (requires Enterprise Plus edition). No app code changes — Auth Proxy handles routing automatically.

See the [Cloud SQL planning guide](https://cloud.google.com/sql/docs/postgres/plan-prepare-overview) for tiers, editions, storage, availability, and cache options.

## Image Promotion (Production Mode)

Production mode promotes images between registries instead of rebuilding, ensuring exact tested bytes deploy across environments:

**Dev → Stage:** Triggered on merge to main
**Stage → Prod:** Triggered on a `prod-vX.Y.Z` promotion tag push (requires manual approval)

Cross-project IAM for promotion is configured automatically during bootstrap.

See [Deployment Modes: Image Promotion](references/deployment.md#image-promotion) for promotion details and cross-project IAM.

---

← [Back to Documentation](README.md)
