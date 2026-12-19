---
status: accepted
date: 2026-12-18
---

# 0001: Split Terraform into pre-bootstrap, bootstrap and main roots

How the template divides its infrastructure between one-time setup run by a person and deployment run by CI/CD.

## Context

Decided in #12, 2025-11-25, which split bootstrap from the main module. #94, 2026-02-28, added pre-bootstrap so bootstrap state could move to GCS.

The template needs two kinds of infrastructure. CI/CD needs an identity, a registry and GitHub configuration before any workflow can run, and creating those takes project-level permissions a pipeline should not hold. The application (Cloud Run, Cloud SQL, networking) changes with every merge and belongs in the pipeline. Both need remote state, and the state bucket has to exist before any root can use it.

Each environment lives in its own GCP project, so every one of these layers repeats per environment.

## Options

### One root

- Good, because there is one place to run and one state file per environment
- Bad, because CI/CD would need the permissions to create its own identity and registry
- Bad, because the root cannot store its state in a bucket it creates

### Bootstrap plus main

- Good, because the person who owns the project runs the privileged setup once, and CI/CD applies the application with a narrow role set
- Bad, because bootstrap state stays local, so only the person holding the file can re-run it

### Pre-bootstrap, bootstrap and main

- Good, because pre-bootstrap creates every environment's state bucket, so bootstrap and main both use remote state
- Good, because any authorized team member can re-run bootstrap from GCS state
- Neutral, because pre-bootstrap keeps local state, which is small and changes only when an environment is added
- Bad, because a first setup runs three roots in order

## Decision

Chosen option: "Pre-bootstrap, bootstrap and main", because it keeps privileged, rarely changing setup out of the pipeline while giving every root except the smallest one remote state.

- `terraform/bootstrap/pre/` creates one GCS state bucket per environment and keeps local state
- `terraform/bootstrap/{dev,stage,prod}/` creates Workload Identity Federation, Artifact Registry, GitHub environments and variables, and the promotion grants, run by an infrastructure owner
- `terraform/main/` deploys the application from CI/CD on every merge, reading its inputs from the GitHub variables bootstrap writes

Bootstrap stays frozen after setup. A consumer who needs another GCP API or another role for the CI/CD identity adds it in `terraform/main/services.tf` or `terraform/main/iam.tf` through a pull request, and CI/CD applies it on merge. Re-running bootstrap for each change would put an admin back in the path of every customization.

## Consequences

- Good, because the pipeline never holds the permissions to change its own identity or registry
- Good, because consumer customization flows through normal pull requests
- Bad, because `terraform/bootstrap/pre/terraform.tfstate` is local state that must not be lost
- Bad, because a role or API added to the bootstrap module instead of `services.tf` or `iam.tf` is never applied by CI/CD

## Sources

- #12, #94
- `terraform/bootstrap/pre/`, `terraform/bootstrap/module/gcp/main.tf`, `terraform/main/services.tf`, `terraform/main/iam.tf`
- [Bootstrap setup reference](../references/bootstrap.md)
- [Deployment modes: Terraform structure](../references/deployment.md#terraform-structure)

← [Back to Decisions](README.md) | [Documentation](../README.md)
