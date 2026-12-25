"""Parity checks for versions, CI checks and release names pinned in several places.

A value pinned in several files drifts silently: nothing connects the pins, and
Dependabot, ``pre-commit autoupdate`` or a hand edit moves one of them on its own.
Each check here reads the pins from their real files and fails the unit lane when
they disagree.

Add a case whenever a pin gains a second home.
"""

import json
import re
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
EVAL_DATA_DIR = REPO_ROOT / "tests" / "eval" / "data"
PYTHON_VERSION_FILE = REPO_ROOT / ".python-version"
TERRAFORM_VERSION_FILE = REPO_ROOT / ".terraform-version"
PYPROJECT = REPO_ROOT / "pyproject.toml"
DOCKERFILE = REPO_ROOT / "Dockerfile"
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
CI_WORKFLOW = WORKFLOWS_DIR / "ci.yml"
TITLE_WORKFLOW = WORKFLOWS_DIR / "conventional-pr.yml"
TITLE_JOB = "title"
TITLE_EVENTS = {"opened", "edited", "synchronize", "reopened"}
REQUIRED_PR_EVENTS = {"opened", "synchronize"}
PR_EVENTS = {"pull_request", "pull_request_target"}
MAIN_BRANCH = "main"
MAIN_RULESET = REPO_ROOT / ".github" / "rulesets" / "main.json"
RELEASE_CONFIG = REPO_ROOT / "release-please-config.json"
RELEASE_MANIFEST = REPO_ROOT / ".release-please-manifest.json"
RELEASE_PACKAGE = "."
STATUS_JOB = "status"

DOCKER_FROM = re.compile(r"^FROM\s.*$", re.MULTILINE)
DOCKER_PYTHON_BASE = re.compile(r"\bpython:(?P<version>\d+\.\d+)(?:\.\d+)?(?![\d.])")
PYTHON_VERSION_FORMAT = re.compile(r"\d+\.\d+")
TERRAFORM_VERSION_FORMAT = re.compile(r"\d+\.\d+\.\d+")
UV_VERSION_FORMAT = re.compile(r"(?P<major>\d+)\.(?P<minor>\d+)\.\d+")
DOCKER_UV_IMAGE = re.compile(r"\bghcr\.io/astral-sh/uv:(?P<version>[^\s/]+)")
TERRAFORM_VERSION_READ = re.compile(r"\bcat \.terraform-version\b")
STEP_OUTPUT_REF = re.compile(r"\$\{\{\s*steps\.(?P<id>[\w-]+)\.outputs\.[\w-]+\s*\}\}")
# Each of these would override .python-version in a workflow
WORKFLOW_PYTHON_OVERRIDES = re.compile(
    r"uv python install[ \t]+[^\s#]|\bpython-version:|\bUV_PYTHON\b|--python(?=[\s=]|$)"
)

# The eval pipeline's scoring model, accepted in one place. Change it here and in
# every eval config together; the agent's ROOT_AGENT_MODEL is a separate choice.
JUDGE_MODEL = "gemini-3.5-flash"


def _triggers(workflow: dict[Any, Any]) -> dict[str, dict[str, Any]]:
    """Return a workflow's ``on:`` as a dict of event to config, for any YAML form."""
    # PyYAML reads the bare key `on` as True
    on = workflow.get("on", workflow.get(True))
    if isinstance(on, str):
        on = [on]
    if isinstance(on, list):
        return {event: {} for event in on}
    return {event: config or {} for event, config in (on or {}).items()}


def _reaches_main(config: dict[str, Any]) -> bool:
    """Whether a ``pull_request`` trigger fires for every pull request to main."""
    if set(config) & {"paths", "paths-ignore"}:
        return False
    if "branches" in config:
        return MAIN_BRANCH in config["branches"]
    return MAIN_BRANCH not in config.get("branches-ignore", [])


def _workflows() -> list[Path]:
    workflows = sorted(WORKFLOWS_DIR.glob("*.y*ml"))
    assert workflows, f"no workflows found under {WORKFLOWS_DIR}"
    return workflows


def _eval_model_pins(node: Any, path: str) -> Iterator[tuple[str, str]]:
    """Yield ``(location, model)`` for every judge and user-simulator model."""
    if isinstance(node, dict):
        for key, value in node.items():
            location = f"{path}.{key}"
            if key == "judge_model" or (
                key == "model" and path.endswith(".user_simulator_config")
            ):
                yield location, value
            else:
                yield from _eval_model_pins(value, location)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _eval_model_pins(item, f"{path}[{index}]")


