"""Keep regulator stress calculations in their focused owner."""

import ast
from pathlib import Path

import pytest

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.architecture]


def test_regulator_stress_owner_is_separate_from_scan() -> None:
    root = Path(__file__).resolve().parents[1] / "kicad_tooling" / "hwrepo"
    scanner = (root / "regulator_feedback.py").read_text(encoding="utf-8")
    owner = (root / "regulator_divider_stress.py").read_text(encoding="utf-8")
    assert len(owner.splitlines()) < 500
    assert len(scanner.splitlines()) < 500
    imports = {
        node.module for node in ast.walk(ast.parse(scanner)) if isinstance(node, ast.ImportFrom)
    }
    assert "regulator_divider_stress" in imports
    assert (
        not {"regulator_divider_current", "regulator_divider_power", "regulator_divider_voltage"}
        & imports
    )
