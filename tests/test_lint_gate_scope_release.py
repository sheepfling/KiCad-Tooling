"""Release lint tag scope tests for fabrication review gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lint_gate_scope import configured_native_fixtures, parse_tag_message

pytestmark = pytest.mark.architecture


@pytest.mark.release_lint
def test_release_area_tag_uses_release_marker_without_design_lint() -> None:
    scope = parse_tag_message(
        "Fabrication output review gate\n\nLint-Area: release_lint\n",
        frozenset(),
    )

    assert scope.pytest_markexpr == "release_lint"


@pytest.mark.release_lint
def test_release_copper_arc_tag_selects_its_synthetic_and_native_tests() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_lint_gate_scope_release.py",
    )
    fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS"
    message = "\n".join(
        (
            "Circular Gerber stroke review gate",
            "",
            "Lint-Area: release_lint",
            f"Native-Fixture: {fixture}",
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == (fixture,)
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_rectangular_copper_tag_selects_bounded_native_coverage() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_rectangular_pads.py",
        "tests/test_release_fabrication_copper_rotated_rectangles.py",
        "tests/test_release_fabrication_copper_rectangular_pad_native.py",
        "tests/test_release_fabrication_copper_review.py",
        "tests/test_release_fabrication_copper_regions.py",
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_release_fabrication_copper_determinism.py",
        "tests/test_release_models_architecture.py",
        "tests/test_fabrication_native_receipt_architecture.py",
        "tests/test_lint_gate_scope_release.py",
    )
    copper_fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW"
    arc_fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS"
    message = "\n".join(
        (
            "Rectangular Gerber pad flash review gate",
            "",
            "Lint-Area: release_lint",
            f"Native-Fixture: {copper_fixture}",
            f"Native-Fixture: {arc_fixture}",
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == (copper_fixture, arc_fixture)
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_obround_copper_tag_selects_bounded_native_coverage() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_obround_pads.py",
        "tests/test_release_fabrication_copper_rotated_obrounds.py",
        "tests/test_release_fabrication_copper_obround_pad_native.py",
        "tests/test_release_fabrication_copper_rectangular_pads.py",
        "tests/test_release_fabrication_copper_rectangular_pad_native.py",
        "tests/test_release_fabrication_copper_review.py",
        "tests/test_release_fabrication_copper_native_review.py",
        "tests/test_release_fabrication_copper_regions.py",
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_release_models_architecture.py",
        "tests/test_fabrication_native_receipt_architecture.py",
        "tests/test_lint_gate_scope_release.py",
    )
    fixtures = (
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_OBROUND_PADS",
    )
    message = "\n".join(
        (
            "Obround Gerber pad flash review gate",
            "",
            "Lint-Area: release_lint",
            *(f"Native-Fixture: {fixture}" for fixture in fixtures),
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == fixtures
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_roundrect_copper_tag_selects_bounded_native_coverage() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_roundrect_pads.py",
        "tests/test_release_fabrication_copper_roundrect_pad_native.py",
        "tests/test_release_fabrication_copper_native_review.py",
        "tests/test_release_fabrication_copper_obround_pads.py",
        "tests/test_release_fabrication_copper_rotated_obrounds.py",
        "tests/test_release_fabrication_copper_obround_pad_native.py",
        "tests/test_release_fabrication_copper_rectangular_pads.py",
        "tests/test_release_fabrication_copper_rectangular_pad_native.py",
        "tests/test_release_fabrication_copper_review.py",
        "tests/test_release_fabrication_copper_regions.py",
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_release_models_architecture.py",
        "tests/test_fabrication_native_receipt_architecture.py",
        "tests/test_lint_gate_scope_release.py",
    )
    fixtures = (
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_OBROUND_PADS",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_ROUNDRECT_PADS",
    )
    message = "\n".join(
        (
            "Rounded-rectangle Gerber pad flash review gate",
            "",
            "Lint-Area: release_lint",
            *(f"Native-Fixture: {fixture}" for fixture in fixtures),
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == fixtures
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_via_span_tag_selects_parser_and_exact_native_cases() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_ipcd356_via_spans.py",
        "tests/test_release_fabrication_copper_via_spans_native.py",
        "tests/test_lint_gate_scope_release.py",
    )
    fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_VIA_SPANS"
    message = "\n".join(
        (
            "IPC-D-356A blind and buried via span review",
            "",
            "Lint-Area: release_lint",
            f"Native-Fixture: {fixture}",
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == (fixture,)
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_multi_contour_tag_selects_fault_control_and_exact_native_cases() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_multiple_contours.py",
        "tests/test_release_fabrication_copper_native_review.py",
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_review.py",
        "tests/test_release_fabrication_copper_regions.py",
        "tests/test_release_fabrication_copper_determinism.py",
        "tests/test_release_ipcd356_via_spans.py",
        "tests/test_release_models_architecture.py",
        "tests/test_fabrication_native_receipt_architecture.py",
        "tests/test_lint_gate_scope_release.py",
    )
    fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW"
    message = "\n".join(
        (
            "Gerber multiple-contour fabrication review gate",
            "",
            "Lint-Area: release_lint",
            f"Native-Fixture: {fixture}",
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == (fixture,)
    assert scope.test_paths == paths
