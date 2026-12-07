# Decisions

Architecture decision records (ADRs): what was decided, why, and what follows from it.

ADRs say why the system is built the way it is: the constraints, the options weighed, and what the choice costs. They let a newcomer, or an AI assistant in a fresh session, change the code without undoing a decision by accident.

The list of ADRs is in [Records](#records), at the end of this page.

## When to write one

Write an ADR when a change picks between real alternatives and the choice would be costly to reverse or would surprise someone reading the code later. Tooling defaults, naming and one-off fixes don't need one.

## How changes keep them current

Write or update an ADR in the pull request that makes the decision, not after the fact:

1. The pull request names each decision it makes, revises or reverses
2. It writes or updates the ADR and its entry in [Records](#records)
3. When later work verifies something an ADR left open, update the ADR with the finding and the date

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

Set `date` to the day the ADR last changed; Git keeps the earlier versions. Change `status` in the pull request that changes the decision:

- `proposed`: written down but not yet decided, like a choice waiting on a stakeholder's answer; the pull request that settles it sets the final status
- `accepted`: decided; write a new ADR as `accepted` in the pull request that makes the decision, and merging that pull request accepts it, so no follow-up commit changes the status
- `rejected`: considered and turned down; the record keeps the option from coming back without new facts
- `deprecated`: no longer applies, and nothing replaces it
- `superseded by ADR-NNNN`: a newer ADR replaces it, and the new ADR links back to this one in its Context

**Revising:** for a small correction or a new finding, edit the ADR in place and update `date`. When a new ADR replaces only part of an old one, the old one stays `accepted`, and each links to the other and names the part that changed.

## Records

Add or update an ADR's entry here in the same pull request as the ADR. Keep entries in number order, as `- [NNNN: Title](NNNN-slug.md) (status): its one-line summary`.

None yet.

← [Back to Documentation](../README.md)
