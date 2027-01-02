# Infrastructure

Deployment, CI/CD, and infrastructure management.

> [!IMPORTANT]
> Complete bootstrap setup and configure protection rules before deploying in Production Mode.

## Bootstrap setup

Bootstrap creates CI/CD infrastructure one time per environment:
- Workload Identity Federation (keyless GitHub Actions auth)
- Artifact Registry (Docker images with cleanup policies)
- Terraform State Bucket (remote state for main module)
- GitHub Environments and Variables
- Tag protection and cross-project IAM (production mode)

First time? See [Getting started](getting-started.md) for complete walkthrough including prerequisites.

Setting up production mode or need full detail? See [Bootstrap reference](references/bootstrap.md).

## Protection strategies

**Branch protection and squash title (main):** apply the `main` ruleset, choose the code owners and default the squash title to the pull request title with [GitHub setup](github-setup.md). To have the dev bootstrap root manage the same ruleset in Terraform instead, set `protect_main_branch = true` ([Protection strategies: Opt in](references/protection-strategies.md#opt-in-bootstrap-ruleset)).

**Tag Protection (production mode, automated):**
- Bootstrap creates a ruleset that lets only repository admins create `prod-v*` promotion tags
- Verify: Settings → Rules → Rulesets

**Environment Protection (production mode, automated):**
- Set the `prod_apply_*` variables in `terraform/bootstrap/prod/terraform.tfvars` (reviewers, self-review, admin bypass, wait timer), then apply the prod bootstrap root
- Bootstrap also limits the `prod` and `prod-apply` environments to `prod-v*.*.*` tags, and `stage` to `main` plus those tags; each environment's WIF provider accepts only tokens from those environments, so no other ref can authenticate to stage or prod (except on private GitHub Free repositories, which lack deployment policies: [Protection strategies](references/protection-strategies.md#private-repositories))

See [Protection strategies](references/protection-strategies.md) for the settings, verification and rationale.

## Deployment modes

**Dev-Only Mode:**
- Single GCP project, single environment
- Workflow: PR → plan, Merge → deploy to dev
- Use: Experiments, prototypes, internal tools

**Production Mode:**
- Three GCP projects (dev/stage/prod)
- Workflow: PR → plan, Merge → dev+stage, `prod-vX.Y.Z` promotion tag → prod (approval required)
- Release steps: [Release a version](releasing.md), then [Promote to production](promoting.md)
- Use: Production services, staged deployment, compliance

**Switch modes:** Edit `production_mode` in `.github/workflows/cd.yml`

See [Deployment modes](references/deployment.md) for mode comparison, workflow details, and switching instructions.

## Workflow behavior

What GitHub Actions runs on a pull request, a merge and a promotion tag, job by job: [CI/CD workflows: Workflow flows](references/cicd.md#workflow-flows).

## Deployment operations

### Deploy to dev (automatic)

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

Monitor: Actions tab → CD

### Enable dev deployment on pull request (optional)

> [!NOTE]
> By default, the pipeline deploys to dev only on merge to main. Enable PR deploys to deploy dev on every PR for immediate feedback in live environment.

**Impact:**
- Every PR and commit deploys to dev (concurrency prevents simultaneous deploys: new commits cancel in-progress PR deploys)
- Dev becomes unstable (last PR wins)
- Requires team coordination for concurrent PRs
- Useful for complex integrations requiring live environment testing

**Enable:** Change the `dev-apply` job's condition in `.github/workflows/cd.yml`:
```yaml
# From:
if: github.ref_type == 'branch' && github.event_name == 'push'

# To:
if: github.ref_type == 'branch'
```

### Release and promote to production

Releases and hotfixes: [Release a version](releasing.md). Production promotion and rollback: [Promote to production](promoting.md).

### Tear down an environment

Deletion protection keeps stage and prod from being destroyed by accident, and some resources refuse deletion while they hold data. To destroy one environment on purpose, follow [Environment teardown](references/environment-teardown.md).

## Monitoring deployments

### View workflow status

**GitHub Actions UI:**
1. Actions tab → CD
2. Click run to view:
    - Job summaries (deployment outputs, Cloud Run URL, resources)
    - Individual job logs
    - PR plan comments

**GitHub CLI:**
```bash
# List recent runs
gh run list --workflow=cd.yml --limit 5

# View specific run
gh run view <run-id>

# View logs
gh run view <run-id> --log
```

### Trace deployed image

```bash
# Get deployed image
IMAGE=$(gcloud run services describe <service> \
  --region <region> \
  --format='value(spec.template.spec.containers[0].image)')

# Get commit SHA (first tag)
gcloud artifacts docker images describe "$IMAGE" \
  --format="value(tags)" | cut -d',' -f1
```

### View traces and logs

**Cloud Console:**
- Cloud Trace → Trace Explorer
- Logs Explorer

See [Observability](observability.md) for query examples and trace analysis.

## Terraform structure

Why the infrastructure splits into three roots: [0001: Split Terraform into pre-bootstrap, bootstrap and main roots](decisions/0001-split-terraform-into-three-roots.md).

**Bootstrap module** (`terraform/bootstrap/{dev,stage,prod}/`):
- One-time CI/CD infrastructure per environment (WIF, Artifact Registry, GitHub environments/variables)
- Remote state in GCS (buckets created by pre-bootstrap, which keeps local state), runs manually by infrastructure owners

**Main module** (`terraform/main/`):
- VPC networking: VPC + subnet + Private Services Access, Cloud NAT, IAP firewall rules
- Bastion host (COS) with an Auth Proxy that impersonates the app SA for developer database access ([Bastion and IAP tunnel](references/bastion.md))
- Application deployment: Cloud Run (Auth Proxy sidecar + direct VPC egress), app SA, Cloud SQL Postgres (private IP), Agent Engine, GCS bucket
- Remote state (bucket created by bootstrap), runs automatically in CI/CD
- Extend with custom GCP APIs (`services.tf`) and WIF IAM roles (`iam.tf`) via Pull Requests (see [Extending the main module](references/bootstrap.md#extending-the-main-module))
- Set the Cloud Run service's runtime config per environment (log level, content capture mode, web interface, variables you add) in `env.tf` via Pull Requests (see [Environment variables](environment-variables.md#deployed-values-cloud-run))

See [Deployment modes: Terraform structure](references/deployment.md#terraform-structure) for resource details and naming conventions.

### Upgrading provider lockfiles

Dependabot keeps providers current through two `terraform` entries in `.github/dependabot.yml`, both with the same cooldown as actions and hooks. Constraints allow any release below the next major, so minor and patch releases need no constraint edit.

- **`terraform/main`:** one pull request with every provider update; its Plan Dev shows what the new version changes, and merging applies it to dev, so confirm the plan before you merge
- **Bootstrap roots and modules:** one pull request per provider across all of them; CI never runs bootstrap, so before merging, check out the pull request branch, run `terraform init` and `terraform plan` in each bootstrap root, and confirm the plan, so a bad provider bump never reaches `main`; after merging, apply any root whose plan showed changes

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
> `terraform/bootstrap/pre/` uses different providers (random instead of github); upgrade it separately with `terraform init -upgrade -backend=false`.

## Cloud SQL scaling

The template ships with `db-custom-1-3840` (1 vCPU, 3.75 GB RAM), which should handle ~100 concurrent database connections. Each Cloud Run instance maintains a connection pool (default 5 + 10 overflow = 15 max), so this supports ~6 concurrent instances comfortably.

**Scaling path:**

1. **Bump instance tier:** change `tier` in `database.tf` (like `db-custom-2-7680` for ~200 connections); one-line change, applies via in-place restart (~5 minutes)
2. **Managed connection pooling:** if autoscaling demands exceed tier capacity, enable [Cloud SQL connection pooling](https://cloud.google.com/sql/docs/postgres/connection-pooling) (requires Enterprise Plus edition); no app code changes; Auth Proxy handles routing automatically

See the [Cloud SQL planning guide](https://cloud.google.com/sql/docs/postgres/plan-prepare-overview) for tiers, editions, storage, availability, and cache options.

## Image promotion (production mode)

Production mode promotes images between registries instead of rebuilding, ensuring exact tested bytes deploy across environments:

**Dev → Stage:** Triggered on merge to main
**Stage → Prod:** Triggered on a `prod-vX.Y.Z` promotion tag push (requires manual approval)

Cross-project IAM for promotion is configured automatically during bootstrap.

See [Deployment modes: Image promotion](references/deployment.md#image-promotion) for promotion details and cross-project IAM.

← [Back to Documentation](README.md)
