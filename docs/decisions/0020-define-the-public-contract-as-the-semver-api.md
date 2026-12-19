---
status: accepted
date: 2026-12-18
---

# 0020: Define the public contract as the semver API

What counts as a breaking change to the template.

## Context

Decided in #373, 2026-11-15 (PR #394).

The template manages an agent's lifecycle: build, test, evaluate, deploy, promote and observe it. The agent code in `src/` is a working example of those strategies, and every consumer replaces it. Consumers copy the template and pull later changes into their own repositories, so a change to a surface they rely on can break a deployment they already run.

release-please bumps the major version on any commit marked `!` or carrying a `BREAKING CHANGE:` footer, and every change planned after v1.0.0 was meant to ship within major 1. Without a written definition, whether a change breaks consumers would be a judgment call in each pull request.

## Options

### Version on every change to shipped code

- Good, because there is nothing extra to define
- Bad, because a change to the example agent, which every consumer replaces, would count as breaking
- Bad, because nothing says which changes a consumer has to act on

### Version on a documented contract of consumer-facing surfaces

- Good, because whether a change breaks consumers is a check against a list
- Good, because the example agent can change freely
- Bad, because the list has to stay current as surfaces are added

## Decision

Chosen option: "Version on a documented contract of consumer-facing surfaces", because a consumer's risk sits in the surfaces they configure, call or query, not in the example agent.

- `docs/public-contract.md` lists the covered surfaces: settings, runtime guarantees, telemetry, Terraform, GitHub configuration, the eval gate, and documented commands with their prerequisites
- A major release removes, renames or changes the meaning of a covered surface; a minor release adds to one or changes anything not covered; a patch release fixes a covered surface so it behaves as documented
- Agent code and the shipped eval cases are illustrative, so a change to them is never breaking
- A breaking change carries its migration steps in a `BREAKING CHANGE:` footer, which release-please copies into the release notes
- Each issue records a contract verdict, and a pull request that adds a covered surface adds it to the contract

## Consequences

- Good, because a breaking change is visible in the commit title before it merges
- Good, because consumers know which surfaces they can build on within a major version
- Bad, because an improvement that changes a covered surface waits for the next major version, like dropping Terraform for OpenTofu (#464) or running integration tests from a bare `uv run pytest` (#465)
- Bad, because the contract page needs an edit whenever a covered surface is added

## Sources

- #373, PR #394: the public contract
- [Public contract](../public-contract.md)
- [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html)

← [Back to Decisions](README.md) | [Documentation](../README.md)
