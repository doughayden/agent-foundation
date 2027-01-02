# Promote to production

Promote a release to prod in production mode, roll back a bad deploy, and delete a release.

## How a release reaches prod

- **The release commit deploys like any merge:** merging the release pull request ([Release a version](releasing.md)) changes `pyproject.toml` and `uv.lock`, so it runs the normal merge pipeline (dev in dev-only mode, dev and stage in production mode); that merge run makes the release promotable, and in production mode its Promotion Summary prints the promotion block once stage and the judge eval pass
- **The `vX.Y.Z` tag deploys nothing:** prod deploys only when a repository admin pushes the promotion tag `prod-vX.Y.Z` on the commit the release tag marks ([0017: Promote to prod with an admin-pushed prod-v tag, dev-only by default](decisions/0017-promote-to-prod-with-a-prod-v-tag.md))
- **Releases cut by hand promote the same way:** without the release App ([Release a version: Release without the App](releasing.md#release-without-the-app)), the release pull request's merge still changes `pyproject.toml` and `uv.lock` and deploys stage, and the `vX.Y.Z` tag you push marks that commit; promote it once that merge run is green
- **Dev-only mode has no promotion:** dev deploys on every merge to `main`, and the release ends when release-please tags it

## Promote a release

> [!IMPORTANT]
> The approval gate needs reviewers: set `prod_apply_reviewer_users` or `prod_apply_reviewer_teams` in `terraform/bootstrap/prod/terraform.tfvars` and apply the prod bootstrap root. See [Protection strategies](references/protection-strategies.md#environment-protection-automated).

The release commit's merge run builds the release candidate: prod receives exactly the image digest that run built, deployed and smoked. Run acceptance testing (UAT) on that deployment after the release pull request merges and before you push the promotion tag, which serves as the sign-off. With the template's three environments, UAT runs against stage. If you add a test environment below stage, run UAT there instead and keep stage as a prod-like standby, with the test environment's jobs added to the prod gate ([CI/CD workflows: require-stage-success.yml](references/cicd.md#require-stage-successyml)). Testing an earlier merge doesn't cover the release: the release commit rebuilds the image with the new version, and the floating base image tag in the `Dockerfile` can pull a newer OS layer.

1. Wait for the release commit's merge run to pass `Apply Stage`, `Smoke Stage` and `Judge Eval`. A promotion pushed earlier fails `Require Stage Success` and needs a re-run once stage is green.
2. Paste this block as one piece. It looks up the latest release on `main`, prints its version, commit and GitHub tag page (with the release notes when a GitHub Release exists), and waits for you to type `y` before it tags and pushes (`--force` replaces stale local tags, which `git fetch` otherwise never overwrites). To promote a different release, replace the `$(git describe ...)` value with `vX.Y.Z` and keep the line's trailing `&&`, so a failed step still stops the block:
    ```bash
    {
      git fetch origin main --tags --force &&
      VERSION=$(git describe --tags --abbrev=0 --match 'v[0-9]*' origin/main) &&
      REPO_URL=$(gh repo view --json url --jq .url) &&
      git --no-pager log -1 --format="Promote ${VERSION} to prod: %h %s" "${VERSION}^{commit}" &&
      echo "Release: ${REPO_URL}/releases/tag/${VERSION}" &&
      printf 'Push prod-%s? [y/N] ' "${VERSION}" &&
      read -r REPLY </dev/tty &&
      if [ "${REPLY}" = "y" ]; then
        git tag -a "prod-${VERSION}" "${VERSION}^{commit}" -m "Promote ${VERSION} to prod" &&
        git push origin "prod-${VERSION}"
      else
        echo "Aborted: no tag created"
      fi
    }
    ```
    In production mode, the release commit's merge run shows this same block in its summary, pinned to that release. The braces make the shell read the whole block before running it, so the prompt waits for your answer instead of taking the next pasted line. Any answer other than `y` creates no tag. Push one promotion tag at a time: GitHub starts no workflow when more than three tags arrive in one push. The run fails at metadata extraction unless the tag has the form `prod-vX.Y.Z` and `vX.Y.Z` marks the same commit. Only commits that contain the `prod-v*` pipeline can be promoted; for an older build, use a Cloud Run traffic split ([Roll back](#roll-back))
3. Monitor the workflow: Actions tab → CD
4. **Approved reviewer:** Actions → prod-apply job → Review deployments → Approve
5. Verify the production deployment

A hotfix ships the same way: release it ([Release a version: Hotfixes](releasing.md#hotfixes)), then promote the new version.

## Roll back

Cloud Run traffic split, instant, requires GCP access:

```bash
# List revisions
gcloud run revisions list --service=<service> --region=<region>

# Route all traffic to the previous revision
gcloud run services update-traffic <service> \
  --to-revisions=<previous-revision>=100 \
  --region=<region>
```

Follow up with a hotfix release. The rollback decision tree is in [Troubleshooting](troubleshooting.md#rollback-strategies).

## Delete a release

With immutable releases on ([GitHub setup](github-setup.md#set-up-the-release-app)), a published release's tag cannot be moved or deleted while the release exists. To remove a release and its tag, delete the release first: the tag stays behind, and can then be deleted on its own.

> [!CAUTION]
> Deleting a release permanently discards its notes and assets. Once the tag is gone too, a promotion tag for that version fails `Extract Build Metadata`, since it needs the release tag.

```bash
gh release delete vX.Y.Z --yes
gh api -X DELETE repos/<owner>/<repo>/git/refs/tags/vX.Y.Z
```

← [Back to Documentation](README.md)