class TestJudgeModelPin:
    """Every eval config scores with the accepted judge model."""

    def test_eval_configs_use_the_pinned_judge_model(self):
        pins = [
            pin
            for config in sorted(EVAL_DATA_DIR.glob("*.json"))
            for pin in _eval_model_pins(json.loads(config.read_text()), config.name)
        ]
        assert pins, f"no judge_model entries found under {EVAL_DATA_DIR}"

        drifted = [f"{loc} = {model!r}" for loc, model in pins if model != JUDGE_MODEL]
        assert not drifted, (
            f"judge model drift from JUDGE_MODEL = {JUDGE_MODEL!r}: {drifted}. "
            "Bump JUDGE_MODEL and every eval config entry together"
        )


class TestPythonVersionParity:
    """Every interpreter pin follows ``.python-version``."""

    def _pinned(self) -> tuple[int, int]:
        pinned = PYTHON_VERSION_FILE.read_text().strip()
        assert PYTHON_VERSION_FORMAT.fullmatch(pinned), (
            f".python-version holds {pinned!r}: pin major.minor only (X.Y)"
        )
        major, minor = pinned.split(".")
        return int(major), int(minor)

    def test_pyproject_pins_follow_python_version_file(self):
        major, minor = self._pinned()
        pyproject = tomllib.loads(PYPROJECT.read_text())

        assert pyproject["project"]["requires-python"] == (
            f">={major}.{minor},<{major}.{minor + 1}"
        ), "requires-python drifted from .python-version"
        assert pyproject["tool"]["ruff"]["target-version"] == f"py{major}{minor}", (
            "ruff target-version drifted from .python-version"
        )
        assert pyproject["tool"]["mypy"]["python_version"] == f"{major}.{minor}", (
            "mypy python_version drifted from .python-version"
        )

    def test_dockerfile_base_images_follow_python_version_file(self):
        major, minor = self._pinned()
        stages = DOCKER_FROM.findall(DOCKERFILE.read_text())
        assert stages, "no FROM stage in Dockerfile"

        drifted = [
            stage
            for stage in stages
            if not (match := DOCKER_PYTHON_BASE.search(stage))
            or match.group("version") != f"{major}.{minor}"
        ]
        assert not drifted, (
            f"Dockerfile stages {drifted} do not use python:{major}.{minor} "
            "from .python-version"
        )

    def test_workflows_take_python_from_python_version_file(self):
        overrides = [
            f"{workflow.name}:{lineno}"
            for workflow in _workflows()
            for lineno, line in enumerate(workflow.read_text().splitlines(), 1)
            if not line.lstrip().startswith("#")
            and WORKFLOW_PYTHON_OVERRIDES.search(line.split(" #", 1)[0])
        ]
        assert not overrides, (
            f"workflow Python version override at {overrides}: drop it so CI "
            "reads .python-version"
        )


class TestUvVersionPins:
    """Exact uv pins agree, and the uv ranges are their minor series."""

    def _setup_uv_inputs(self) -> dict[str, dict[str, Any]]:
        """Return the ``with:`` inputs of every setup-uv step by location."""
        inputs = {
            f"{workflow.name} {job_id} step {index}": step.get("with") or {}
            for workflow in _workflows()
            for job_id, job in yaml.safe_load(workflow.read_text())["jobs"].items()
            for index, step in enumerate(job.get("steps", []), 1)
            if step.get("uses", "").startswith("astral-sh/setup-uv@")
        }
        assert inputs, f"no astral-sh/setup-uv step under {WORKFLOWS_DIR}"
        return inputs

    def _workflow_pins(self) -> dict[str, str]:
        return {
            location: str(inputs.get("version", "<unpinned>"))
            for location, inputs in self._setup_uv_inputs().items()
        }

    def _dockerfile_pins(self) -> dict[str, str]:
        dockerfile_pins = {
            f"Dockerfile uv image #{index}": match.group("version")
            for index, match in enumerate(
                DOCKER_UV_IMAGE.finditer(DOCKERFILE.read_text()), 1
            )
        }
        assert dockerfile_pins, "no ghcr.io/astral-sh/uv image in Dockerfile"
        return dockerfile_pins

    def _exact_pins(self) -> dict[str, str]:
        """Return every exact uv pin by location, one helper per pin source.

        Add a source as its own helper and merge it here, like
        ``return self._workflow_pins() | self._dockerfile_pins()``.
        """
        return self._workflow_pins() | self._dockerfile_pins()

    def test_exact_uv_pins_agree(self):
        pins = self._exact_pins()
        values = set(pins.values())

        assert len(values) == 1, (
            f"uv pins disagree: {pins}. Set every exact uv pin to one version"
        )
        assert UV_VERSION_FORMAT.fullmatch(values.pop()), (
            f"uv pins must be exact versions (X.Y.Z): {pins}"
        )

    def test_setup_uv_requires_bundled_checksums(self):
        unchecked = [
            location
            for location, inputs in self._setup_uv_inputs().items()
            if str(inputs.get("require-checksums")).lower() != "true"
        ]
        assert not unchecked, (
            f"setup-uv without require-checksums at {unchecked}: set it to true, or "
            "a uv newer than setup-uv's checksum table installs on a checksum "
            "fetched at run time"
        )

    def test_required_version_is_the_pinned_minor_series(self):
        pinned = next(iter(self._exact_pins().values()))
        match = UV_VERSION_FORMAT.fullmatch(pinned)
        assert match, f"uv pin {pinned!r} is not an exact version (X.Y.Z)"
        major, minor = match.group("major"), int(match.group("minor"))
        expected = f">={major}.{minor},<{major}.{minor + 1}"

        required = tomllib.loads(PYPROJECT.read_text())["tool"]["uv"].get(
            "required-version"
        )
        assert required == expected, (
            f"[tool.uv] required-version is {required!r}, expected {expected!r}: "
            f"the range must be the minor series of the exact pin {pinned}. An "
            "exact == pin blocks every uv command for anyone whose uv moved"
        )

    def test_uv_build_is_the_pinned_minor_series(self):
        pinned = next(iter(self._exact_pins().values()))
        match = UV_VERSION_FORMAT.fullmatch(pinned)
        assert match, f"uv pin {pinned!r} is not an exact version (X.Y.Z)"
        major, minor = match.group("major"), int(match.group("minor"))
        expected = re.compile(
            rf"uv_build>={major}\.{minor}\.\d+,<{major}\.{minor + 1}(\.0)?"
        )

        requires = tomllib.loads(PYPROJECT.read_text())["build-system"]["requires"]
        assert any(expected.fullmatch(requirement) for requirement in requires), (
            f"[build-system] requires is {requires!r}, expected "
            f"uv_build>={major}.{minor}.Z,<{major}.{minor + 1}: uv builds with its "
            f"bundled backend only while uv_build stays in the minor series of the "
            f"exact pin {pinned}"
        )


