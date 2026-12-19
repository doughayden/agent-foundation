---
status: accepted
date: 2026-12-18
---

# 0011: Filter paths in two layers: a trigger denylist and a job allowlist

How `cd.yml` decides whether a change starts a run, and what that run builds, deploys or evaluates.

## Context

Decided in #238, 2026-08-10.

`cd.yml` used a trigger `paths` allowlist of deployable content. It left out `tests/**`, so a merge that changed only eval data started no run, and the judge gate never scored the commit most likely to change what it asserts. That happened on a real merge that raised two judge thresholds.

The judge gate scores the checked-out source in-process and depends on no image or deploy job. `ci.yml` already had a working pattern: trigger broadly, then gate each job on a `dorny/paths-filter` output. `require-stage-success` reads one merge run per commit ([0010: Gate prod promotion on the tagged commit's stage success](0010-gate-prod-promotion-on-stage-success.md)), so every gate job has to stay in that single run. GitHub rejects `paths` and `paths-ignore` on the same event and does not apply path filters to tag pushes.

## Options

### Give the judge gate its own workflow and trigger

- Good, because eval-data changes never touch the deploy pipeline
- Bad, because `require-stage-success` would have to find the judge result in a second run

### Run the judge gate on pull requests instead of merges

- Good, because problems surface before merge
- Bad, because it puts a paid, nondeterministic model call on every pull request, which the merge-time gate exists to avoid

### Trigger denylist plus job allowlists in one workflow

- Good, because every gate job stays in one merge run
- Good, because it reuses the pattern `ci.yml` already ships
- Bad, because the two layers have rules of their own that someone has to keep

## Decision

Chosen option: "Trigger denylist plus job allowlists in one workflow", because each layer gets the polarity that fails safe for its job.

The trigger's `paths-ignore` denylist only decides whether a run starts: a path missing from it starts a run whose jobs skip. A `changes` job resolves two allowlists. `deploy` lists everything that lands in an image or the infrastructure running it, plus the reusable workflows `cd.yml` calls; `build` gates on it, and every deploy job needs `build`. `eval` is `deploy` plus `tests/eval/**` and `judge-eval.yml`; `judge-eval` gates on it. A path missing from `deploy` means no build, which is visible, where a denylist there would fail open and roll out unchanged source.

## Consequences

- Good, because an eval-data-only merge runs the judge gate and builds nothing
- Good, because a missed path costs at most a skipped run or a missing build, never an unwanted rollout
- Bad, because a path in both layers makes its allowlist entry unreachable, and the two `paths-ignore` lists must stay identical since workflow YAML rejects anchors
- Bad, because editing a reusable workflow that only runs on tags still builds and deploys dev, so that every `main` commit keeps an image to promote
- Neutral, because the `changes` checkout keeps its token: on push events `dorny/paths-filter` fetches the previous commit from origin, which needs auth in a private repository

## Sources

- [#238: judge gate does not run on eval-data-only merges](https://github.com/doughayden/agent-foundation/issues/238) and [PR #251](https://github.com/doughayden/agent-foundation/pull/251)
- `.github/workflows/cd.yml` (header and `changes` job)
- [GitHub workflow syntax: paths and paths-ignore](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushpull_requestpull_request_targetpathspaths-ignore)
- [dorny/paths-filter](https://github.com/dorny/paths-filter)

← [Back to Decisions](README.md) | [Documentation](../README.md)
