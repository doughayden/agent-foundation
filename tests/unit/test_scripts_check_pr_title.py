"""PR titles and commit messages must be Conventional Commits with an allowed type."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts/check-pr-title.sh"
RELEASE_CONFIG = REPO_ROOT / "release-please-config.json"
# Deliberate typos for the spelling cases; the project's codespell skips these lines
TITLE_TYPO = "teh"  # codespell:ignore
BODY_TYPO = "Recieve"  # codespell:ignore


def _run(
    *args: str,
    title: str | None = None,
    actions: bool = False,
    git_config: dict[str, str] | None = None,
    path: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the script in an empty directory outside any repo, with only ``git_config``.

    The interpreter's own bin directory leads ``PATH``, so the codespell installed
    beside pytest is found even when the virtualenv isn't activated.
    """
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"TITLE", "GITHUB_ACTIONS"} and not key.startswith("GIT_")
    }
    env["PATH"] = path or os.pathsep.join(
        [str(Path(sys.executable).parent), env.get("PATH", "")]
    )
    if title is not None:
        env["TITLE"] = title
    if actions:
        env["GITHUB_ACTIONS"] = "true"
    with tempfile.TemporaryDirectory() as empty:
        cwd = Path(empty).resolve()
        env |= {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CEILING_DIRECTORIES": str(cwd.parent),
            "GIT_CONFIG_COUNT": str(len(git_config or {})),
        }
        for index, (key, value) in enumerate((git_config or {}).items()):
            env[f"GIT_CONFIG_KEY_{index}"] = key
            env[f"GIT_CONFIG_VALUE_{index}"] = value
        return subprocess.run(  # noqa: S603 - fixed script path, test-controlled input
            ["bash", str(SCRIPT), *args],  # noqa: S607 - CI and the hook run it so
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )


def _changelog_types() -> list[str]:
    config = json.loads(RELEASE_CONFIG.read_text())
    sections = list(config.get("changelog-sections", []))
    for package in config["packages"].values():
        sections += package.get("changelog-sections", [])
    return sorted({section["type"] for section in sections})


class TestTitleFromEnvironment:
    @pytest.mark.parametrize(
        "title",
        [
            "feat: add lookup tool",
            "fix(api): handle empty query",
            "feat(api)!: drop v1 routes",
            "refactor!: rename config module",
            "docs(github-setup/ci.yml): fix step order",
            "chore(main): release 1.2.0",
            "chore(deps): bump actions/checkout from 4 to 5",
        ],
    )
    def test_conventional_title_passes(self, title):
        run = _run(title=title)

        assert run.returncode == 0
        assert run.stdout == f"✅ {title}\n"

    @pytest.mark.parametrize(
        "title",
        [
            "Add lookup tool",
            "feature: add lookup tool",
            "Feat: add lookup tool",
            "feat:add lookup tool",
            "feat: ",
            "feat:   ",
            "feat(): add lookup tool",
            "feat(my api): add lookup tool",
            'Revert "feat: add lookup tool"',
            "fixup! feat: add lookup tool",
        ],
    )
    def test_nonconventional_title_fails(self, title):
        run = _run(title=title)

        assert run.returncode == 1
        assert f"not a Conventional Commit title: '{title}'" in run.stderr

    def test_failure_annotates_in_github_actions(self):
        run = _run(title="Raise coverage to 100%", actions=True)

        assert run.returncode == 1
        assert run.stdout.startswith(
            "::error title=Not a Conventional Commit::'Raise coverage to 100%25'. "
        )
        assert "not a Conventional Commit title" in run.stderr

    def test_failure_skips_annotation_outside_github_actions(self):
        run = _run(title="Add lookup tool")

        assert run.returncode == 1
        assert run.stdout == ""

    @pytest.mark.parametrize("title", [None, ""], ids=["unset", "empty"])
    def test_missing_title_fails(self, title):
        run = _run(title=title)

        assert run.returncode == 1
        assert "not a Conventional Commit title: ''" in run.stderr

    def test_misspelled_title_fails(self):
        run = _run(title=f"fix: correct {TITLE_TYPO} parser")

        assert run.returncode == 1
        assert "spelling errors" in run.stderr
        assert f"{TITLE_TYPO} ==> the" in run.stderr

    def test_misspelling_annotates_in_github_actions(self):
        run = _run(title=f"fix: correct {TITLE_TYPO} parser", actions=True)

        assert run.returncode == 1
        assert run.stdout.startswith("::error title=Spelling::")
        assert f"{TITLE_TYPO} ==> the" in run.stdout

    def test_missing_codespell_fails_closed(self, tmp_path):
        for tool in ("bash", "git"):
            found = shutil.which(tool)
            assert found, f"{tool} not on PATH"
            (tmp_path / tool).symlink_to(found)

        run = _run(title="fix: handle empty query", path=str(tmp_path))

        assert run.returncode == 1
        assert "codespell not found" in run.stderr

    def test_every_changelog_type_is_allowed(self):
        types = _changelog_types()
        rejected = [t for t in types if _run(title=f"{t}: change").returncode]

        assert types
        assert not rejected, f"types the check rejects: {rejected}"


