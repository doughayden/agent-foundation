# Contributing

How changes get planned, built and reviewed in this repo.

## Before you start

Set up the project and run the tests with [Getting started](docs/getting-started.md).

## Plan changes with OpenSpec

[Spec-driven changes](docs/spec-driven-changes.md) explains when a change needs an OpenSpec plan, how to set up your AI assistant, and the full propose, apply and archive loop.

## Branches and pull requests

- Name each branch `<type>/<name>`: the change's Conventional Commits type (see [Commits](#commits)), then a short kebab-case name for the change, like `feat/add-dark-mode` or `docs/fix-setup-typo`; never use a bare name like `add-dark-mode`
- Merge to `main` through a pull request; it needs a code owner's approval and passing `status` and `title` checks, once an admin applies the ruleset in [GitHub setup](docs/github-setup.md)
- Pull requests merge by squash, making the pull request title the commit title that sets the next version; in the merge dialog, replace the list of branch commits in the body with a short summary of the change

## Commits

- Title commits and pull requests as [Conventional Commits](https://www.conventionalcommits.org/), enforced by the `commit-msg` hook and the required `title` check; [Release a version](docs/releasing.md#changelog-and-commit-types) lists which types get a changelog entry
- Keep titles short and in the imperative ("Add lookup tool", not "Added lookup tool"); [git suggests 50 characters or fewer](https://git-scm.com/docs/git-commit#_discussion)
- Sign every commit, since `main` rejects pull requests with unsigned commits once an admin applies the ruleset in [GitHub setup](docs/github-setup.md); set up signing with [GitHub's commit signing guide](https://docs.github.com/en/authentication/managing-commit-signature-verification)

## Checks

- Run the tests before you push; the pre-commit hooks check the files on every commit, and CI repeats both ([Getting started: Run the checks](docs/getting-started.md#run-the-checks))
- Keep the unit lane at 100% coverage; [Getting started: Test](docs/getting-started.md#test) explains the unit, integration and smoke lanes
- Add each new CI job to the `status` job's `needs`, since `status` is CI's only check that `main` requires

> [!WARNING]
> Never commit `.env` files, credentials or keys. Anything committed stays in the Git history even after you delete it.

## Versions

`.python-version` sets the Python version, and CI's setup-uv step pins the exact uv. Other files repeat these pins, like the ruff and mypy targets and uv's `required-version` range in `pyproject.toml`. The pin-parity tests in `tests/unit/test_pinned_*.py` fail when a copy drifts, naming the copy to fix.

- To change Python or uv, edit the source pin, run the unit tests, and update every copy they name in the same commit
- When you pin a version in a new place, add a case to those tests
- Before moving uv to a new minor version, check that [Dependabot's own uv](https://github.com/dependabot/dependabot-core/blob/main/uv/Dockerfile) is on it; otherwise every `uv.lock` update fails, security fixes included
- Watch [uv's security advisories](https://github.com/astral-sh/uv/security/advisories), since Dependabot sends no alerts for uv itself

`requires-python` in `pyproject.toml` holds the same minor version as `.python-version` (`>=X.Y,<X.(Y+1)`), so uv refuses to run the project on any other Python.

## Docs and decisions

- Update the docs in the same pull request as the change, and add each new guide in `docs/` to [docs/README.md](docs/README.md)
- Record architecture decisions as ADRs in [Decisions](docs/decisions/README.md)
