# CI/CD workflows reference

What each workflow does for a consumer: job graphs, image tagging, reusable workflow inputs and outputs, and customization. Each workflow's header comment explains its own design.

## GitHub variables (auto-created by bootstrap)

**Dev-only mode:**
- Variables scoped to the `dev` environment

**Production mode:**
- Variables scoped to each environment (`dev`, `stage`, `prod`, `prod-apply`)

Jobs read these variables, and authenticate to GCP, only when they declare the matching `environment:`.

| Variable Name | Description |
|---------------|-------------|
| `GOOGLE_CLOUD_PROJECT` | GCP project ID |
| `REGION` | GCP Compute region |
| `GOOGLE_CLOUD_LOCATION` | Vertex AI model endpoint routing |
| `IMAGE_NAME` | Docker image name (also agent_name) |
| `WORKLOAD_IDENTITY_PROVIDER` | WIF provider resource name |
| `ARTIFACT_REGISTRY_URI` | Registry URI |
| `ARTIFACT_REGISTRY_LOCATION` | Registry location |
| `TERRAFORM_STATE_BUCKET` | GCS bucket for main module state |
| `WORKLOAD_IDENTITY_POOL_PRINCIPAL_IDENTIFIER` | WIF principal identifier for main module IAM bindings |

**Note:** These are Variables (not Secrets) because they're resource identifiers, not credentials. Security comes from WIF IAM policies.

## cd.yml (orchestrator)

