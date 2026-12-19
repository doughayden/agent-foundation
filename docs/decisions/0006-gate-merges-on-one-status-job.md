---
status: accepted
date: 2026-12-18
---

# 0006: Gate merges on one status job

How `main` requires CI to pass when most CI work runs only on some changes.

## Context

Decided in #161, 2026-05-05 (PR #163), and refined in #424, 2026-12-07 (PR #447).

CI work is conditional: the integration and agent eval jobs run only when code paths change, and skip on release-please pull requests. GitHub treats the two ways a check can skip differently. A workflow skipped by path or branch filters leaves its required checks pending, which blocks the merge. A job skipped by an `if:` condition reports success ([Troubleshooting required status checks: Handling skipped but required checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks#handling-skipped-but-required-checks)).

Before #161, an orchestrator workflow (`required-checks.yml`) ran the path filter, called a reusable `code-quality.yml` and reported an aggregate status. Extending that to a subproject meant parameterizing the reusable workflow and adding another conditional call.

GitHub stores and matches a required check by job name alone. The checks list shows `CI / status`, but the ruleset holds `status`, so two workflows with a `status` job can't be told apart.

## Options

### Require every CI job

- Good, because each check names the work it gates
- Bad, because every new job needs a ruleset edit before it gates anything
- Bad, because a job in a workflow that path filters skip stays pending and blocks the merge

### Orchestrator workflow with a sentinel

- Good, because the sentinel always runs and reports
- Bad, because it adds a calling layer without adding capability
- Bad, because a subproject lane means new inputs on the reusable workflow and another call

### One workflow with an always-run status job

- Good, because the workflow that does the work also reports the result
- Good, because a subproject lane copies the file and changes its paths
- Neutral, because a new job must join the status job's `needs` to gate anything

## Decision

Chosen option: "One workflow with an always-run status job", because it keeps the required check name fixed while the jobs behind it change. `ci.yml` holds the `changes`, `quality`, `integration` and `agent-eval` jobs and a `status` job that `needs` all of them and runs with `if: always()`. `scripts/check-ci-status.sh` fails `status` unless every needed job succeeded or was skipped, so a job the path filter skipped passes and a failed or cancelled job fails the gate.

The ruleset requires checks by job name: `status` from CI and `title` from the Conventional PR workflow. A subproject lane copies `ci.yml` with a uniquely named status job, like `status-<name>`, and adds that name to `.github/rulesets/main.json`.

## Consequences

- Good, because adding a CI job changes one `needs` list and no ruleset
- Good, because the `status` and `title` names are stable enough for the public contract to cover them
- Bad, because a job left out of `status`'s `needs` never gates a merge, and nothing reports the omission
- Bad, because a path filter that wrongly skips a job passes the gate silently

## Sources

- #161, PR #163: one self-contained CI workflow with a status job
- #424, PR #447: required checks named by job
- `.github/workflows/ci.yml`, `scripts/check-ci-status.sh`, `.github/rulesets/main.json`
- [Troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)

← [Back to Decisions](README.md) | [Documentation](../README.md)
