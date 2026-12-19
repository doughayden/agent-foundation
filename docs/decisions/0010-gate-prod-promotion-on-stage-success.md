---
status: accepted
date: 2026-12-18
---

# 0010: Gate prod promotion on the tagged commit's stage success

What has to be true before a promotion tag can move an image into prod.

## Context

Decided in #211, 2026-06-21.

In production mode, prod deployed when an admin pushed a tag, behind the manual approval on the `prod-apply` environment. Nothing automated confirmed that the image about to reach prod had passed stage. A tag on a commit whose stage deploy or smoke test failed would still reach the approval prompt, and the reviewer had no signal in front of them.

The tag run shares its commit with the merge run that built and deployed the image, and it never rebuilds: it reads the digest behind stage `{sha}` and promotes it ([0003: Deploy and promote by image digest](0003-deploy-and-promote-by-image-digest.md)). After a run ends, the GitHub Actions API exposes each job's conclusion, not its outputs.

## Options

### Trust the tag and the approval

- Good, because nothing new to build or maintain
- Bad, because a reviewer can approve a commit that never passed stage

### Record the smoked digest and compare it at tag time

- Good, because it checks the promoted digest directly
- Bad, because it needs an artifact or registry record written at smoke time and read back later
- Bad, because it adds a moving part the promotion path already makes redundant

### Check the merge run's job conclusions

- Good, because it uses data the Actions API already keeps for every run
- Good, because it fails closed before any reviewer is prompted
- Neutral, because it relies on stage `{sha}` being written only by that commit's own merge-run attempts

## Decision

Chosen option: "Check the merge run's job conclusions", because a green stage smoke on the merge run's latest attempt already proves the digest stage `{sha}` resolves to is the one that was smoked.

`require-stage-success` runs on the tag event, upstream of `prod-promote` and the `prod-apply` approval. It finds the tagged commit's merge run on `main` (push events only, so the tag run itself is excluded) and requires `Apply Stage`, `Smoke Stage` and `Judge Eval` to have concluded `success`. A missing run or any other conclusion, `skipped` included, fails the tag run.

## Consequences

- Good, because a commit that failed stage, or a merge run whose latest attempt left stage on an unsmoked digest, can't reach prod
- Good, because the gate carries no agent-specific logic, so every consumer inherits it
- Bad, because a commit whose merge built no image, like an eval-data-only merge, can never be promoted; release a commit whose merge deployed and smoked stage instead
- Bad, because an out-of-band push that repoints stage `{sha}` would escape the gate; Artifact Registry IAM governs that path

## Sources

- [#211: require-stage-success tag-time prod gate](https://github.com/doughayden/agent-foundation/issues/211) and [PR #217](https://github.com/doughayden/agent-foundation/pull/217)
- `.github/workflows/require-stage-success.yml` (header)
- [CI/CD workflows reference: require-stage-success.yml](../references/cicd.md#require-stage-successyml)
- [GitHub REST API: workflow jobs](https://docs.github.com/en/rest/actions/workflow-jobs)

← [Back to Decisions](README.md) | [Documentation](../README.md)
