---
status: accepted
date: 2026-12-18
---

# 0002: Authenticate CI with Workload Identity Federation scoped to GitHub environments

How GitHub Actions jobs get Google Cloud credentials, and which jobs can get them for each project.

## Context

Decided in #12, 2025-11-25, which made CI/CD authenticate through Workload Identity Federation. #325, 2026-11-08 (issue #323), scoped each provider to the GitHub environments that deploy to its project.

Every CI/CD job that plans, applies, builds or promotes needs credentials for one environment's GCP project. Long-lived service account keys have to be stored as secrets, rotated and revoked, and anything that can read the secret holds the credential.

Before #325, each provider's `attribute_condition` checked only the repository. Any job in the repository with `id-token: write`, on any branch and with or without an `environment:`, could mint a token for the stage or prod provider. That included a compromised third-party action running inside a pull request job. GitHub adds the `environment` claim to a job's OIDC token only when the job passes that environment's deployment policy, so the claim can carry the same branch and tag rules the environments already enforce.

## Options

### Service account keys

- Good, because it works with any CI system
- Bad, because a JSON key is a long-lived secret to store, rotate and revoke
- Bad, because anything that can read the secret holds the credential

### Workload Identity Federation scoped to the repository

- Good, because no long-lived credential exists, and tokens expire with the job
- Bad, because any job in the repository can reach every environment's project, outside the deployment policies and the prod approval

### Workload Identity Federation scoped to GitHub environments

- Good, because a project accepts only tokens from jobs running under its own environments
- Good, because the environment's deployment policy, enforced by GitHub, decides which refs can reach each project
- Bad, because every job that authenticates must declare a matching `environment:`, or it fails before it runs
- Bad, because a private repository on GitHub Free enforces neither deployment policies nor rulesets, so there the condition narrows nothing beyond the environment name

## Decision

Chosen option: "Workload Identity Federation scoped to GitHub environments", because it removes stored credentials and lets GitHub's deployment policies decide which refs reach stage and prod.

Each provider's condition requires the repository ID, which survives renames and transfers, and an environment from that root's `github_environments` list: dev accepts `dev`, stage accepts `stage`, prod accepts `prod` and `prod-apply`. The `stage` environment accepts `main` and `prod-v*.*.*` tags; `prod` and `prod-apply` accept only `prod-v*.*.*` tags, which only repository admins can push. `dev` has no deployment policy, since pull request jobs plan against it.

## Consequences

- Good, because no service account key exists to leak
- Good, because a workflow on a branch, or a job without a matching `environment:`, cannot authenticate to stage or prod
- Bad, because dev stays reachable from any pull request job, so dev must hold no data or access that would matter if one were compromised
- Bad, because every environment admitted to a project gets that project's full role set ([0018: Split prod WIF roles between prod and prod-apply](0018-split-prod-wif-roles.md))

## Sources

- #12, #323, #325
- `terraform/bootstrap/module/gcp/main.tf` (provider, attribute mapping and condition), `terraform/bootstrap/{dev,stage,prod}/main.tf` (`github_environments`)
- [Security posture: Identity layer](../references/security-posture.md#identity-layer)
- [GitHub OIDC custom claims](https://docs.github.com/en/actions/reference/security/oidc#custom-claims-provided-by-github)
- [Workload Identity Federation attribute conditions](https://cloud.google.com/iam/docs/workload-identity-federation#conditions)

← [Back to Decisions](README.md) | [Documentation](../README.md)
