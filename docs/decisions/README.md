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

The forces at play: requirements, constraints, and facts observed in the system.

## Options

### Option title

- Good, because a point in its favor
- Neutral, because a point that neither helps nor hurts
- Bad, because a point against it

## Decision

Chosen option: "Option title", because the justification, stated plainly with the mechanism that makes it work.

## Consequences

- Good, because what the decision improves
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
- `deprecated by ADR-NNNN`: a later ADR reverses it and puts nothing in its place
- `superseded by ADR-NNNN`: a later ADR replaces it

A later ADR's Context opens with `Supersedes` or `Deprecates [ADR-NNNN](NNNN-slug.md).`, restating any part of the old decision that still holds.

## Records

Add an ADR's entry here in the same pull request as the ADR, and update the entry when the ADR's status changes. Keep entries in number order, as `- [NNNN: Title](NNNN-slug.md) (status): its one-line summary`.

- [0006: Gate merges on one status job](0006-gate-merges-on-one-status-job.md) (accepted): an always-run `status` job in `ci.yml` stands in for every CI job as the required check
- [0008: Split tests into lanes by runtime need](0008-split-tests-into-lanes-by-runtime-need.md) (accepted): unit, integration, smoke and eval lanes by directory, with a bare run limited to the unit lane
- [0009: Evaluate the agent with ADK's evaluator, in process](0009-evaluate-the-agent-with-adks-evaluator-in-process.md) (accepted): `AgentEvaluator` under pytest scores the full `App` for the pull request and merge gates
- [0013: Pin each toolchain version in one source](0013-pin-each-toolchain-version-in-one-source.md) (accepted): `.python-version` and an exact uv pin are the sources, parity tests check every copy, and `required-version` is a minor-series range
- [0019: Cut releases with release-please through an App token](0019-cut-releases-with-release-please-through-an-app-token.md) (accepted): release-please opens release pull requests with a GitHub App token so their required checks run
- [0020: Define the public contract as the semver API](0020-define-the-public-contract-as-the-semver-api.md) (accepted): a breaking change removes, renames or changes the meaning of a surface the contract covers
- [0024: Keep main protection manual, with an opt-in ruleset](0024-keep-main-protection-manual-with-an-opt-in-ruleset.md) (accepted): bootstrap manages the `main` ruleset only when a team opts in, and merges require an up-to-date branch

← [Back to Documentation](../README.md)