class TestTerraformVersionPin:
    """Every Terraform install in CI reads ``.terraform-version``."""

    def test_terraform_version_file_pins_an_exact_version(self):
        pinned = TERRAFORM_VERSION_FILE.read_text().strip()
        assert TERRAFORM_VERSION_FORMAT.fullmatch(pinned), (
            f".terraform-version holds {pinned!r}: pin an exact version (X.Y.Z)"
        )

    def test_setup_terraform_steps_read_terraform_version_file(self):
        setups = [
            (workflow.name, steps, step)
            for workflow in _workflows()
            for job in yaml.safe_load(workflow.read_text())["jobs"].values()
            if (steps := job.get("steps"))
            for step in steps
            if step.get("uses", "").startswith("hashicorp/setup-terraform@")
        ]
        assert setups, f"no hashicorp/setup-terraform step under {WORKFLOWS_DIR}"

        drifted = []
        for name, steps, step in setups:
            version = str(step.get("with", {}).get("terraform_version", ""))
            ref = STEP_OUTPUT_REF.fullmatch(version)
            earlier = steps[: steps.index(step)]
            reads = [
                TERRAFORM_VERSION_READ.search(s.get("run", ""))
                for s in earlier
                if ref and s.get("id") == ref.group("id")
            ]
            if not any(reads):
                drifted.append(f"{name}: {step.get('name', step['uses'])}")
        assert not drifted, (
            f"setup-terraform steps not reading .terraform-version: {drifted}. "
            "Pass terraform_version from an earlier step that reads the file"
        )


