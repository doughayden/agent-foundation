---
status: accepted
date: 2026-12-18
---

# 0017: Promote to prod with an admin-pushed prod-v tag, dev-only by default

How a release reaches prod, and why stage and prod are opt-in.

## Context

Decided in #319, 2026-11-07 (the `prod-v` promotion tag). The dev-only default dates from #69, 2026-02-18, which added stage, prod and image promotion behind the `production_mode` switch.

Most projects built from the template start as experiments, prototypes or internal tools. Three GCP projects, four GitHub environments and an approval gate cost money and setup time those projects don't need yet. #69 kept one dev environment as the default and made the full dev, stage and prod pipeline an opt-in that a pull request turns on.

Production mode then deployed prod whenever a `v*` tag was pushed, and a ruleset let only admins create `v*` tags. Release automation (#318, #320) creates the `vX.Y.Z` tag the moment a release pull request merges, while stage is still deploying that same commit. With `v*` as the prod trigger, `require-stage-success` ([0010: Gate prod promotion on the tagged commit's stage success](0010-gate-prod-promotion-on-stage-success.md)) would fail closed on every automated release tag, and the admin-only ruleset would reject a tag created by the release App.

## Options

### Keep `v*` as the prod trigger

- Good, because a release is one tag
- Bad, because release automation can't create the tag, or creates it before stage has passed
- Bad, because cutting a release and deploying prod become the same act

### Mark releases with `vX.Y.Z` and promote with a separate admin-only `prod-vX.Y.Z` tag

- Good, because release automation owns `v*` and deploys nothing with it
- Good, because only a repository admin can start a prod promotion, and only after the release commit's stage run is green
- Bad, because a production release takes two tags on one commit

## Decision

Chosen option: "Mark releases with `vX.Y.Z` and promote with a separate admin-only `prod-vX.Y.Z` tag", because it separates recording a release from deploying it, and keeps the prod decision with an admin.

Dev-only mode stays the default: merges deploy dev, and no tag starts a deployment. In production mode, merges deploy dev and stage, and a `prod-vX.Y.Z` tag on the commit the `vX.Y.Z` release tag marks starts `require-stage-success`, promotion and the approval-gated prod apply. The prod bootstrap root creates a ruleset that lets only admins create, move or delete `prod-v*` tags, and restricts the `prod` and `prod-apply` environments to `prod-v*.*.*` tags, so an older `v*` tag can't reach prod credentials.

## Consequences

- Good, because a new project deploys with one GCP project and no approval gates, and turns on stage and prod when it needs them
- Good, because release automation and prod promotion work independently
- Good, because tag protection lives only in the prod bootstrap root, where a tag can start a deployment
- Bad, because the promotion run's metadata step has to name images by the release tag, not the promotion tag, when both sit on one commit

## Sources

- [#319: promote to prod with prod-v tags](https://github.com/doughayden/agent-foundation/issues/319) and [PR #321](https://github.com/doughayden/agent-foundation/pull/321)
- [PR #69: multi-environment deployment infrastructure](https://github.com/doughayden/agent-foundation/pull/69)
- `.github/workflows/cd.yml` (`config` job, tag trigger), `terraform/bootstrap/prod/main.tf` (tag ruleset, environment tag policies)
- [Deployment modes reference](../references/deployment.md)
- [GitHub: deployment branches and tags](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments#deployment-branches-and-tags)

← [Back to Decisions](README.md) | [Documentation](../README.md)
