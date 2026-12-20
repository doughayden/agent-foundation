# AGENTS.md: GitHub

Rules for `.github/`: workflows, Dependabot, CODEOWNERS and the `main` ruleset.

**Template Internals:** the workflows are upstream-owned; customizing them raises upstream-sync cost. Cross-cutting rules live in the root `AGENTS.md`.

## Workflow patterns

- A header comment above `name:` on every workflow: what it does, why it is shaped that way, any invariant that breaks silently, and a pointer to its guide; an inline comment says why one line is unusual, never what it does; change the header with the workflow
- Least-privilege `permissions:` at the top of each workflow (`{}` when no job needs any); grant more per job
- A `concurrency:` group on every top-level workflow whose newer run supersedes an older one; leave it off where each run answers its own event, since a group cancels or drops queued runs
- `workflows/claude.yml` has no group: each run answers its own request (its header)
- `timeout-minutes` on every job, with a trailing `# Typical run: ...` comment
- `persist-credentials: false` on every checkout, unless a later step uses the checkout token (a docs deploy that pushes to `gh-pages`, or `dorny/paths-filter` fetching the pushed range from origin, which needs auth in a private repo), with the reason in the workflow header
- Run each test lane that gates pull requests, other than the default run, as its own `workflows/ci.yml` job (`uv run pytest tests/<lane>`), added with the lane's first test, since pytest exits 5 on an empty lane
- `release.yml` skips until the release App's variable exists (`docs/github-setup.md`)
- Optional overrides resolve `inputs.X || vars.X` once in job-level `env:` and steps read `${{ env.X }}`
- Summary steps stream and capture in one pass: `cmd | tee "$FILE"` and `${PIPESTATUS[0]}` for the command's exit code; export context to shell variables first, check for empty outputs before rendering (`workflows/judge-eval.yml`)
- **Auth:** WIF, no SA keys; bootstrap creates the GitHub Variables (`docs/references/cicd.md` GitHub variables); **every job that authenticates to GCP MUST declare `environment:`**: each provider accepts only its own environments' tokens (`github_environments` in each bootstrap root), and the environment's deployment policy MUST allow the job's ref (patterns in `terraform/bootstrap/{stage,prod}/main.tf`), or the job fails before it runs
- **NEVER set a Terraform or Python version literal in a workflow** (pins and parity tests: root `AGENTS.md` Workflow)

## Orchestration

`workflows/cd.yml` orchestrates the reusable workflows; job graphs in `docs/references/cicd.md` Workflow flows.

- **Deploy by immutable digest** (not tag) so every deploy creates a new Cloud Run revision
- **A reusable-workflow caller job may not use `continue-on-error`** (nor `env`/`steps`/`timeout-minutes`): non-blocking behavior is an input the callee honors by exiting 0 (`judge-eval.yml` `gating`)
- **Path filters** (`cd.yml` header): trigger `paths-ignore` DENYLIST + `changes` job ALLOWLIST; **never invert the allowlist**; **every `paths-ignore` entry MUST be absent from both filters**; **every reusable workflow `cd.yml` calls (except `judge-eval.yml`, which belongs only to `eval`) and every `scripts/` file they run MUST be listed in `deploy`**; **keep `'*.md'` root-only**
- **Terraform concurrency lives on the `terraform` job, never the workflow** (`terraform-plan-apply.yml` header)
- **No `registry` input override** (`docker-build.yml` header)
- An eval-data-only merge builds nothing, so promoting it fails `require-stage-success` closed, which is correct; do not relax (`require-stage-success.yml` header)
- **`promotion-summary`'s `needs` MUST equal the jobs `require-stage-success` checks** (`promotion-summary.yml` header)

## Required checks

- `main` requires two checks: `status` (`workflows/ci.yml`) and `title` (`workflows/conventional-pr.yml`); a required check's job name must stay unique across workflows
- Add every new CI job, conditional or not, to the `status` job's `needs` in `workflows/ci.yml`, or it never gates a merge
- `status` runs with `if: always()`, so a failed or skipped job still reaches the gate and fails it
- `title` runs `scripts/check-pr-title.sh` (format, then codespell) on the PR title through `uv run --locked --only-dev`, rerunning on `edited` without rerunning CI; the `commit-msg` pre-commit hook runs the same script, so change the allowed types there once
- **Release-please PRs** (`release_pr`: bot author AND bot sender AND `release-please--` branch; never the branch alone, so a human push runs every check) skip every job gated on `release_pr`, like each lane job; the merge run is unchanged

## Release

`release.yml` runs release-please only, `permissions: {}`, every write through the App token. **Never switch it to `GITHUB_TOKEN`**: release PRs it opens start no workflows, so required checks never report. `claude.yml` skips PRs authored by bots (the review action refuses bot actors). `uv.lock` follows the version through `extra-files`, not a relock job; drop the entry once release-please ships googleapis/release-please#2693.

## Pins

- Pin every external action to a full commit SHA with a `  # vX.Y.Z` comment, `actions/*` included; local `./.github/workflows/` calls stay unpinned; **never a floating tag**
- Remote pre-commit hook revs pin the same way, with a `# frozen: vX.Y.Z` comment; Dependabot bumps both, titled `chore(deps): ...`
- `google-github-actions/*` pins the same way; how to resolve a pin: `docs/references/cicd.md` Action and hook pinning
- The uv version on setup-uv's `version:` line is a pinned copy: change it with `CONTRIBUTING.md` Versions
- The full uv bump procedure, including the setup-uv checksum-table check: `docs/development.md` uv version

## Scripts

- Move logic beyond a few lines out of `run:` blocks into the root `scripts/<name>.sh`, run as `bash scripts/<name>.sh`, with inputs through `env:` and a sparse checkout of only what it reads
- Writing and testing rules: `scripts/AGENTS.md`

## Lint

- actionlint runs only as a pre-commit hook, its `rev` the single pin; no separate CI job
- Its shellcheck pass over `run:` blocks uses `shellcheck-py` (`entry: uv run actionlint` puts it on `PATH`); **keep `shellcheck-py` in the dev group** or the pass skips silently
- **Every `run:` edit MUST stay actionlint-clean with shellcheck installed:** quote expansions, group consecutive appends; a `# shellcheck disable=` goes on one command with its reason, never file-wide
- The shellcheck hook lints `.sh` files
- `zizmor` is a separate surface: do NOT bolt it onto the actionlint hook (`docs/references/code-quality.md` Workflow lint and version pins)
- **Never add a separate CI step for a tool a hook already runs:** change the hook; CI's `quality` job runs every file hook (the `pre-commit` stage); the exception is a CI step that checks input only CI has, like the PR title

## Ruleset and owners

- `rulesets/main.json` defines `main`'s rules and `CODEOWNERS` names the reviewers; neither takes effect until an admin applies the ruleset (`docs/github-setup.md`)
- Or the dev bootstrap root applies `rulesets/main.json` through `github_repository_ruleset.main`, opt-in with `protect_main_branch` (`terraform/AGENTS.md` Bootstrap)