class TestCommitMessageFile:
    def test_checks_only_the_first_line(self, create_commit_message_file):
        message = create_commit_message_file("fix: handle empty query\n\n- Any body\n")

        run = _run(str(message))

        assert run.returncode == 0
        assert run.stdout == "✅ fix: handle empty query\n"

    @pytest.mark.parametrize(
        "message",
        [
            "# Title: <type>(<scope>): <subject>\nfeat: add lookup tool\n",
            "\n  \nfeat: add lookup tool\n# Please enter the commit message\n",
        ],
        ids=["template-comment", "leading-blank-lines"],
    )
    def test_skips_comments_and_blank_lines(self, create_commit_message_file, message):
        run = _run(str(create_commit_message_file(message)))

        assert run.returncode == 0
        assert run.stdout == "✅ feat: add lookup tool\n"

    @pytest.mark.parametrize(
        ("git_config", "comment"),
        [
            ({"core.commentChar": ";"}, "; Title: <type>: <subject>"),
            ({"core.commentString": "//"}, "// Title: <type>: <subject>"),
        ],
        ids=["comment-char", "comment-string"],
    )
    def test_skips_configured_comment_lines(
        self, create_commit_message_file, git_config, comment
    ):
        message = create_commit_message_file(f"{comment}\nfeat: add lookup tool\n")

        run = _run(str(message), git_config=git_config)

        assert run.returncode == 0
        assert run.stdout == "✅ feat: add lookup tool\n"

    def test_configured_comment_replaces_the_default(self, create_commit_message_file):
        message = create_commit_message_file("# not a comment here\nfeat: x\n")

        run = _run(str(message), git_config={"core.commentChar": ";"})

        assert run.returncode == 1
        assert "'# not a comment here'" in run.stderr

    @pytest.mark.parametrize("cleanup", ["verbatim", "whitespace", "scissors"])
    def test_cleanup_that_keeps_comments_checks_them(
        self, create_commit_message_file, cleanup
    ):
        message = create_commit_message_file("# WIP\n\nfeat: add lookup tool\n")

        run = _run(str(message), git_config={"commit.cleanup": cleanup})

        assert run.returncode == 1
        assert "not a Conventional Commit title: '# WIP'" in run.stderr

    def test_misspelled_body_fails(self, create_commit_message_file):
        message = create_commit_message_file(f"fix: empty query\n\n- {BODY_TYPO} it\n")

        run = _run(str(message))

        assert run.returncode == 1
        assert f"{BODY_TYPO} ==> Receive" in run.stderr

    def test_ignores_the_verbose_diff(self, create_commit_message_file):
        message = create_commit_message_file(
            "fix: correct receive spelling\n\n"
            "# ------------------------ >8 ------------------------\n"
            "# Do not modify or remove the line above.\n"
            "diff --git a/guide.md b/guide.md\n"
            f"-We {BODY_TYPO.lower()} each request\n"
            "+We receive each request\n"
        )

        run = _run(str(message))

        assert run.returncode == 0
        assert run.stdout == "✅ fix: correct receive spelling\n"

    @pytest.mark.parametrize(
        "title",
        [
            "Handle empty query",
            "Merge user settings into config",
            "Merge branch protection docs into guide",
        ],
    )
    def test_nonconventional_message_fails(self, create_commit_message_file, title):
        run = _run(str(create_commit_message_file(f"{title}\n")))

        assert run.returncode == 1
        assert f"not a Conventional Commit title: '{title}'" in run.stderr

    def test_file_wins_over_environment(self, create_commit_message_file):
        message = create_commit_message_file("Handle empty query\n")

        run = _run(str(message), title="fix: handle empty query")

        assert run.returncode == 1

    @pytest.mark.parametrize(
        "first_line",
        [
            "fixup! fix: handle empty query",
            "squash! fix: handle empty query",
            "amend! fix: handle empty query",
            'Revert "fix: handle empty query"',
            'Reapply "fix: handle empty query"',
            "Merge branch 'main' into fix/empty-query",
            "Merge branches 'feat/a' and 'feat/b' into fix/empty-query",
            "Merge remote-tracking branch 'origin/main' into fix/empty-query",
        ],
    )
    def test_git_generated_message_passes(self, create_commit_message_file, first_line):
        message = create_commit_message_file(f"{first_line}\n")

        run = _run(str(message))

        assert run.returncode == 0
        assert run.stdout == ""

    def test_unreadable_file_fails(self, tmp_path):
        run = _run(str(tmp_path / "missing"))

        assert run.returncode == 1
        assert "cannot read commit message file" in run.stderr
