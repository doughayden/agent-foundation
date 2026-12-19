---
status: accepted
date: 2026-12-18
---

# 0014: Keep Artifact Registry tags mutable

Whether the Artifact Registry repositories enforce immutable tags.

## Context

Decided in #216, 2026-11-03.

Artifact Registry can make tags immutable, but the setting applies to a whole repository. The pipeline moves two tags on every build: `latest`, a convenience pointer no workflow reads, and `buildcache`, the BuildKit registry cache that most builds rely on to reuse layers.

Every deploy already consumes an immutable digest ([0003: Deploy and promote by image digest](0003-deploy-and-promote-by-image-digest.md)), `{sha}` is unique per commit, and `require-stage-success` proves the promoted digest is the one stage smoked ([0010: Gate prod promotion on the tagged commit's stage success](0010-gate-prod-promotion-on-stage-success.md)).

## Options

### Enforce immutable tags

- Good, because no tag can ever move to another digest
- Bad, because `latest` has to go and the build cache has to move off a registry tag, to the GitHub Actions cache or a separate mutable repository
- Bad, because a re-run that produces a new digest fails to push `{sha}`, so a new image always needs a new commit

### Keep tags mutable and deploy only by digest

- Good, because the registry build cache and `latest` keep working
- Good, because re-runs work as they do today
- Neutral, because a person with registry write access could still repoint a tag by hand

## Decision

Chosen option: "Keep tags mutable and deploy only by digest", because immutable tags would guarantee nothing the pipeline doesn't already guarantee, and enforcing them repository-wide would cost the build cache and `latest`.

## Consequences

- Good, because builds keep the registry layer cache
- Good, because re-running a merge run stays safe: a re-run that leaves stage on an unsmoked digest also leaves `Smoke Stage` unsuccessful, so the tag fails closed
- Bad, because the only remaining way to repoint `{sha}` is a manual registry push, which Artifact Registry IAM governs rather than the pipeline

## Sources

- [#216: image tagging strategy and immutable-tags decision](https://github.com/doughayden/agent-foundation/issues/216) and [PR #292](https://github.com/doughayden/agent-foundation/pull/292)
- `terraform/bootstrap/module/gcp/main.tf` (repository and cleanup policies), `.github/workflows/docker-build.yml` (`buildcache`)
- [Artifact Registry: immutable image tags](https://docs.cloud.google.com/artifact-registry/docs/docker/immutable-image-tags)
- [CI/CD workflows reference: Image tagging strategy](../references/cicd.md#image-tagging-strategy)

← [Back to Decisions](README.md) | [Documentation](../README.md)
