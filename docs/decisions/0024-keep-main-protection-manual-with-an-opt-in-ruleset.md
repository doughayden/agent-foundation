---
status: accepted
date: 2026-12-18
---

# 0024: Keep main protection manual, with an opt-in ruleset

Who manages the `main` branch rules, and why merges require an up-to-date branch.

## Context

Decided in #421, 2026-12-06 (PR #442).

Branch protection is repository-wide policy that varies by team: approval counts, required checks, bypass permissions and code owner enforcement. Terraform reverts manual changes on every apply, so a ruleset bootstrap always manages would override a team's own adjustments. Branch protection for `main` was therefore a manual step, and teams that wanted the documented protection as written clicked through it by hand, with nothing checking the result.

`cd.yml` deploys to dev on every merge to `main`, as its own workflow, without waiting for CI on the merged commit. The checks on a pull request are the last checks before that deploy. Two pull requests that each pass against an older `main` can still combine into a commit that fails, and without an up-to-date requirement that commit deploys.

## Options

### Bootstrap always manages the ruleset

- Good, because every repository gets the same protection in code
- Bad, because it overrides a team's own policy on every apply

### Manual protection only

- Good, because each team keeps full control
- Bad, because teams that want the documented protection repeat it by hand, and nothing checks it

### Manual by default, opt-in ruleset in bootstrap

- Good, because a team with its own policy changes nothing
- Good, because a team that adopts the documented protection declares it in code, and the next apply reverts drift from the GitHub UI
- Neutral, because the ruleset file also serves teams that apply it by hand

### Require branches to be up to date before merging

- Good, because the checks run against the combination of the branch and the current `main`, the state that deploys
- Bad, because every pull request updates from `main` before it merges, which serializes busy merge days

## Decision

Chosen option: "Manual by default, opt-in ruleset in bootstrap", with "Require branches to be up to date before merging", because teams keep their own policy unless they choose the documented one, and the up-to-date rule is the only check of the combined state before a merge deploys.

- `.github/rulesets/main.json` defines the ruleset, and an admin can apply it by hand with `gh api`
- `protect_main_branch` in the dev bootstrap root, the root every deployment mode applies, builds the same ruleset in Terraform; it defaults to `false` and stays that way
- The ruleset requires a pull request with one approval, code owner review and stale approvals dismissed on push; squash merges only; signed commits and linear history; the `status` and `title` checks on a branch that is up to date with `main`; and it blocks force pushes and deletion
- Repository admins can bypass the ruleset, which covers merging a batch of pull requests without updating each one

## Consequences

- Good, because the default bootstrap plan changes nothing for an existing consumer
- Good, because a team that opts in keeps its protection in version control
- Bad, because an opted-in team changes rules in `main.json` and applies, since the next apply reverts edits made in the GitHub UI
- Bad, because a rule type the Terraform resource doesn't map fails the plan, and a new setting inside a rule needs a matching attribute in the resource

## Sources

- #421, PR #442: the opt-in ruleset
- `.github/rulesets/main.json`, `terraform/bootstrap/dev/main.tf` (`github_repository_ruleset.main`), `.github/workflows/cd.yml`
- [About rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
- [Protection strategies reference](../references/protection-strategies.md)
- [GitHub setup](../github-setup.md)

← [Back to Decisions](README.md) | [Documentation](../README.md)
