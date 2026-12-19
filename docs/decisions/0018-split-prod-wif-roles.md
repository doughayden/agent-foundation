---
status: rejected
date: 2026-12-18
---

# 0018: Split prod WIF roles between prod and prod-apply

Whether jobs that run before the prod approval should hold fewer roles than the apply job.

## Context

Decided in #326, 2026-11-08, closed as not planned.

The prod Workload Identity Federation provider admits the `prod` and `prod-apply` GitHub environments ([0002: Authenticate CI with Workload Identity Federation scoped to GitHub environments](0002-authenticate-ci-with-environment-scoped-wif.md)), and both get the same role set. So `prod` jobs that run before the `prod-apply` approval (promote, plan, smoke) hold the same write roles as the apply job, including Cloud Run admin and project IAM admin.

Only repository admins can push the `prod-v*` tags that start a prod run, and admins can bypass the `prod-apply` approval.

## Options

### Split the roles

Bind write roles only to `prod-apply`, and give `prod` registry write for promotion, read roles for the plan, state bucket access and token creation on the smoke invoker.

- Good, because a `prod` job could no longer deploy Cloud Run, change IAM or modify Cloud SQL
- Bad, because the plan job would need its own read roles to refresh state, adding role surface
- Bad, because every prod bootstrap and every `iam.tf` grant would need to target the right principal

### Keep one role set per project

- Good, because one principal set holds every prod grant
- Bad, because `prod` jobs hold write roles before the approval

## Decision

Rejected: keep one role set per project, because the split does not close the paths that matter.

The path it closes, an admin acting outside the approval, belongs to people who can already bypass it. The stronger case, a compromised dependency or action in a pre-approval `prod` job, stays open: `prod-apply` applies the plan artifact `prod-plan` uploads, and the reviewer approves from the summary `prod-plan` writes. A compromised plan job running under `prod` can pass a malicious plan with a clean summary, and the approved apply runs it. `prod-smoke` runs after the apply, so the approval never covered it.

## Consequences

- Good, because the prod bootstrap and grants keep one principal set
- Bad, because `prod` jobs hold the full prod role set before and after the approval, and the approval trusts the plan artifact; third-party actions and dependency changes deserve the same review as code that runs on prod credentials
- Bad, because closing the plan-artifact path means planning inside the approved job, which leaves the reviewer approving without a plan to read

## Sources

- #323, #326
- `terraform/bootstrap/module/gcp/main.tf`, `terraform/bootstrap/prod/main.tf`
- [Security posture: Identity layer](../references/security-posture.md#identity-layer)

← [Back to Decisions](README.md) | [Documentation](../README.md)
