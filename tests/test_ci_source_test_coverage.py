"""CI emits exact-revision test observations for declared source routes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError
from typing_extensions import TypedDict

from kicad_tooling.ci_source_test_coverage import (
    SourceTestCoverageEvidence,
    SourceTestObservation,
    write_source_test_coverage_evidence,
)
from kicad_tooling.git import git_output, run_git_text
from tests.support import initialize_git

pytestmark = pytest.mark.architecture

_SOURCE = "src/reconciliation.py"
_TEST = "tests/test_reconciliation_route.py"
_EVIDENCE = "build/alphus/source-test-coverage.json"


class _AlphusFinding(TypedDict):
    message: str


class _AlphusStep(TypedDict):
    findings: list[_AlphusFinding]


class _AlphusProfileReport(TypedDict):
    steps: list[_AlphusStep]


_ALPHUS_PROFILE_REPORT = TypeAdapter[_AlphusProfileReport](_AlphusProfileReport)


def _observation(evidence: SourceTestCoverageEvidence) -> SourceTestObservation:
    return next(item for item in evidence.tests if item.test_path == _TEST)


def _coverage_workspace(root: Path) -> Path:
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / _SOURCE).write_text(
        "def reconcile() -> str:\n    return 'review'\n",
        encoding="utf-8",
    )
    (root / _TEST).write_text(
        "import importlib.util\n"
        "from pathlib import Path\n"
        "\n"
        "def test_reconciliation_route() -> None:\n"
        "    source = Path(__file__).resolve().parents[1] / 'src/reconciliation.py'\n"
        "    spec = importlib.util.spec_from_file_location('route_source', source)\n"
        "    assert spec is not None and spec.loader is not None\n"
        "    module = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(module)\n"
        "    assert module.reconcile() == 'review'\n\n"
        "def test_unrelated_route() -> None:\n"
        "    assert True\n",
        encoding="utf-8",
    )
    (root / ".gitignore").write_text("build/\n", encoding="utf-8")
    (root / "quality-gates.toml").write_text(
        "schema_version = 1\n\n"
        '[files]\ninclude = ["src/**/*.py", "tests/**/*.py"]\nexclude = []\n\n'
        "[checks.source_test_coverage]\n"
        f'evidence_file = "{_EVIDENCE}"\n'
        f'relationships = [{{ source = "{_SOURCE}", tests = ["{_TEST}"] }}]\n\n'
        '[orchestration]\ndefault_profile = "source-test-coverage"\n\n'
        '[[orchestration.steps]]\nkind = "rule"\n'
        'name = "Declared route execution"\nrule = "source-test-coverage"\n'
        'rollout = "provisional"\n\n'
        '[[orchestration.profiles]]\nname = "source-test-coverage"\n'
        'steps = ["Declared route execution"]\n',
        encoding="utf-8",
    )
    initialize_git(root)
    run_git_text(
        root,
        "-c",
        "user.name=CI fixture",
        "-c",
        "user.email=ci-fixture@example.invalid",
        "commit",
        "-m",
        "Add source-test coverage fixture",
    )
    return root


def _run_pytest(
    root: Path,
    junit_report: Path,
    coverage_data: Path,
    *selection: str,
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    environment["COVERAGE_FILE"] = str(coverage_data)
    return subprocess.run(
        (
            sys.executable,
            "-I",
            "-m",
            "pytest",
            "-q",
            "-p",
            "pytest_cov.plugin",
            "--cov=src",
            "--cov-context=test",
            "-o",
            "junit_family=xunit1",
            "--junitxml",
            str(junit_report),
            *selection,
            _TEST,
        ),
        cwd=root,
        env=environment,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )


def _run_alphus(root: Path) -> _AlphusProfileReport:
    result = subprocess.run(
        (
            sys.executable,
            "-I",
            "-m",
            "alphus",
            "--root",
            str(root),
            "--config",
            "quality-gates.toml",
            "--profile",
            "source-test-coverage",
            "--json",
        ),
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return _ALPHUS_PROFILE_REPORT.validate_json(result.stdout)


def _messages(report: _AlphusProfileReport) -> tuple[str, ...]:
    return tuple(finding["message"] for finding in report["steps"][0]["findings"])


def test_alphus_profile_adapter_rejects_unstructured_findings() -> None:
    with pytest.raises(ValidationError):
        _ALPHUS_PROFILE_REPORT.validate_python({"steps": [{"findings": [{"message": 42}]}]})


def test_ci_junit_evidence_is_checked_only_for_clean_executed_source_routes(
    tmp_path: Path,
) -> None:
    root = _coverage_workspace(tmp_path / "checkout")
    junit_report = root / "build/pytest.xml"
    junit_report.parent.mkdir(parents=True)
    coverage_data = junit_report.parent / "pytest.coverage"

    pytest_result = _run_pytest(root, junit_report, coverage_data)
    assert pytest_result.returncode == 0, pytest_result.stderr
    evidence, evidence_path = write_source_test_coverage_evidence(root, junit_report, coverage_data)
    observation = _observation(evidence)
    assert evidence.revision == git_output(root, "rev-parse", "HEAD")
    assert evidence.complete
    assert observation.outcome == "passed"
    assert observation.observed_sources == (_SOURCE,)
    assert evidence_path.relative_to(root).as_posix() == _EVIDENCE
    document = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert document["schema"] == "alphus.source-test-coverage"
    assert document["schema_version"] == 1
    assert "[coverage:checked]" in "\n".join(_messages(_run_alphus(root)))

    (root / _TEST).write_text(
        (root / _TEST).read_text(encoding="utf-8") + "\n# post-run edit\n",
        encoding="utf-8",
    )
    dirty_messages = _messages(_run_alphus(root))
    assert any("[coverage:unverified]" in message for message in dirty_messages)
    assert any("modified" in message for message in dirty_messages)
    assert not any("[coverage:checked]" in message for message in dirty_messages)


def test_ci_junit_evidence_marks_unselected_routes_unverified(tmp_path: Path) -> None:
    root = _coverage_workspace(tmp_path / "checkout")
    junit_report = root / "build/pytest.xml"
    junit_report.parent.mkdir(parents=True)
    junit_report.write_text(
        '<testsuites><testsuite name="pytest" tests="0"/></testsuites>\n',
        encoding="utf-8",
    )

    coverage_data = junit_report.parent / "pytest.coverage"
    pytest_result = _run_pytest(root, junit_report, coverage_data, "-k", "no_such_test")
    assert pytest_result.returncode == 5, pytest_result.stderr

    evidence, _ = write_source_test_coverage_evidence(root, junit_report, coverage_data)
    observation = _observation(evidence)
    assert not evidence.complete
    assert observation.outcome == "not_selected"
    assert observation.observed_sources == ()
    messages = _messages(_run_alphus(root))
    assert any("was not_selected" in message for message in messages)
    assert not any("[coverage:checked]" in message for message in messages)


def test_selected_test_without_source_execution_is_not_checked(tmp_path: Path) -> None:
    root = _coverage_workspace(tmp_path / "checkout")
    junit_report = root / "build/pytest.xml"
    junit_report.parent.mkdir(parents=True)
    coverage_data = junit_report.parent / "pytest.coverage"

    pytest_result = _run_pytest(root, junit_report, coverage_data, "-k", "unrelated_route")
    assert pytest_result.returncode == 0, pytest_result.stderr

    evidence, _ = write_source_test_coverage_evidence(root, junit_report, coverage_data)
    observation = _observation(evidence)
    assert observation.outcome == "passed"
    assert observation.observed_sources == ()
    messages = _messages(_run_alphus(root))
    assert any("[coverage:unverified]" in message for message in messages)
    assert not any("[coverage:checked]" in message for message in messages)
