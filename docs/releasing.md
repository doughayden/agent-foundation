# Release a version

Cut releases with release-please and ship hotfixes.

## How releases work

`.github/workflows/release.yml` runs [release-please](https://github.com/googleapis/release-please) on every push to `main`, using a token from a GitHub App you create once ([GitHub setup](github-setup.md#set-up-the-release-app)). Without the App, cut releases by hand ([Release without the App](#release-without-the-app)).

- **The release pull request:** release-please keeps one pull request open, titled like `chore(main): release X.Y.Z`, and updates it on every push to `main`; it sets the version in `pyproject.toml`, `uv.lock` and `.release-please-manifest.json`, adds the version's entries to `CHANGELOG.md`, and takes the place of an `[Unreleased]` changelog section, so open it to see what the next release contains
- **The version:** release-please reads the [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) titles merged since the last release; a `fix` bumps the patch version, a `feat` the minor version, and a breaking change the major version, except that before 1.0.0 a breaking change bumps the minor version instead (`bump-minor-pre-major` in `release-please-config.json`)
- **The first release:** with no release tag yet, release-please treats the version in `.release-please-manifest.json` as the last release, so the first release is the next version after it
- **Merging it:** release-please tags `vX.Y.Z` on the squash commit and publishes a GitHub Release with the same notes, immutable once enabled in [GitHub setup](github-setup.md#set-up-the-release-app)
- **Publishing to PyPI:** releases stop at the GitHub Release; before you add a publish step, consider how the `requires-python` ceiling in `pyproject.toml` affects installs on newer Python ([Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/), [uv resolution docs](https://docs.astral.sh/uv/concepts/resolution/))
- **`uv.lock`:** release-please bumps `version` in `pyproject.toml` but not the project's own entry in `uv.lock`, which would fail `uv sync --locked`; an `extra-files` TOML entry in `release-please-config.json` bumps that one version line in the same commit, the workaround from [release-please#2561](https://github.com/googleapis/release-please/issues/2561), until [release-please#2693](https://github.com/googleapis/release-please/pull/2693) ships and the Python strategy does this itself

Configuration lives in `release-please-config.json` (release type, changelog sections, `uv.lock` entry) and `.release-please-manifest.json` (the last released version). The pin-parity tests fail when either one drifts from `pyproject.toml`.

## Cut a release

1. Open the release pull request (label `autorelease: pending`) and review the version and changelog entries.
2. Wait for its required checks, then squash-merge it. The release pull request is generated, so skip editing its title or body: release-please rewrites both on the next push to `main`, and an edit made just before merging becomes the release notes but never reaches `CHANGELOG.md`. Change an entry with an override instead ([Correct a merged entry](#changelog-and-commit-types)).
3. The `Release` workflow run on the merge commit tags `vX.Y.Z`, publishes the GitHub Release, and relabels the pull request `autorelease: tagged`.

## Hotfixes

Ship the fix as a new patch release:

1. Revert or fix on a branch and open a pull request:
   ```bash
   git fetch origin main
   git checkout -b fix/revert-bad-change origin/main
   git revert --no-edit <bad-commit>
   git commit --amend -m "fix: revert <bad change>"
   git push origin fix/revert-bad-change
   gh pr create --fill
   ```
   Retitle the revert commit: `git revert` and the GitHub Revert button both title it `Revert "..."`, which is not a Conventional Commit, so release-please skips it and the fix never releases. Until the repo defaults squash titles to the PR title, a one-commit pull request squash-merges under the commit's title, not the pull request's.
2. Merge it after approval. release-please updates the release pull request: a patch version, or a minor version if `feat` commits are already waiting on `main`.
3. Merge the release pull request ([Cut a release](#cut-a-release)).

## Changelog and commit types

release-please writes one changelog entry per commit on `main`, using its title. This project squash-merges every pull request, so that is the squash commit title: the PR title once the repo defaults to it (before then, a one-commit pull request takes the commit's title), and whatever the person merging types last. That final title decides the entry, its section and the version bump.

The required `title` check (`.github/workflows/conventional-pr.yml`) fails a pull request title that isn't a Conventional Commit with one of the types `scripts/check-pr-title.sh` allows, or that has a spelling error. Editing the title reruns only that check, not CI. The `commit-msg` hook runs the same script on each local commit message, so a single-commit pull request starts with a valid title; it lets git's own `fixup!`, `squash!` and `Revert "` messages through, which the `title` check still rejects as a pull request title.

| Commit type | Changelog section |
|---|---|
| `feat` | Added |
| `perf`, `ci`, `test` | Changed |
| `revert` | Removed |
| `fix` | Fixed |
| Any other type (`build`, `docs`, `chore`, `refactor`, `style`) | Not listed |

The mapping is `changelog-sections` in `release-please-config.json`; a type it does not list gets no entry. Documentation ships with the change it describes, so that change's entry covers it. When every commit since the last release is unlisted, release-please opens no release pull request. Every listed type cuts a release: anything other than a `feat` or a breaking change bumps the patch version, so a `test` or `ci` commit alone opens a patch release ([release-please default versioning](https://github.com/googleapis/release-please/blob/main/src/versioning-strategies/default.ts)).

- **Dependency bumps:** Dependabot titles Python security fixes `fix(deps): ...`, so they get an entry and a release, and every other bump `chore(deps): ...`, which gets no entry and ships with the next release (`commit-message` in `.github/dependabot.yml`). Merge them under the title Dependabot gives them.
- **Breaking changes:** a `!` after the type or scope (`feat!:`, `feat(api)!:`) or a `BREAKING CHANGE:` footer adds the change to a breaking-changes section at the top of the version's notes, with the footer text as the description. Put the migration steps in that footer.
- **Correct a merged entry:** edit the merged pull request's body and add a `BEGIN_COMMIT_OVERRIDE` block with the replacement commit messages, then re-run the latest `Release` workflow run (Actions tab) to rebuild the release pull request. This also fixes a release pull request whose `CHANGELOG.md` fails a spelling or whitespace hook because of a typo in a merged title ([release-please: How can I fix release notes?](https://github.com/googleapis/release-please#how-can-i-fix-release-notes)).
- **Never write the override marker in a pull request body:** release-please treats the marker anywhere in a merged pull request's body as an override, even inside a sentence or code span, and replaces that pull request's commit with the text after it. Prose rarely parses as a commit, so the pull request silently loses its entry and its version bump. Describe it as "the commit override marker" instead. To fix a merged body, remove the marker or reword around it, then re-run the latest `Release` workflow run ([release-please `preprocessCommitMessage`](https://github.com/googleapis/release-please/blob/main/src/commit.ts)).
- **Choose the version:** a `Release-As: X.Y.Z` footer on a commit merged to `main` makes the next release that version ([release-please: How do I change the version number?](https://github.com/googleapis/release-please#how-do-i-change-the-version-number)).

## Release without the App

Without `RELEASE_APP_CLIENT_ID`, the release job is skipped: a consumer without the App sees no failed runs and gets no releases. Cut the release by hand:

1. In a pull request, set `version` in `pyproject.toml` and `.release-please-manifest.json`, run `uv lock`, and add the version's entries to `CHANGELOG.md`. Keeping the manifest current lets release-please continue from this version if you install the App later.
2. Merge it, then look up the version and the merge commit from the manifest on `main`, and check that the printed commit is your release pull request:
   ```bash
   git fetch origin main
   VERSION=v$(git show origin/main:.release-please-manifest.json | jq -r '."."')
   COMMIT=$(git log -1 --format=%H origin/main -- .release-please-manifest.json)
   git --no-pager log -1 --format="Release ${VERSION}: %h %s" "${COMMIT}"
   ```
3. Tag the commit and push the tag in the same shell:
   ```bash
   git tag -a "${VERSION}" "${COMMIT}" -m "Release ${VERSION}"
   git push origin "${VERSION}"
   ```

← [Back to Documentation](README.md)
