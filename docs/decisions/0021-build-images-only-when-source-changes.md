---
status: rejected
date: 2026-12-18
---

# 0021: Build images only when source paths change

Whether `cd.yml` skips the image build on merges that change no application source.

## Context

Decided in #160, 2026-11-15.

Every deployable merge builds and pushes an image, even when only `terraform/main/` or a workflow changed. The build takes about 25 seconds with cached layers, and every merge produces a new digest because `docker-build.yml` stamps the commit and creation time as image labels, so an infra-only merge still rolls out a new Cloud Run revision.

Skipping the build means passing Terraform an empty image and falling back to the deployed image recorded in remote state. That state is empty in common cases: after a teardown, when production mode is first enabled and stage has never deployed, on a consumer's first deploy, and after a failed first apply. The fallback then fails with "no non-null, non-empty-string arguments", which the teardowns in #248 showed.

## Options

### Build only when application paths change

- Good, because it saves about 25 seconds of CI per infra-only merge
- Good, because infra-only merges roll out no new revision and their plans show no image change
- Bad, because the build decision needs a per-environment check for a deployed image, with credentials for each environment's state, in a gate job that has none
- Bad, because empty-image handling has to run through dev, stage promotion, plan and apply, plus a graceful miss in the prod digest lookup
- Bad, because some `main` commits would have no SHA-tagged image, which prod promotion and image provenance tracing rely on

### Build on every deployable merge

- Good, because every `main` commit that changes deployable files has an image under its SHA
- Bad, because infra-only merges spend a build and roll out a revision with unchanged code

## Decision

Chosen option: "Build on every deployable merge", because the savings don't justify the pipeline complexity or the loss of a per-commit image.

## Consequences

- Good, because every promotable commit resolves to an image, and provenance lookups by commit keep working
- Bad, because each infra-only merge costs a build and a revision rollout
- Neutral, because if revision churn ever matters, dropping the per-commit labels would let unchanged source rebuild to the same digest, which is its own decision since it trades away image provenance metadata

## Sources

- [#160: conditional Docker builds based on changed paths](https://github.com/doughayden/agent-foundation/issues/160#issuecomment-6898687618) (closing comment)
- `terraform/main/main.tf` (`coalesce` fallback to the deployed image), `.github/workflows/docker-build.yml` (image labels)
- [0011: Filter paths in two layers: a trigger denylist and a job allowlist](0011-filter-paths-in-two-layers.md)

← [Back to Decisions](README.md) | [Documentation](../README.md)
