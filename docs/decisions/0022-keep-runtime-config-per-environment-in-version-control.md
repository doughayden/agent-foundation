---
status: accepted
date: 2026-12-18
---

# 0022: Keep runtime config per environment in version control

Where the Cloud Run service's tunable environment variables live, and how a consumer varies them by environment.

## Context

Decided in #371, 2026-11-16.

Four Cloud Run environment variables were set outside version control. The content-capture mode, which decides whether user content reaches telemetry, came from each bootstrap root's gitignored `terraform.tfvars` through a GitHub Environment Variable that bootstrap wrote. `LOG_LEVEL`, `SERVE_WEB_INTERFACE` and `ADK_SUPPRESS_EXPERIMENTAL_FEATURE_WARNINGS` were GitHub Environment Variables set by hand. Each reached Terraform as a `TF_VAR_*` line in `terraform-plan-apply.yml`.

None of these changes went through review or showed in a plan. A consumer who wanted any other variable in one environment only, like a ratio trace sampler in prod, had no supported path short of editing `run_app_env` in `main.tf`, a template-internal file with a high upstream-sync cost.

## Options

### GitHub Environment Variables or TF_VAR overrides

- Good, because a value changes without a commit
- Bad, because a change skips review and never shows in a plan
- Bad, because each new variable needs a Terraform variable, a workflow line and a settings-page step

### A per-environment locals map in terraform/main

- Good, because every deployed value is in the repository and changes through a pull request with a plan
- Good, because a consumer adds a variable to one environment by adding one map entry, in a file outside the template wiring
- Bad, because a toggle, even in dev, runs the full merge pipeline, since the file sits under the deploy path filter

## Decision

Chosen option: "A per-environment locals map in terraform/main", because runtime config that decides what reaches telemetry belongs under review like the rest of the infrastructure. `local.run_app_env_config` in `terraform/main/env.tf` holds each environment's variables, and Terraform merges the deploying environment's entry over the template wiring in `main.tf`; an entry wins over a wired key of the same name. The plan fails when an entry omits the capture mode or sets a value outside its four modes. `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` still follows from `NO_CONTENT`. The map holds plain values only; secrets stay out of it.

## Consequences

- Good, because every deployed value is versioned and reviewed, and a dev change shows in the pull request's plan
- Good, because `env.tf` is a consumer extension point, so per-environment variables no longer touch template internals
- Bad, because stage and prod changes first show in the merge run's plan and the promotion's prod plan, not the pull request's
- Bad, because a quick toggle costs a full merge pipeline: image build, the judge eval and, in production mode, the stage deploy

## Sources

- [#371](https://github.com/doughayden/agent-foundation/issues/371): current state, design and migration
- `run_app_env_config` in `terraform/main/env.tf`, `run_app_env` in `terraform/main/main.tf`
- [Environment variables: Deployed values](../environment-variables.md#deployed-values-cloud-run)

← [Back to Decisions](README.md) | [Documentation](../README.md)
