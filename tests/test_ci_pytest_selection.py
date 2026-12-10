"""Focused tests for the package CI driver's pytest selection."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import Mock

import pytest

from kicad_tooling.pytest_scope import validate_test_module_files
from scripts import ci


def _write_source_test_policy(root: Path) -> None:
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "src/reconciliation.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "tests/test_route.py").write_text("def test_route(): pass\n", encoding="utf-8")
    (root / "quality-gates.toml").write_text(
        "[checks.source_test_coverage]\n"
        'evidence_file = "build/source-test-coverage.json"\n'
        'relationships = [{ source = "src/reconciliation.py", tests = ["tests/test_route.py"] }]\n',
        encoding="utf-8",
    )


def _selected_unit_command(
    root: Path, monkeypatch: pytest.MonkeyPatch, arguments: Sequence[str]
) -> tuple[str, ...]:
    _write_source_test_policy(root)
    monkeypatch.setattr(ci, "ROOT", root)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py", *arguments])
    monkeypatch.delenv("KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY", raising=False)
    stage = Mock()
    stage.return_value.stdout = str(root / "kicad_tooling/__init__.py")
    monkeypatch.setattr(ci, "stage", stage)
    monkeypatch.setattr(
        ci,
        "build_distributions",
        Mock(side_effect=StopIteration("stop after stage selection")),
    )
    with pytest.raises(StopIteration, match="stop after stage selection"):
        ci.main()
    return {call.args[0]: call.args[1] for call in stage.call_args_list}["unit"]


def _assert_unit_command(command: tuple[str, ...], root: Path, selection: tuple[str, ...]) -> None:
    assert command[:12] == (
        sys.executable,
        "-B",
        "-I",
        "-m",
        "pytest",
        "-q",
        "-p",
        "pytest_cov.plugin",
        "--cov-context=test",
        "--durations=10",
        "-o",
        "junit_family=xunit1",
    )
    assert command[12:14] == ("--cov", "src.reconciliation")
    assert command[14] == "--junitxml"
    junit_report = Path(command[15])
    assert junit_report.name == "unit-junit.xml"
    assert junit_report.is_relative_to((root / "build/ci").resolve())
    assert command[16:] == selection


@pytest.mark.architecture
def test_ci_writes_source_test_evidence_after_unit_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_source_test_policy(tmp_path)
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py"])
    monkeypatch.delenv("KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY", raising=False)
    calls: list[tuple[str, tuple[str, ...]]] = []

    def run_stage(name: str, command: tuple[str, ...], *_args: object, **kwargs: object) -> Mock:
        calls.append((name, command))
        if name == "unit":
            environment = kwargs["environment"]
            assert isinstance(environment, dict)
            assert environment["COVERAGE_FILE"] == str(Path(command[15]).parent / "unit.coverage")
        if name == "pyright":
            raise StopIteration("stop after verifying source-test stage order")
        result = Mock()
        if name == "development-install":
            result.stdout = str(tmp_path / "kicad_tooling/__init__.py")
        return result

    monkeypatch.setattr(ci, "stage", run_stage)
    with pytest.raises(StopIteration, match="source-test stage order"):
        ci.main()

    names = tuple(name for name, _ in calls)
    unit_index = names.index("unit")
    evidence_index = names.index("source-test-coverage-evidence")
    gate_index = names.index("alphus-source-test-coverage")
    assert unit_index < evidence_index < gate_index < names.index("pyright")
    commands = dict(calls)
    _assert_unit_command(commands["unit"], tmp_path, ())
    junit_report = commands["unit"][15]
    coverage_data = str(Path(junit_report).parent / "unit.coverage")
    evidence_command = commands["source-test-coverage-evidence"]
    assert evidence_command[-2:] == ("--coverage-data-file", coverage_data)
    assert junit_report in evidence_command
    assert "source-test-coverage" in commands["alphus-source-test-coverage"]


@pytest.mark.architecture
def test_ci_driver_uses_marker_selection_and_reports_durations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    command = _selected_unit_command(
        tmp_path,
        monkeypatch,
        ["--pytest-markexpr", "design_lint and interface_lint"],
    )
    _assert_unit_command(command, tmp_path, ("-m", "design_lint and interface_lint"))


@pytest.mark.architecture
def test_ci_driver_prefers_existing_test_modules_over_marker_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selected = "tests/test_ci_pytest_selection.py"
    selected_file = tmp_path / selected
    selected_file.parent.mkdir(parents=True)
    selected_file.write_text("# synthetic selector target\n", encoding="utf-8")
    assert validate_test_module_files((selected,), tmp_path) == (selected,)

    command = _selected_unit_command(
        tmp_path,
        monkeypatch,
        [
            "--pytest-markexpr",
            "design_lint and interface_lint",
            "--pytest-paths",
            selected,
        ],
    )
    _assert_unit_command(command, tmp_path, (selected,))


@pytest.mark.architecture
def test_ci_test_module_selection_rejects_missing_files(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing or outside tests"):
        validate_test_module_files(("tests/test_missing.py",), tmp_path)


@pytest.mark.parametrize("failure_stage", ("ruff-format", "ruff", "rumdl", "mdrepo"))
@pytest.mark.architecture
def test_fast_quality_gate_failure_stops_before_unit_suite(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py"])
    calls: list[str] = []

    def run_stage(name: str, *_args: object, **_kwargs: object) -> Mock:
        calls.append(name)
        if name == failure_stage:
            raise RuntimeError(f"{name} failed")
        result = Mock()
        if name == "development-install":
            result.stdout = str(tmp_path / "kicad_tooling/__init__.py")
        return result

    monkeypatch.setattr(ci, "stage", run_stage)

    assert ci.main() == 1
    fast_stages = (
        "development-install",
        "ruff-format",
        "ruff",
        "alphus-module-role-boundaries",
        "alphus-shared-utility-duplication",
        "alphus-ci-workflows",
        "rumdl",
        "mdrepo",
    )
    expected = fast_stages[: fast_stages.index(failure_stage) + 1]
    assert calls == list(expected)
    assert "unit" not in calls