Builds, deploys and promotes. It runs on pull requests and pushes to `main` that change something deployable, and on `prod-v*` promotion tags (a `v*` release tag alone starts no run; [Promote to production: Promote a release](../promoting.md#promote-a-release)). Its header explains the path filters and the rules that keep them working.

**Key jobs:**
- `changes` - resolves the `deploy` and `eval` filters that gate `build` and `judge-eval` (branch events only)
- `meta` - derives the image tags; validates a promotion tag against its release tag
- `config` - holds `production_mode`, the deployment mode switch
- `build` - builds and pushes the image to dev (branch events only, when `deploy` matches)
- `resolve-digest` - looks up stage's digest for the tagged commit (tag events, production mode)
- `dev-plan` / `dev-apply` / `dev-smoke` - dev environment (plan on pull requests and merges; apply and smoke on merge)
- `judge-eval` - LLM-judge behavioral gate on merge (blocking in production mode, signal only in dev-only mode; when `eval` matches)
- `stage-promote` / `stage-plan` / `stage-apply` / `stage-smoke` - stage environment (merge, production mode)
- `promotion-summary` - says in the merge run's summary whether the commit is ready to promote (production mode)
- `require-stage-success` - tag-time gate: the tagged commit's merge run must have passed `Apply Stage`, `Smoke Stage` and `Judge Eval` (production mode)
- `prod-promote` / `prod-plan` / `prod-apply` / `prod-smoke` - prod environment (promotion tag, production mode; `prod-apply` waits for approval)

**Path filtering:** two layers decide what runs.

- **Trigger `paths-ignore`:** a change only to the paths in the `paths-ignore` lists of `cd.yml`'s `on:` block starts no run at all. Each entry is a path that can't reach an image or the infrastructure, like docs and agent tooling.
- **`changes` job filters:** `deploy` lists everything that lands in an image or the infrastructure running it, plus every reusable workflow `cd.yml` calls except `judge-eval.yml`; `build` gates on it, and every deploy job needs `build`, so a change outside `deploy` builds and deploys nothing. `eval` is `deploy` plus `tests/eval/**` and `judge-eval.yml`; `judge-eval` gates on it, so an eval-data-only merge runs the judge gate and builds nothing.

Never put a path in both layers: a run that never starts cannot reach the filter. Why two layers: [0011: Filter paths in two layers: a trigger denylist and a job allowlist](../decisions/0011-filter-paths-in-two-layers.md). A new push to a pull request cancels its in-progress run; runs on `main` never cancel each other. Tag pushes always run, since GitHub does not apply path filters to tags.

## Workflow flows

Job-level dependency graphs showing how GitHub Actions jobs chain together. For the higher-level deployment strategy view, see [Deployment modes: Deployment flow](deployment.md#deployment-flow).

### PR flow

**Trigger:** Push to feature branch with open PR

**What happens (both modes):**
```
config (parallel root: selects mode, gates via if-conditions)
changes, metadata-extract ─→ docker-build → dev-plan
```

**Result:** Plan preview in PR comment, no actual deployment. A PR touching only `tests/eval/**` runs `changes`, `meta`, and `config` and skips the rest: there is no image to build and no plan to preview, and the judge gate is a merge-time job. The deterministic eval gate in `ci.yml` covers that PR.

A release-please pull request (opened and updated by a bot on a `release-please--` branch) skips `docker-build` and `dev-plan` too: it only bumps the version and changelog on code `main` already built, and its merge runs the full Merge Flow.

### Merge flow

**Dev-only mode:**
```
changes, config ─→ judge-eval
changes, metadata-extract ─→ docker-build → dev-plan → dev-apply → dev-smoke
```

**Production mode:**
```
changes, config ─→ judge-eval
changes, metadata-extract ─→ docker-build ┬─→ dev-plan → dev-apply → dev-smoke
                                          │
config ───────────────────────────────────┴─→ stage-promote → stage-plan → stage-apply → stage-smoke

stage-apply, stage-smoke, judge-eval ─→ promotion-summary
```

**Result:** Dev deployed and smoked (always), stage deployed and smoked (production mode only), and the judge eval scored on every merge that touches the agent or its eval data. `judge-eval` runs from source rather than against a revision, so it starts as soon as `changes` and `config` resolve and never waits on a deploy. It blocks the merge run in production mode and is signal only in dev-only mode. The smoke lane detail lives in [Smoke tests](smoke-tests.md); the eval lane's in [Agent evals](agent-evals.md).

**Eval-data-only merge (both modes):**
```
changes, config ─→ judge-eval
changes ─→ (docker-build and every deploy job skipped)
```

`eval` matches and `deploy` does not, so the judge gate scores the change that altered what it asserts and nothing is rebuilt or redeployed. In production mode this merge run has no `Apply Stage` or `Smoke Stage` conclusion, so promoting that commit fails `require-stage-success` closed. That is correct, not a defect; see [Require stage success](#require-stage-successyml).

### Tag flow

**Dev-only mode:**
```
config, metadata-extract → (no deploy)
```
Tags deploy nothing in dev-only mode: a `v*` release tag starts no run, and a `prod-v*` promotion tag runs only `meta` and `config` (`build` skips and `dev-plan`/`dev-apply` are branch-only). `meta` still validates the promotion tag, so a malformed one or one without its release tag on the same commit turns that run red. Dev-only mode deploys on merge to main, not on tags.

**Production mode:**
```
metadata-extract ─┐
                  ├─→ resolve-digest ──────┐
config ──┬────────┘                        │
         │                                 │
         └─→ require-stage-success ────────┤
                                           ↓
                                 prod-promote → prod-plan → prod-apply → prod-smoke
```

`require-stage-success` gates the prod pipeline tag run. No eval runs at tag time; the gate reads the merge run's `Judge Eval` conclusion. See [Require stage success](#require-stage-successyml) for details.

**Result:** Version-tagged deployment, gated on stage success plus the behavioral judge gate, and smoked after apply. Prod requires an approval in the `prod-apply` environment from the reviewers bootstrap configures.

## Image tagging strategy

Tags name images for people and for the tag-time digest lookup. Every deploy consumes an immutable digest, never a tag.

### Tags by event

`metadata-extract.yml` derives the tag list. `{sha}` is the full 40-character commit SHA, so no two commits share it, and it always comes first, because `resolve-image-digest.yml` and the promotion digest check read the first tag. `{sha7}` in the PR tag is the first 7 characters of the PR head commit, for readability; nothing promotes PR images.

| Event | Registry | Tags | Written by |
|---|---|---|---|
| Pull request | dev | `pr-{number}-{sha7}` (PR head commit, not the merge commit) | `build` |
| Merge to main | dev | `{sha}`, `latest` | `build` |
| Merge to main (production mode) | stage | `{sha}`, `latest` (same digest, copied) | `stage-promote` |
| Promotion tag (production mode) | prod | `{sha}`, `latest`, `{version}` (the release tag the promotion tag names, like `v1.0.0` for `prod-v1.0.0`) | `prod-promote` |
| Every build | dev | `buildcache` (BuildKit layer cache, never deployed) | `build` |

`latest` is a convenience pointer that moves on every merge (and on every release in prod). No workflow reads it. `buildcache` is overwritten on every build; [Image digest resolution](image-digest-resolution.md#the-registry-cache-artifact) describes the artifact.

### Build once, promote by digest

1. **Build (merge):** `build` builds the image once, in dev, and pushes it with its tags; `{sha}` is applied at push time, before any smoke test has run against that digest
2. **Promote to stage (merge, production mode):** `stage-promote` copies the dev digest into the stage registry under the same tags with `crane cp`, then fails unless the target digest equals the source digest
3. **Deploy:** Terraform receives a digest URI (`registry/image@sha256:...`), so every Cloud Run revision pins a digest and every new digest creates a new revision; the deployed digest is the OCI index; revisions record the platform image digest inside it ([Image digest resolution](image-digest-resolution.md))
4. **Release (promotion tag, production mode):** nothing rebuilds; `resolve-digest` reads the digest behind stage `{sha}`, `require-stage-success` confirms the tagged commit's merge run passed `Apply Stage`, `Smoke Stage`, and `Judge Eval`, and `prod-promote` copies that digest into prod with the `{version}` tag added; prod then deploys the digest after the `prod-apply` approval

Prod therefore runs a digest that stage deployed and smoked. Why the pipeline builds once and moves digests: [0003: Deploy and promote by image digest](../decisions/0003-deploy-and-promote-by-image-digest.md).

### Registry tags stay mutable

The Artifact Registry repositories do not enable [immutable tags](https://docs.cloud.google.com/artifact-registry/docs/docker/immutable-image-tags), so `latest` and `buildcache` move on every build. Never retag a digest by hand: the only way to repoint `{sha}` outside the pipeline is a manual registry push. Why: [0014: Keep Artifact Registry tags mutable](../decisions/0014-keep-registry-tags-mutable.md).

### Re-running a merge run

`require-stage-success` reads the conclusions of the merge run's latest attempt, and stage `{sha}` is written only by that commit's own merge-run attempts. Any re-run is therefore safe for prod: a re-run that leaves stage on an unsmoked digest also leaves `Smoke Stage` not green, and the tag fails closed.

- **To re-validate the same image:** use "Re-run failed jobs" on the merge run; jobs that succeeded keep their results, and the re-run jobs work on the digest already built
- **To rebuild:** "Re-run all jobs" rebuilds from the same commit; with a warm `buildcache` every layer is cached and the digest is byte-identical; a cache miss produces a new digest, which moves `{sha}` in dev and stage, and that attempt's own stage smoke must pass before the commit can be released
- **To ship a different image:** land a new commit; a new image belongs to a new `{sha}`; never retag a digest by hand

Promote a release only from a commit whose merge run's latest attempt is green.

### Registry cleanup

The cleanup policies in `terraform/bootstrap/module/gcp/main.tf` decide how long a tagged image stays available. Retention values are set per environment in each bootstrap root's `terraform.tfvars`.

- **Untagged images are deleted.** A digest that loses its last tag, like the previous image when a rebuild moves `{sha}`, is removed.
- **Tagged images age out too.** The general retention policy deletes images older than `registry_cleanup_general_retention_days`, tagged or not, unless a KEEP policy (`registry_cleanup_keep_count`, or the `buildcache` keep) protects them. Artifact Registry applies a KEEP policy over a DELETE policy when both match ([cleanup policies](https://docs.cloud.google.com/artifact-registry/docs/repositories/cleanup-policy)).
- **PR images expire separately** when `registry_cleanup_pr_retention_days` is set (dev only).

Two consequences follow. Stage `{sha}` must still exist when you promote, or `resolve-digest` fails and the release stops before promotion; a release tag can sit unpromoted only as long as stage retention keeps its image. And re-deploying an older prod digest from the registry works only while that digest is retained, so size prod retention to your rollback window.

## Reusable workflows

`cd.yml` calls each of these as a job. Each workflow's header says what it does and why; this section keeps what a caller needs.

**Caller constraints:** a job that calls a reusable workflow may not set `continue-on-error`, `env`, `steps` or `timeout-minutes`. Non-blocking behavior therefore has to be an input the called workflow honors by exiting 0 itself; `judge-eval.yml`'s `gating` input is the instance.

**Optional overrides:** a workflow that takes an optional override resolves `inputs.X || vars.X` once in the job-level `env:` block and references `${{ env.X }}` in its steps, like `IMAGE_NAME: ${{ inputs.image_name || vars.IMAGE_NAME }}` in `docker-build.yml`.

**Other reusable workflows:** `config-summary.yml`, `metadata-extract.yml`, `terraform-plan-apply.yml`, `smoke.yml` and `promotion-summary.yml` serve the orchestrator only; read their headers and inputs in the YAML.

### docker-build.yml

Builds the image for `linux/amd64` and pushes it with the given tags. [Public contract](../public-contract.md) covers its inputs and outputs.

**Inputs:**
- `environment` (required) - GitHub Environment whose registry receives the image
- `tags` (required) - newline-separated tag names; the first must be the commit SHA
- `push` (default `true`) - push the image; `false` builds only
- `image_name` (optional) - overrides `vars.IMAGE_NAME`, for subproject builds
- `context` (default `.`) - Docker build context path, for subproject builds

**Outputs:**
- `image_sha` - the first tag
- `digest` - the image digest (`sha256:...`)
- `digest_uri` - `registry/image@sha256:...`, the value Terraform deploys

### pull-and-promote.yml

Copies an image by digest into the next environment's registry under each target tag, and fails unless the digest is unchanged. [Public contract](../public-contract.md) covers its inputs and outputs.

**Inputs:**
- `source_environment` (required) - environment to copy from (dev or stage)
- `target_environment` (required) - environment to copy to (stage or prod)
- `source_digest` (required) - digest to copy (`sha256:...`)
- `target_tags` (required) - newline-separated tags to write in the target registry
- `image_name` (optional) - overrides `vars.IMAGE_NAME` for source and target alike, since an image keeps its name across environments

**Outputs:**
- `digest_uri` - the target registry's `registry/image@sha256:...`

### resolve-image-digest.yml

Looks up the digest behind an environment's `{sha}` tag. [Public contract](../public-contract.md) covers its inputs and outputs.

**Inputs:**
- `environment` (required) - environment whose registry holds the image
- `tags` (required) - newline-separated tags from `metadata-extract.yml`; the first (the commit SHA) is resolved
- `image_name` (optional) - overrides `vars.IMAGE_NAME`, for subproject lookups

**Outputs:**
- `digest` - the resolved digest (`sha256:...`)
- `image_sha` - the tag that was resolved
- `tags` - the input tags, passed through for promotion

### judge-eval.yml

Runs the LLM-as-judge behavioral gate (the `judge` marker in `tests/eval`) in-process against the checked-out agent, so it needs Vertex AI credentials but no deployed revision. `cd.yml` passes `environment: dev` in both modes, and `gating: true` only in production mode. Scoring and exit codes: [Agent evals](agent-evals.md).

**Swapping the eval body:** change what is scored by editing `tests/eval/data/` (the eval sets and their judge configs) and, for the file paths or run counts, the constants in `tests/eval/test_agent_eval.py`. The workflow takes no eval inputs, so there is nothing to override from the caller. To replace the eval framework entirely (deepeval, ragas or another), point the `judge-eval` job at a different reusable workflow; the gate interface is the job's name and conclusion, so `require-stage-success` needs no change as long as the job is still named `Judge Eval`.

### require-stage-success.yml

The tag-time gate upstream of `prod-promote`: it fails unless the tagged commit's merge run on `main` concluded `success` for `Apply Stage`, `Smoke Stage` and `Judge Eval`. Anything else, `skipped` included, fails closed, before the `prod-apply` approval. A behavioral regression reds the merge run after stage has already deployed, so it blocks the prod tag rather than reverting stage. Why job conclusions are enough to prove the promoted digest: [0010: Gate prod promotion on the tagged commit's stage success](../decisions/0010-gate-prod-promotion-on-stage-success.md).

**Tagging a commit that built no image:** a merge touching only `tests/eval/**` runs the judge gate and skips `build`, so its commit fails this gate: stage `{sha}` has no image to promote. Release a commit whose merge deployed and smoked stage; if the last merge before a release changed only eval data, tag the commit before it, or land a deployable change first.

**Adding environments:** an extra environment (test, perf and so on) joins the merge-run chain wherever its tier belongs, and the gate learns about it separately:

- **Placement:** a tier below stage sits between dev and stage; it promotes the same dev-built digest, and `stage-promote` gains `needs:` on its smoke job, so stage waits for it
- **Gate:** in `require-stage-success.yml`, add a `job_status "<Job Name>"` check for each job that must pass, next to the `Apply Stage`, `Smoke Stage` and `Judge Eval` checks, plus its `"no run"` default and its row in the summary table, so the prod tag fails closed until that environment is green

## Workflow scripts

Workflow logic beyond a few lines lives in root `scripts/`, where CI, Git hooks and people all run it; each script's header gives its usage, inputs and outcomes. Writing and testing rules: `scripts/AGENTS.md`.

- `scripts/check-ci-status.sh` - `ci.yml`'s `status` gate: fails unless every needed job succeeded or was skipped
- `scripts/check-pr-title.sh` - `conventional-pr.yml`'s `title` check and the `commit-msg` hook: fails a title that is not a Conventional Commit with an allowed type, or is misspelled
- `scripts/promotion-summary.sh` - the merge run's promotion summary (production mode); copies the promotion block from `docs/promoting.md`, its only source

## Standalone workflows

These run on their own triggers; `cd.yml` does not call them.

### ci.yml

Runs every pre-commit hook and the unit lane with coverage (`quality`), the Postgres integration lane (`integration`) and the deterministic agent eval (`agent-eval`). `integration` and `agent-eval` run only when code paths change, and skip on release-please pull requests, whose diff is a version bump on code `main` already tested.

**Branch protection:** require `status`, an always-run sentinel that fails unless every other job succeeded or was skipped. A new job gates merges once it is in the sentinel's `needs`, with no ruleset edit ([0006: Gate merges on one status job](../decisions/0006-gate-merges-on-one-status-job.md)).

### conventional-pr.yml

Checks the pull request title, which becomes the squash commit title and release-please's changelog entry, with `scripts/check-pr-title.sh`. A title edit reruns only this check, not CI.

**Branch protection:** require `title` alongside `status`. Branch protection matches checks by job name, so keep both names unique across workflows.

### release.yml

Runs release-please with a GitHub App token ([0019: Cut releases with release-please through an App token](../decisions/0019-cut-releases-with-release-please-through-an-app-token.md)), and skips until the App is set up. App setup: [GitHub setup](../github-setup.md#set-up-the-release-app). Release steps and the changelog mapping: [Release a version](../releasing.md).

### claude.yml and deploy-docs.yml

`claude.yml` runs the Claude pull request review and answers `@claude` requests ([Claude PR review](claude-pr-review.md)). `deploy-docs.yml` publishes this documentation site on merges that change it.

## What you see in a run

- **Job summaries:** each run's summary page shows the deployment mode and plan (`config`), the event, commit and image tags (`meta`), the build digest, each Terraform plan or apply with its deployed resources and a collapsible plan, smoke and judge results, and in production mode the promotion summary: for a tagged release commit, the version and the promotion block to paste; for a release commit not tagged yet, a warning naming [Promote to production: Promote a release](../promoting.md#promote-a-release)
- **Pull request comments:** each Terraform plan on a pull request posts a comment with the plan summary, init and validation results, and the full plan in collapsible sections

## Authentication

**Workload Identity Federation (WIF)** ([0002: Authenticate CI with Workload Identity Federation scoped to GitHub environments](../decisions/0002-authenticate-ci-with-environment-scoped-wif.md)):
- Keyless authentication (no service account keys)
- GitHub Actions requests OIDC token
- GCP validates against WIF provider
- Grants temporary credentials only to jobs from this repository that run under the environment's GitHub Environments

**IAM roles:** See `terraform/bootstrap/module/gcp/main.tf` for complete role list.

**Security:**
- Attribute condition on repository ID and GitHub Environment, so a job needs a matching `environment:` to authenticate ([Security posture](security-posture.md) Identity Layer)
- Minimal permissions (only required roles)
- Environment isolation (production mode, separate projects)
- Cross-project IAM is registry-scoped (not project-level)

## Action and hook pinning

Every external action in `.github/workflows/` is pinned to a full 40-character commit SHA, with the release it resolves to in a trailing comment:

```yaml
- uses: actions/checkout@<40-char-sha>  # vX.Y.Z
```

Remote pre-commit hooks follow the same rule. Each `rev` in `.pre-commit-config.yaml` is a commit SHA with a `# frozen:` comment, the format `pre-commit autoupdate --freeze` writes, and CI runs these hooks too:

```yaml
- repo: https://github.com/<owner>/<repo>
  rev: <40-char-sha>  # frozen: vX.Y.Z
```

**Why pin by SHA:** a tag like `@v6` is mutable. Its owner, or anyone who compromises the owner's account, can repoint it, and these workflows hold `id-token: write` and federate to GCP, so an action running in them can mint cloud credentials. A SHA pin also stops a new release from changing what CI runs with no diff in this repository. GitHub's [security hardening guide](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions#using-third-party-actions) recommends SHA pinning for this reason.

**Scope:** every action from another repository, `actions/*` and `google-github-actions/*` included. Local reusable-workflow calls (`uses: ./.github/workflows/*.yml`) stay unpinned because they resolve to the caller's own commit.

**Updates:** Dependabot (`.github/dependabot.yml`) opens PRs on each entry's schedule, one grouped PR per entry unless noted, through four ecosystems: `github-actions` bumps each action SHA and its version comment together, and `pre-commit` reads each hook's `# frozen:` comment to pick the next release tag, then rewrites the SHA and the comment. `uv` bumps Python packages in `uv.lock` (minor and patch updates in one grouped PR, each major in its own, widening the upper bound in `pyproject.toml`, OpenTelemetry version updates in their own grouped PR, and open security fixes in one PR outside the schedule, with `google-adk` excluded from every group so each ADK bump gets its own PR), and `terraform` bumps provider versions in `terraform/main` and, through a separate entry, the bootstrap roots ([Infrastructure: Upgrading provider lockfiles](../infrastructure.md#upgrading-provider-lockfiles)). All four use the same cooldown, the `exclude-newer` window in `pyproject.toml` plus one day, so actions, hooks and Python packages wait out the same release age before adoption (Dependabot counts whole days, so the same number could admit a release up to a day younger). Dependabot does not touch a `with:` input, so a `setup-uv` step's `version:` input stays put, held to `[tool.uv] required-version`.

**Adding an action or hook:** resolve the release tag to its commit and pin that, never a branch or a floating major tag. For a hook, `uv run pre-commit autoupdate --freeze --repo <url>` resolves and writes both. For an action, or to check a hook by hand, dereference an annotated tag object to its commit:

```bash
gh api repos/<owner>/<repo>/git/ref/tags/<tag> --jq '.object.type + " " + .object.sha'
# If the type is "tag", resolve the tag object to its commit
gh api repos/<owner>/<repo>/git/tags/<sha> --jq '.object.sha'
```

## Customization

### Change deployment mode

Edit `production_mode` in `.github/workflows/cd.yml`:

```yaml
jobs:
  config:
    uses: ./.github/workflows/config-summary.yml
    with:
      production_mode: true  # or false for dev-only
```

See [Deployment modes](deployment.md) for complete instructions.

### Add environment variables

**Runtime config** (LOG_LEVEL, SERVE_WEB_INTERFACE, etc.):
1. Edit the environment's entry in `terraform/main/env.tf`
2. Create PR
3. Merge PR → deploys via CI/CD (prod: on promotion)

**Infrastructure config** (CORS origins, etc.):
1. Edit `terraform/main/main.tf`
2. Create PR
3. Merge PR → deploys via CI/CD

See [Deployment modes](deployment.md) for runtime vs infrastructure distinction.

### Add build steps

Edit `.github/workflows/cd.yml` or reusable workflows:
- Code quality checks → Edit `ci.yml`
- Integration tests → Add job after `docker-build` in `cd.yml`
- Custom notifications → Add to orchestrator

### Subproject builds

The reusable workflows (`docker-build.yml`, `pull-and-promote.yml`, `resolve-image-digest.yml`) accept optional `image_name` and (for `docker-build.yml`) `context` overrides. This lets a single `cd.yml` orchestrate multiple images, like a primary app plus a sidecar/relay subproject under `relay/`.

**Pattern:** add a parallel `build-<name>` job per subproject in `cd.yml`, calling `docker-build.yml` with the subproject's `image_name` and `context`. Mirror with parallel promote/resolve jobs (same `image_name` override) and pass each resulting `digest_uri` through to `terraform-plan-apply.yml` as a new `TF_VAR_*` input.

**Path filters:** add the subproject's context path to the `changes` job's `deploy` filter and gate the new job on `needs.changes.outputs.deploy == 'true'` like `build`, or give the subproject its own filter output if it should build independently of the main app. Nothing to add at the trigger, which ignores documentation rather than allowlisting code, but confirm the new path is not swallowed by an existing `paths-ignore` entry.

**Sub-context `.dockerignore` gotcha:** Docker reads `.dockerignore` from the *context root*, not the repo root. When `context: relay`, the build sees `relay/.dockerignore` (if it exists) and ignores the project-root `.dockerignore`. Add a `<context>/.dockerignore` per subproject if you need exclusions.

**CI lane per subproject:** for code-quality coverage of a subproject, copy `ci.yml` to `ci-<name>.yml`, scope its `paths-filter` and step `working-directory` to the subdir, give the workflow a unique `name:`, and rename its `status` job to a unique name like `status-<name>`: a required check is matched by job name alone, so a second `status` job can't be told apart from `ci.yml`'s. Add that job name to `required_status_checks` in `.github/rulesets/main.json`, then re-apply the ruleset ([GitHub setup](../github-setup.md#apply-the-ruleset), or the dev bootstrap root when it manages the ruleset).

**No `registry` override:** the parameterization deliberately stops at `image_name` (and `context` for builds). `vars.ARTIFACT_REGISTRY_URI` embeds the per-env GCP project, and GitHub Environment vars resolve in the callee's env context (not the caller's), so a static input override would defeat per-env isolation and break cross-project promotion. Subprojects therefore land in the same per-env Artifact Registry as the main app, distinguished only by `image_name`. If a subproject genuinely needs a different per-env registry, define a new env-scoped GitHub var in bootstrap and consume it directly in a per-subproject reusable workflow rather than threading it through the existing inputs.

### Modify triggers

Edit the `paths-ignore` lists, kept identical, in `cd.yml`'s `on:` block, or add branches and tag patterns there. Adding a path to `paths-ignore` only stops runs from starting. To change what a run *does*, edit the `changes` job's `deploy` or `eval` filter; see [Path filtering](#cdyml-orchestrator). Never put a path in both, or the allowlist entry becomes unreachable.

← [Back to References](README.md) | [Documentation](../README.md)
