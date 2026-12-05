"""The CI status gate passes only when every needed job succeeded or was skipped."""

import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/check-ci-status.sh"


def _run(needs: str | None, actions: bool = False) -> subprocess.CompletedProcess[str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"NEEDS", "GITHUB_ACTIONS"}
    }
    if needs is not None:
        env["NEEDS"] = needs
    if actions:
        env["GITHUB_ACTIONS"] = "true"
    return subprocess.run(  # noqa: S603 - fixed script path, test-controlled input
        ["bash", str(SCRIPT)],  # noqa: S607 - CI runs the script the same way
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _needs(**results: str) -> str:
    return json.dumps({job: {"result": result} for job, result in results.items()})


class TestPassingResults:
    def test_success_passes(self):
        run = _run(_needs(quality="success"))

        assert run.returncode == 0
        assert run.stdout == "✅ quality passed\n"

    def test_skipped_job_passes(self):
        run = _run(_needs(quality="success", integration="skipped"))

        assert run.returncode == 0
        assert run.stdout.splitlines() == ["✅ quality passed", "⏭️ integration skipped"]


class TestFailingResults:
    @pytest.mark.parametrize("result", ["failure", "cancelled"])
    def test_unsuccessful_job_fails(self, result):
        run = _run(_needs(quality=result))

        assert run.returncode == 1
        assert run.stdout == f"❌ quality failed (result: {result})\n"

    def test_reports_every_job_before_failing(self):
        run = _run(_needs(quality="failure", integration="skipped", evals="success"))

        assert run.returncode == 1
        assert run.stdout.splitlines() == [
            "❌ quality failed (result: failure)",
            "⏭️ integration skipped",
            "✅ evals passed",
        ]

    def test_job_without_a_result_fails(self):
        run = _run(json.dumps({"quality": {}}))

        assert run.returncode == 1
        assert "❌ quality failed (result: missing)" in run.stdout


class TestFailsClosed:
    @pytest.mark.parametrize(
        "needs",
        [None, "", "not json", "{}", "[]"],
        ids=["unset", "empty", "invalid", "no-jobs", "not-an-object"],
    )
    def test_unusable_input_fails(self, needs):
        run = _run(needs)

        assert run.returncode == 1
        assert run.stdout == ""
        assert "NEEDS must be a non-empty JSON object" in run.stderr


class TestAnnotations:
    def test_each_failed_job_annotates_in_github_actions(self):
        run = _run(_needs(quality="failure", evals="cancelled"), actions=True)

        assert run.returncode == 1
        assert run.stdout.splitlines() == [
            "::error title=Job quality failed::quality finished with result: failure",
            "❌ quality failed (result: failure)",
            "::error title=Job evals failed::evals finished with result: cancelled",
            "❌ evals failed (result: cancelled)",
        ]

    def test_title_escapes_property_separators(self):
        run = _run(json.dumps({"lint: py, sh": {"result": "failure"}}), actions=True)

        assert run.stdout.splitlines()[0] == (
            "::error title=Job lint%3A py%2C sh failed::"
            "lint: py, sh finished with result: failure"
        )

    def test_unusable_input_annotates_in_github_actions(self):
        run = _run("not json", actions=True)

        assert run.returncode == 1
        (annotation,) = run.stdout.splitlines()
        assert annotation.startswith("::error title=Unreadable job results::NEEDS must")

    def test_passing_jobs_never_annotate(self):
        run = _run(_needs(quality="success", integration="skipped"), actions=True)

        assert run.returncode == 0
        assert "::error" not in run.stdout

    def test_no_annotation_outside_github_actions(self):
        run = _run(_needs(quality="failure"))

        assert "::error" not in run.stdout
