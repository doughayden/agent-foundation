---
status: accepted
date: 2026-12-18
---

# 0003: Deploy and promote by image digest

How an image reaches Cloud Run in each environment: built once, then deployed and copied forward by its immutable digest.

## Context

Decided in #19, 2025-11-26 (deploy by digest), and #69, 2026-02-18 (promote between environments instead of rebuilding).

Deploys used to pass Terraform a tag, like `registry/image:{sha7}`. A tag is a mutable pointer: when a rebuild pushed a new image under the same tag, Terraform saw the same image reference and planned no change, so Cloud Run kept running the old digest. The v0.4.0 release showed it: the merge build and the tag build both carried the commit tag, and the second image never deployed. Base image security fixes and manual rebuilds need a rebuild to roll out.

Production mode added stage and prod. Each environment could build its own image from the same commit, or take the image an earlier environment already ran. Rebuilding per environment risks shipping bytes that differ from the ones that were tested: a moved base image, a new dependency resolution, a different timestamp.

## Options

### Deploy by tag, rebuild per environment

- Good, because tags are readable and each environment's workflow stands alone
- Bad, because a rebuild under an existing tag deploys nothing
- Bad, because stage and prod run images nobody tested in the environment before them

### Deploy by digest, rebuild per environment

- Good, because every new image creates a new Cloud Run revision
- Bad, because each environment still runs bytes that were never tested upstream

### Build once in dev, deploy by digest, copy the digest forward

- Good, because every deploy pins an exact image and every new image creates a new revision
- Good, because stage and prod run the same bytes dev and stage tested
- Good, because a promotion is a registry copy, with no dependency resolution or layer builds
- Neutral, because tracing a digest back to its commit needs a registry lookup

## Decision

Chosen option: "Build once in dev, deploy by digest, copy the digest forward", because a digest names one image's bytes, so it is the only reference that both triggers a rollout on every new image and proves two environments run the same image.

The merge run builds the image once, in dev. Terraform receives a digest URI (`registry/image@sha256:...`), so each Cloud Run revision pins a digest. Promotion copies that digest into the next environment's registry with `crane cp` under the same tags and fails unless the target digest equals the source digest. Nothing rebuilds after the merge build.

## Consequences

- Good, because a rebuild or a base image update always rolls out a new revision
- Good, because prod runs the digest stage deployed and smoked, which makes the tag-time stage check in [0010: Gate prod promotion on the tagged commit's stage success](0010-gate-prod-promotion-on-stage-success.md) sufficient
- Good, because promotion is fast and repeatable
- Bad, because a revision records the platform image digest inside the deployed OCI index, so matching a revision to a registry tag takes one more lookup ([Image digest resolution](../references/image-digest-resolution.md))
- Bad, because every environment's registry must keep the digest for as long as a release or rollback might need it

## Sources

- [#19: use image digest for Cloud Run deployments](https://github.com/doughayden/agent-foundation/issues/19) and [PR #20](https://github.com/doughayden/agent-foundation/pull/20)
- [PR #69: multi-environment deployment infrastructure](https://github.com/doughayden/agent-foundation/pull/69)
- `.github/workflows/docker-build.yml`, `.github/workflows/pull-and-promote.yml`, `.github/workflows/resolve-image-digest.yml`
- [CI/CD workflows reference: Build once, promote by digest](../references/cicd.md#build-once-promote-by-digest)

← [Back to Decisions](README.md) | [Documentation](../README.md)
