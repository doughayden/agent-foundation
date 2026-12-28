# Decisions

Architecture decision records (ADRs): what was decided, why, and what follows from it.

ADRs say why the system is built the way it is: the constraints, the options weighed, and what the choice costs. They let a newcomer, or an AI assistant in a fresh session, change the code without undoing a decision by accident.

The list of ADRs is in [Records](#records), at the end of this page.

## When to write one

Write an ADR when a change picks between real alternatives and the choice would be costly to reverse or would surprise someone reading the code later. Tooling defaults, naming and one-off fixes don't need one.

## How to record decisions

Write the ADR in the pull request that makes the decision, not after the fact:

1. The pull request names each decision it makes, revises or reverses
2. It writes a new ADR for each one and adds its entry in [Records](#records)
3. For a revised or reversed decision, it sets the old ADR's status and updates the old entry in Records

## Accepted ADRs don't change

An accepted ADR keeps its text as written, so it shows what was known when the decision was made. Besides its status and typo fixes, add only dated entries under `## Updates`, after Sources:

```markdown
## Updates

- YYYY-MM-DD: a finding that leaves the decision standing, and what it means
```

## What an ADR states

An ADR explains one decision to a future developer who wasn't there. It says only as much as that takes, one or two pages at most ([Documenting Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)):

- Each fact that isn't common knowledge comes from something the reader can check: a linked source, the project's own code, issues, requirements or constraints, or behavior the team observed, with its date
- Options are only the alternatives the team actually weighed
- Consequences list everything the decision changes for the team or the project, whether good, bad or neutral
- A fact likely to go stale, like a price, stays out unless the decision rests on it, and then it carries its date
- The decision is clear without opening its links ([Maintain an architecture decision record](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record)), and it never rests on files or results the reader can't see

## Format

The format follows [Michael Nygard's template](https://github.com/architecture-decision-record/architecture-decision-record/tree/main/locales/en-001/templates/decision-record-template-by-michael-nygard) (Context, Decision, Consequences), with front matter for status and date and an Options section for the alternatives weighed, both from [MADR](https://adr.github.io/madr/). [Architecture Decision Record](https://github.com/architecture-decision-record/architecture-decision-record) collects these and other templates.

Name each file `NNNN-verb-phrase.md`, numbered in order and never reused. The slug is a lowercase imperative phrase naming the decision, like `0003-choose-database.md`:

````markdown
---
status: accepted
date: YYYY-MM-DD
---

# NNNN: Title stating the decision

One line on what this decision covers.

## Context

The forces at play, stated neutrally and with any conflict between them: requirements, constraints, and facts observed in the system.

## Options

### Option title

- Good, because a point in its favor
- Neutral, because a point that neither helps nor hurts
- Bad, because a point against it

## Decision

Chosen option: "Option title", because the justification, stated plainly with the mechanism that makes it work.

## Consequences

- Good, because what the decision improves
- Neutral, because what the decision changes without helping or hurting
- Bad, because what the decision costs
- Unverified: an open question, with what would settle it

## Sources

- Links to the docs, issues or code the decision rests on

← [Back to Decisions](README.md) | [Documentation](../README.md)
````

## Status and date

Set `date` to the day the ADR is accepted or rejected; it never changes.

- `proposed`: written down, but not yet agreed to; use it only when the decision waits on someone outside the pull request
- `accepted`: agreed to; write a new ADR as `accepted`, since merging its pull request is the agreement
- `rejected`: turned down, with the reason, so the option doesn't come back without new facts
- `superseded by ADR-NNNN`: a later ADR replaces or reverses it

A later ADR's Context opens with `Supersedes [ADR-NNNN](NNNN-slug.md).`, restating any part of the old decision that still holds.

## Records

Add an ADR's entry here in the same pull request as the ADR, and update the entry when the ADR's status changes. Keep entries in number order, as `- [NNNN: Title](NNNN-slug.md) (status): its one-line summary`.

- [0001: Split Terraform into pre-bootstrap, bootstrap and main roots](0001-split-terraform-into-three-roots.md) (accepted): privileged one-time setup stays out of CI/CD, and every root but pre-bootstrap uses remote state
- [0002: Authenticate CI with Workload Identity Federation scoped to GitHub environments](0002-authenticate-ci-with-environment-scoped-wif.md) (accepted): keyless CI credentials, and each project accepts only its own environments' jobs
- [0003: Deploy and promote by image digest](0003-deploy-and-promote-by-image-digest.md) (accepted): build once in dev, deploy every environment by digest and copy the digest forward instead of rebuilding
- [0004: Store sessions in Cloud SQL through DatabaseSessionService](0004-store-sessions-in-cloud-sql.md) (accepted): sessions live in Postgres, bounded on the server and open to standard tooling
- [0005: Keep Cloud SQL on private IP behind an IAP bastion](0005-keep-cloud-sql-on-private-ip.md) (accepted): no public database endpoint, with developer access through one IAP tunnel
- [0006: Gate merges on one status job](0006-gate-merges-on-one-status-job.md) (accepted): an always-run `status` job in `ci.yml` stands in for every CI job as the required check
- [0007: Expire sessions with a pg_cron DELETE sweep](0007-expire-sessions-with-a-pg-cron-sweep.md) (accepted): a daily database job bounds session growth with no application code or schema change
- [0008: Split tests into lanes by runtime need](0008-split-tests-into-lanes-by-runtime-need.md) (accepted): unit, integration, smoke and eval lanes by directory, with a bare run limited to the unit lane
- [0009: Evaluate the agent with ADK's evaluator, in process](0009-evaluate-the-agent-with-adks-evaluator-in-process.md) (accepted): `AgentEvaluator` under pytest scores the full `App` for the pull request and merge gates
- [0010: Gate prod promotion on the tagged commit's stage success](0010-gate-prod-promotion-on-stage-success.md) (accepted): a promotion tag fails closed unless the commit's merge run passed stage apply, stage smoke and the judge eval
- [0011: Filter paths in two layers: a trigger denylist and a job allowlist](0011-filter-paths-in-two-layers.md) (accepted): `paths-ignore` decides whether `cd.yml` runs, and the `changes` job's allowlists decide what it builds and evaluates
- [0012: Load settings with pydantic-settings, the shell winning over .env](0012-load-settings-with-pydantic-settings.md) (accepted): typed `ServerEnv` fields named after their variables, and one `load_dotenv` that never overrides a set variable
- [0013: Pin each toolchain version in one source](0013-pin-each-toolchain-version-in-one-source.md) (accepted): `.python-version` and an exact uv pin are the sources, parity tests check every copy, and `required-version` is a minor-series range
- [0014: Keep Artifact Registry tags mutable](0014-keep-registry-tags-mutable.md) (accepted): deploy only by digest and keep the registry build cache and `latest` instead of enforcing immutable tags
- [0015: Own the OpenTelemetry providers and keep user content off Cloud Run stdout](0015-own-the-opentelemetry-providers.md) (accepted): app-built providers exporting to the Telemetry API, a sampler that records every turn, and `LoggingPlugin` only off Cloud Run
- [0016: Split the Docker image into venv and source layers](0016-split-the-image-into-venv-and-source-layers.md) (accepted): no project install, so a source edit invalidates only the `src` layer
- [0017: Promote to prod with an admin-pushed prod-v tag, dev-only by default](0017-promote-to-prod-with-a-prod-v-tag.md) (accepted): `vX.Y.Z` marks a release, an admin-only `prod-vX.Y.Z` tag deploys it, and stage and prod are opt-in
- [0018: Split prod WIF roles between prod and prod-apply](0018-split-prod-wif-roles.md) (rejected): the split would not close the plan-artifact path, so prod keeps one role set
- [0019: Cut releases with release-please through an App token](0019-cut-releases-with-release-please-through-an-app-token.md) (accepted): release-please opens release pull requests with a GitHub App token so their required checks run
- [0020: Define the public contract as the semver API](0020-define-the-public-contract-as-the-semver-api.md) (accepted): a breaking change removes, renames or changes the meaning of a surface the contract covers
- [0021: Build images only when source paths change](0021-build-images-only-when-source-changes.md) (rejected): every deployable merge builds, so every promotable commit has an image
- [0022: Keep runtime config per environment in version control](0022-keep-runtime-config-per-environment-in-version-control.md) (accepted): Cloud Run variables per environment in `terraform/main/env.tf`, reviewed and planned like other infrastructure
- [0023: Make readiness depend on the database](0023-make-readiness-depend-on-the-database.md) (rejected): `/health` stays dependency-free, since database failures usually hit every instance at once
- [0024: Keep main protection manual, with an opt-in ruleset](0024-keep-main-protection-manual-with-an-opt-in-ruleset.md) (accepted): bootstrap manages the `main` ruleset only when a team opts in, and merges require an up-to-date branch
- [0025: Retrieve from an in-repo index built with LangChain, not Vertex AI Search](0025-retrieve-from-an-in-repo-index-with-langchain.md) (accepted): the example agent searches a Markdown corpus in the package through a plain function tool the evals can see
- [0026: Commit the precomputed knowledge base index, guarded by a fingerprint test](0026-commit-the-precomputed-index.md) (accepted): `uv run build-index` writes the embedded corpus into the package, and a unit test fails when it falls out of step

← [Back to Documentation](../README.md)
