# GitHub setup

One-time setup that makes `main` require a reviewed pull request and passing CI, defaults the squash title to the pull request title, and gives release-please a GitHub App to open release pull requests.

`.github/rulesets/main.json` defines the rules, and `.github/CODEOWNERS` names the reviewers. Neither takes effect until a repo admin applies the ruleset on GitHub. The release workflow skips until an admin sets up the release App.

## What the ruleset enforces

- Every change to `main` goes through a pull request with an approval from a code owner, and a new push dismisses earlier approvals
- The `status` check from CI and the `title` check from the Conventional PR workflow must pass, on a branch that is up to date with `main`
- Every commit on a pull request branch must be [signed and verified](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-signed-commits), or the pull request can't merge; GitHub signs the squash commit for you, and commits from GitHub App bots like Dependabot are signed automatically ([About commit signature verification](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification))
- Pull requests merge only by squash, and `main` rejects merge commits, so its history stays linear: one commit per pull request ([Require linear history](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-linear-history))
- Nobody can force-push to `main` or delete it
- Repository admins can bypass these rules only when merging a pull request, so a solo maintainer can still merge their own (`gh pr merge --squash --admin`), but nobody can push straight to `main`

## Apply the ruleset

> [!IMPORTANT]
> Rulesets work on public repos on every GitHub plan, but on private repos only with GitHub Pro, Team or Enterprise Cloud. See [About rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets).

1. Push the project to GitHub, and sign in to the [GitHub CLI](https://cli.github.com/) as an admin of that repo:

    ```bash
    gh auth status
    ```

2. From the project directory, confirm which repo `gh` targets:

    ```bash
    gh repo view --json nameWithOwner --jq .nameWithOwner
    ```

3. See which rules already apply to `main`, from this repo or from its organization or enterprise. Run the command as written: `gh api` [replaces `{owner}` and `{repo}`](https://cli.github.com/manual/gh_api) with the repo from step 2.

    ```bash
    gh api 'repos/{owner}/{repo}/rules/branches/main?per_page=100' --paginate --jq '.[] | .type + " (" + .ruleset_source_type + ") " + (.parameters // {} | tojson)'
    ```

    No output means no ruleset applies yet. If the list already shows every rule in `main.json` with the source `Repository`, the ruleset is in place: skip step 4. Rules from every level stack, and the strictest applies ([About rule layering](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets#about-rule-layering)), so this ruleset never loosens an organization's rules. Compare the parameters, not just the rule names: a `pull_request` rule with no code owner review doesn't cover that rule here. A `required_status_checks` rule naming a check that no job in a pull request workflow here reports blocks every pull request, because that check never runs on one. A job reports its `name:`, or its job ID when it has none. If you aren't an admin of the repo, ask whoever manages its rulesets to add the rules from [What the ruleset enforces](#what-the-ruleset-enforces) that the list lacks.

4. Create the ruleset:

    ```bash
    gh api repos/{owner}/{repo}/rulesets --input .github/rulesets/main.json
    ```

5. Open the repo's **Settings → Rules → Rulesets** page and check that the `main` ruleset is active.

To change the rules later, edit `main.json` and update the existing ruleset; running step 4 again fails because the name `main` is taken. Take the ID from `gh api repos/{owner}/{repo}/rulesets`, then:

```bash
gh api --method PUT repos/{owner}/{repo}/rulesets/<id> --input .github/rulesets/main.json
```

[Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) covers the same steps in the GitHub web UI.

## Default the squash title to the PR title

The `title` check validates the pull request title, and release-please reads the squash commit title to pick the next version and changelog entry. By default GitHub fills in the squash title from the commit when a pull request has one commit, which can differ from the checked title. Make the merge dialog default to the pull request title, and keep the default body of commit messages. First see the current values:

```bash
gh api repos/{owner}/{repo} --jq '{squash_merge_commit_title, squash_merge_commit_message}'
```

Then set them:

```bash
gh api --method PATCH repos/{owner}/{repo} -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=COMMIT_MESSAGES
```

The same setting is under **Settings → General → Pull Requests → Allow squash merging → Default commit message** ([Configuring commit squashing](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-squashing-for-pull-requests), [Update a repository](https://docs.github.com/en/rest/repos/repos#update-a-repository)).

## Choose the code owners

`.github/CODEOWNERS` names who can give the approval that unblocks a merge. A single line like this makes one owner responsible for every file:

```text
* @your-username
```

Anyone with access to the repo can still review and comment; only a code owner's approval counts toward merging. To change who approves, edit that line:

- **A team:** `* @your-org/your-team`, so any member can approve; the team needs write access to the repo
- **Several people:** `* @alice @bob`, so either one can approve
- **Per path:** add lines like `docs/ @your-org/writers` below the `*` line; the last matching line wins

Each owner needs write access to the repo. To check the file for unknown owners and syntax errors after pushing it, run `gh api repos/{owner}/{repo}/codeowners/errors` ([List CODEOWNERS errors](https://docs.github.com/en/rest/repos/repos#list-codeowners-errors)). See [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) for the full syntax.

## Required checks

The ruleset requires two checks, one per workflow:

- **`status`:** a job in `.github/workflows/ci.yml` that waits for every other CI job, then runs `scripts/check-ci-status.sh`, which fails if any of them failed or was cancelled; a skipped job passes
- **`title`:** the Conventional PR workflow (`.github/workflows/conventional-pr.yml`) runs `scripts/check-pr-title.sh` on the pull request title, checking its Conventional Commits format and spelling; it reruns when the title or description is edited, without rerunning CI

When you add a CI job, add it to the `status` job's `needs` list; the ruleset stays unchanged, and the pin-parity tests fail until the job is listed. GitHub matches a required check by its job name, so keep each one unique across workflows.

## Set up the release App

release-please needs a GitHub App token instead of the default `GITHUB_TOKEN`: a pull request opened or updated with `GITHUB_TOKEN` starts no workflow runs, so the release pull request's required checks never report and it can never merge ([release-please-action: Other Actions on Release Please PRs](https://github.com/googleapis/release-please-action#other-actions-on-release-please-prs)). An App token is short-lived and not tied to a person. Until the App is set up, the release job skips ([Release a version](releasing.md)).

Register the App, then store its Client ID and private key, following [create-github-app-token: Usage](https://github.com/actions/create-github-app-token#usage). This repo needs these settings:

1. **Repository permissions:** Contents, Issues and Pull requests, all Read and write. Metadata sets itself to Read-only. Leave every other permission at No access.
2. **Webhook:** uncheck Active. The App only mints tokens.
3. **Installation:** choose "Only on this account", create the App, then open Install App and install it on this repository only. Registering the App is not enough: the token request fails until the App is installed.
4. **Variable and secret:** store the Client ID (it starts with `Iv`; the numeric App ID is a different value) and a generated private key under the names `release.yml` reads:
    ```bash
    gh variable set RELEASE_APP_CLIENT_ID --body "<client-id>"
    gh secret set RELEASE_APP_PRIVATE_KEY < <downloaded-key>.pem
    ```
    Delete the downloaded `.pem` file afterwards. GitHub generates a new key whenever you need one.
5. **Immutable releases:** enable them in Settings → General → Releases, or run:
    ```bash
    gh api -X PUT repos/<owner>/<repo>/immutable-releases
    ```

The workflow reads only that variable and secret, so any App that can write to this repo works, like one App shared across an organization. The App makes the release pull request's commits through the API, and GitHub signs and verifies them, so they pass the ruleset's signed-commit rule ([Signature verification for bots](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification#signature-verification-for-bots)).

← [Back to Documentation](README.md)