class TestRequiredCheckParity:
    """Every required check runs on pull requests, and ``status`` gates every CI job."""

    def _ci_jobs(self) -> dict[str, Any]:
        jobs: dict[str, Any] = yaml.safe_load(CI_WORKFLOW.read_text())["jobs"]
        return jobs

    def _required(self) -> list[str]:
        return [
            check["context"]
            for rule in json.loads(MAIN_RULESET.read_text())["rules"]
            if rule["type"] == "required_status_checks"
            for check in rule["parameters"]["required_status_checks"]
        ]

    def _pr_jobs(self) -> list[tuple[str, str, dict[str, Any], dict[str, Any] | None]]:
        """List (check name, file, job, pull_request config) for every job a PR can run.

        The config is None for a workflow that runs only on ``pull_request_target``.
        """
        jobs = []
        for path in _workflows():
            workflow = yaml.safe_load(path.read_text())
            triggers = _triggers(workflow)
            if not set(triggers) & PR_EVENTS:
                continue
            for job_id, job in workflow["jobs"].items():
                name = job.get("name", job_id)
                jobs.append((name, path.name, job, triggers.get("pull_request")))
        return jobs

    def _reporting_jobs(self) -> list[tuple[str, str, dict[str, Any], dict[str, Any]]]:
        """Jobs whose ``pull_request`` trigger fires for every pull request to main.

        A ``paths`` filter, or a branch filter that leaves out main, skips some pull
        requests, and a required check that never reports blocks them.
        """
        return [
            (name, file, job, config)
            for name, file, job, config in self._pr_jobs()
            if config is not None and _reaches_main(config)
        ]

    def test_required_checks_run_on_pull_requests(self):
        required = self._required()
        assert required, f"{MAIN_RULESET.name} requires no status checks"

        reported = {name for name, *_ in self._reporting_jobs()}
        missing = sorted(set(required) - reported)
        assert not missing, (
            f"{MAIN_RULESET.name} requires {missing}, which no pull_request workflow "
            "job reports: every pull request would wait on a check that never runs"
        )

    def test_required_check_names_are_unique(self):
        files: dict[str, set[str]] = {}
        for name, file, _, _ in self._pr_jobs():
            files.setdefault(name, set()).add(file)
        shared = {
            name: sorted(found)
            for name, found in files.items()
            if name in self._required() and len(found) > 1
        }
        assert not shared, (
            f"required checks {shared} are reported by more than one workflow: "
            "the ruleset matches checks by name only, so it can't tell them apart"
        )

    def test_required_checks_report_on_every_pull_request(self):
        required = set(self._required())
        for name, file, job, config in self._reporting_jobs():
            if name not in required:
                continue
            types = set(config.get("types", REQUIRED_PR_EVENTS))
            assert job.get("if", "always()") == "always()", (
                f"{file} {name} has an if:. GitHub counts a skipped required check "
                "as passing, so a skip would merge unchecked"
            )
            missing = sorted(REQUIRED_PR_EVENTS - types)
            assert not missing, (
                f"{file} pull_request.types lacks {missing}: a pull request opened "
                f"or pushed to then never reports {name}"
            )

    def test_title_check_runs_on_every_title_change(self):
        workflow = yaml.safe_load(TITLE_WORKFLOW.read_text())
        job = workflow["jobs"].get(TITLE_JOB)
        types = set(_triggers(workflow).get("pull_request", {}).get("types", []))

        assert job is not None, f"{TITLE_WORKFLOW.name} has no {TITLE_JOB} job"
        missing = sorted(TITLE_EVENTS - types)
        assert not missing, (
            f"{TITLE_WORKFLOW.name} pull_request.types lacks {missing}: a pull request "
            f"opened, pushed to or retitled then never reports {TITLE_JOB}"
        )

    def test_status_needs_every_other_job(self):
        jobs = self._ci_jobs()
        needs = jobs[STATUS_JOB].get("needs", [])
        needed = {needs} if isinstance(needs, str) else set(needs)

        ungated = sorted(set(jobs) - needed - {STATUS_JOB})
        assert not ungated, (
            f"{STATUS_JOB}.needs is missing {ungated}: a failure there would merge "
            "ungated. Add every job to the status job's needs"
        )

    def test_status_runs_after_failures(self):
        assert self._ci_jobs()[STATUS_JOB].get("if") == "always()", (
            f"{STATUS_JOB} must run with if: always(). Without it a failed job skips "
            f"{STATUS_JOB}, and GitHub counts a skipped required check as passing"
        )


class TestReleaseParity:
    """release-please names this project and bumps from its version."""

    def _project(self) -> dict[str, Any]:
        project: dict[str, Any] = tomllib.loads(PYPROJECT.read_text())["project"]
        return project

    def _package(self) -> dict[str, Any]:
        package: dict[str, Any] = json.loads(RELEASE_CONFIG.read_text())["packages"][
            RELEASE_PACKAGE
        ]
        return package

    def test_package_name_is_the_project_name(self):
        name = self._project()["name"]

        assert self._package().get("package-name") == name, (
            f"package-name in {RELEASE_CONFIG.name} drifted from [project] name "
            f"{name!r} in {PYPROJECT.name}"
        )

    def test_uv_lock_entry_names_the_project(self):
        name = self._project()["name"]
        expected = f"$.package[?(@.name.value=='{name}')].version"
        paths = [
            entry.get("jsonpath")
            for entry in self._package().get("extra-files", [])
            if isinstance(entry, dict) and entry.get("path") == "uv.lock"
        ]

        assert paths == [expected], (
            f"{RELEASE_CONFIG.name} needs one uv.lock extra-files entry with jsonpath "
            f"{expected!r}, found {paths}: without it the release pull request leaves "
            "the project's version in uv.lock behind and fails uv sync --locked"
        )

    def test_manifest_holds_the_project_version(self):
        version = self._project()["version"]
        manifest = json.loads(RELEASE_MANIFEST.read_text()).get(RELEASE_PACKAGE)

        assert manifest == version, (
            f"{RELEASE_MANIFEST.name} holds {manifest!r} but {PYPROJECT.name} holds "
            f"{version!r}: release-please bumps from the manifest, so set it to the "
            "project version"
        )
