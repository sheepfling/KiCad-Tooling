"""Focused prerelease selection for fabrication artifact checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.lint_gate_typecheck import (
    FABRICATION_TYPECHECK_PATHS,
    RULE_GATE_TYPECHECK_PATHS,
)
from scripts.lint_gate_scope import read_message_scope

pytestmark = [pytest.mark.ci_lint, pytest.mark.design_lint, pytest.mark.fabrication_lint]

_FABRICATION_TEST_PATHS = (
    "tests/test_fabrication_connectivity.py",
    "tests/test_fabrication_excellon_coordinate_int_range.py",
    "tests/test_fabrication_excellon_coordinate_validation.py",
    "tests/test_fabrication_excellon_end_marker.py",
    "tests/test_fabrication_excellon_finite_tool_diameters.py",
    "tests/test_fabrication_excellon_tool_diameter_range.py",
    "tests/test_fabrication_excellon_tool_token_validation.py",
    "tests/test_fabrication_gerber_aperture_identity.py",
    "tests/test_fabrication_gerber_aperture_values.py",
    "tests/test_fabrication_gerber_command_validation.py",
    "tests/test_fabrication_gerber_coordinate_format.py",
    "tests/test_fabrication_gerber_end_marker.py",
    "tests/test_fabrication_gerber_region_closure.py",
    "tests/test_fabrication_ipc356_numeric_bounds.py",
    "tests/test_fabrication_lint_gate_scope.py",
    "tests/test_fabrication_mask_area_minimums.py",
    "tests/test_fabrication_mask_area_minimums_native.py",
    "tests/test_fabrication_mask_coverage.py",
    "tests/test_fabrication_paste_area_minimums.py",
    "tests/test_fabrication_paste_area_minimums_native.py",
    "tests/test_fabrication_raster_geometry_bounds.py",
    "tests/test_fabrication_raster_phase_stability.py",
    "tests/test_fabrication_raster_resolution_stability.py",
    "tests/test_fabrication_rect_oval_rotation_native.py",
    "tests/test_fabrication_rotated_rect_oval_land.py",
    "tests/test_fabrication_unbound_drill_hits.py",
)


def test_fabrication_area_selects_its_modules_and_explicit_native_tests() -> None:
    repository = Path(__file__).resolve().parents[1]
    fabrication_modules = {
        path.relative_to(repository).as_posix()
        for path in (repository / "kicad_tooling/hwrepo").glob("fabrication_*.py")
    }
    expected_typecheck_paths = tuple(sorted(fabrication_modules | set(RULE_GATE_TYPECHECK_PATHS)))
    message = (
        "Lint-Area: fabrication_lint\n"
        "Native-Fixture: KICAD_RUN_NATIVE_ARTIFACT_CONNECTIVITY\n"
        + "\n".join(f"Test-Path: {path}" for path in _FABRICATION_TEST_PATHS)
    )

    scope = read_message_scope(message, repository)

    assert scope.pytest_markexpr == "design_lint and fabrication_lint"
    assert scope.typecheck_paths == expected_typecheck_paths
    assert scope.typecheck_paths == FABRICATION_TYPECHECK_PATHS
    assert scope.test_paths == _FABRICATION_TEST_PATHS
    assert set(FABRICATION_TYPECHECK_PATHS) == (
        fabrication_modules | set(RULE_GATE_TYPECHECK_PATHS)
    )
