"""Focused tests for the package CI driver's pytest selection."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import Mock

import pytest

from kicad_tooling.hwrepo import native_geometry_lane
from kicad_tooling.pytest_scope import validate_test_module_files
from scripts import ci


def _selected_unit_command(
    root: Path, monkeypatch: pytest.MonkeyPatch, arguments: Sequence[str]
) -> tuple[str, ...]:
    monkeypatch.setattr(ci, "ROOT", root)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py", *arguments])
    monkeypatch.delenv("KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY", raising=False)
    monkeypatch.delenv("KICAD_NATIVE_SCHEMATIC_GEOMETRY_TEST_PATHS", raising=False)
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


@pytest.mark.architecture
def test_ci_driver_uses_marker_selection_and_reports_durations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    command = _selected_unit_command(
        tmp_path,
        monkeypatch,
        ["--pytest-markexpr", "design_lint and interface_lint"],
    )
    assert command == (
        sys.executable,
        "-B",
        "-I",
        "-m",
        "pytest",
        "-q",
        "--durations=10",
        "-m",
        "design_lint and interface_lint",
    )


@pytest.mark.architecture
@pytest.mark.ci_lint
def test_ci_driver_combines_explicit_modules_with_marker_selection(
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
    assert command == (
        sys.executable,
        "-B",
        "-I",
        "-m",
        "pytest",
        "-q",
        "--durations=10",
        selected,
        "tests/test_module_size_architecture.py",
        "-m",
        "(design_lint and interface_lint) or rule_gate_integrity",
    )


@pytest.mark.architecture
def test_ci_test_module_selection_rejects_missing_files(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing or outside tests"):
        validate_test_module_files(("tests/test_missing.py",), tmp_path)


@pytest.mark.design_lint
@pytest.mark.rule_gate_integrity
def test_ci_passes_catalog_selected_native_geometry_modules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selected = "tests/test_schematic_geometry_native_duplicate_value_property.py"
    selected_file = tmp_path / selected
    selected_file.parent.mkdir(parents=True)
    selected_file.write_text("# synthetic native-lane selector target\n", encoding="utf-8")
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py"])
    monkeypatch.setenv("KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY", "1")
    monkeypatch.setenv("KICAD_NATIVE_SCHEMATIC_GEOMETRY_TEST_PATHS", selected)
    stage = Mock()
    stage.return_value.stdout = str(tmp_path / "kicad_tooling/__init__.py")
    monkeypatch.setattr(ci, "stage", stage)
    native_run = Mock()
    monkeypatch.setattr(native_geometry_lane, "run", native_run)
    monkeypatch.setattr(
        ci,
        "build_distributions",
        Mock(side_effect=StopIteration("stop after native-lane selection")),
    )

    with pytest.raises(StopIteration, match="stop after native-lane selection"):
        ci.main()

    native_run.assert_called_once()
    assert native_run.call_args.args[3] == (selected,)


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
        "rumdl",
        "mdrepo",
    )
    expected = fast_stages[: fast_stages.index(failure_stage) + 1]
    assert calls == list(expected)
    assert "unit" not in calls


@pytest.mark.design_lint
@pytest.mark.rule_gate_integrity
def test_scoped_ci_keeps_the_module_size_guard_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    selected = "tests/test_module_size_architecture.py"
    path = tmp_path / selected
    path.parent.mkdir(parents=True)
    path.write_text("# synthetic selector target\n", encoding="utf-8")
    command = _selected_unit_command(
        tmp_path,
        monkeypatch,
        ["--pytest-paths", selected, "--pytest-markexpr", "rule_gate_integrity"],
    )
    assert command.count(selected) == 1
