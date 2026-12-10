"""Architecture bounds for the X2 Gerber feature reader."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

REPO_ROOT = Path(__file__).resolve().parents[1]
TEST_SUPPORT = REPO_ROOT / "tests" / "pcb_gerber_x2_support.py"
MODULE = REPO_ROOT / "kicad_tooling" / "hwrepo" / "pcb_gerber_x2_feature_geometry.py"
AUTHORIZATION = REPO_ROOT / "kicad_tooling" / "hwrepo" / "pcb_gerber_x2_authorization.py"
MODELS = REPO_ROOT / "kicad_tooling" / "hwrepo" / "pcb_gerber_x2_models.py"
RELEASE_INPUTS = REPO_ROOT / "kicad_tooling" / "hwrepo" / "pcb_gerber_x2_release_inputs.py"
TOPOLOGY_MODULES = tuple(
    REPO_ROOT / "kicad_tooling" / "hwrepo" / name
    for name in (
        "pcb_gerber_x2_errors.py",
        "pcb_gerber_x2_arc_geometry.py",
        "pcb_gerber_x2_regions.py",
        "pcb_gerber_x2_region_geometry.py",
        "pcb_gerber_x2_geometry_types.py",
        "pcb_gerber_x2_polarity.py",
        "pcb_gerber_x2_runtime.py",
        "pcb_gerber_x2_excellon.py",
        "pcb_gerber_x2_ipc356.py",
        "pcb_gerber_x2_topology_models.py",
        "pcb_gerber_x2_topology_graph.py",
        "pcb_gerber_x2_topology_findings.py",
        "pcb_gerber_x2_drill_bindings.py",
        "pcb_gerber_x2_via_spans.py",
        "pcb_gerber_x2_native_via_connections.py",
        "pcb_gerber_x2_native_pad_connections.py",
        "pcb_gerber_x2_contact_checks.py",
        "pcb_gerber_x2_island_checks.py",
        "pcb_gerber_x2_return_domain_checks.py",
        "pcb_gerber_x2_pin_relationship_checks.py",
        "pcb_gerber_x2_topology.py",
    )
)
RETURN_DOMAIN_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_return_domain_checks.py"
PIN_RELATIONSHIP_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_pin_relationship_checks.py"
CONTACT_IDENTITY_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_contact_identity.py"
PIN_RELATIONSHIP_PARITY_TESTS = (
    REPO_ROOT / "tests" / "test_pcb_export_lint_pin_relationship_parity.py"
)
PIN_RELATIONSHIP_NATIVE_TESTS = (
    REPO_ROOT / "tests" / "test_pcb_export_lint_pin_relationship_native_fixture_lane.py"
)
VIA_SPAN_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_via_spans.py"
NATIVE_STACK_TESTS = REPO_ROOT / "tests" / "test_pcb_export_lint_native_stack_fixture_lane.py"
NATIVE_VIA_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_native_via_connections.py"
NATIVE_PAD_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_native_pad_connections.py"
NATIVE_MISSING_D356_TESTS = REPO_ROOT / "tests" / "test_pcb_export_lint_native_missing_d356_vias.py"
ISLAND_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_islands.py"
ARC_GEOMETRY_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_arc_geometry.py"
ARC_NATIVE_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_arc_native.py"
REGION_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_regions.py"
REGION_NATIVE_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_regions_native.py"
POLARITY_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_polarity.py"
ARC_TOPOLOGY_TESTS = REPO_ROOT / "tests" / "test_pcb_gerber_x2_arc_topology.py"
EXPORT_REVIEW_MODULES = tuple(
    REPO_ROOT / name
    for name in (
        "kicad_tooling/pcb_export_lint.py",
        "kicad_tooling/hwrepo/mcp_workflow_pcb_export_lint.py",
        "kicad_tooling/hwrepo/pcb_gerber_x2_review.py",
        "kicad_tooling/hwrepo/pcb_gerber_x2_review_findings.py",
        "kicad_tooling/hwrepo/pcb_gerber_x2_review_models.py",
    )
)


def test_x2_feature_reader_stays_theme_sized_and_loads_optional_parsers_lazily() -> None:
    source = MODULE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports = {node.module for node in tree.body if isinstance(node, ast.ImportFrom)}

    assert len(source.splitlines()) < 500
    assert "gerbonara" not in imports
    assert "shapely" not in imports


def test_x2_authorization_uses_current_evidence_owners_and_theme_owned_models() -> None:
    source = AUTHORIZATION.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports = {node.module for node in tree.body if isinstance(node, ast.ImportFrom)}

    assert len(source.splitlines()) < 500
    assert len(MODELS.read_text(encoding="utf-8").splitlines()) < 500
    assert "electrical_view_evidence" in imports
    assert "pcb_connectivity_evidence" in imports
    assert "pcb_return_path_checks" in imports
    assert "models" not in imports


def test_x2_release_binding_stays_small_and_uses_current_export_verification() -> None:
    source = RELEASE_INPUTS.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports = {node.module for node in tree.body if isinstance(node, ast.ImportFrom)}

    assert len(source.splitlines()) < 500
    assert "artifact_access" in imports
    assert "exports" in imports
    assert "report_receipt_access" in imports
    assert "pcb_gerber_x2_authorization" in imports
    assert "models" not in imports


def test_x2_topology_services_are_split_by_parse_model_and_analysis_phase() -> None:
    assert all(path.is_file() for path in TOPOLOGY_MODULES)
    assert RETURN_DOMAIN_TESTS.is_file()
    assert len(RETURN_DOMAIN_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert PIN_RELATIONSHIP_TESTS.is_file()
    assert CONTACT_IDENTITY_TESTS.is_file()
    assert PIN_RELATIONSHIP_PARITY_TESTS.is_file()
    assert PIN_RELATIONSHIP_NATIVE_TESTS.is_file()
    assert len(PIN_RELATIONSHIP_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(CONTACT_IDENTITY_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(PIN_RELATIONSHIP_PARITY_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(PIN_RELATIONSHIP_NATIVE_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert VIA_SPAN_TESTS.is_file()
    assert len(VIA_SPAN_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(NATIVE_STACK_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(NATIVE_VIA_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(NATIVE_PAD_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(NATIVE_MISSING_D356_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(ISLAND_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(ARC_GEOMETRY_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(ARC_NATIVE_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(REGION_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(REGION_NATIVE_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(POLARITY_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(ARC_TOPOLOGY_TESTS.read_text(encoding="utf-8").splitlines()) < 500
    assert len(TEST_SUPPORT.read_text(encoding="utf-8").splitlines()) < 500
    assert all(
        len(path.read_text(encoding="utf-8").splitlines()) < 500 for path in TOPOLOGY_MODULES
    )
    assert all(
        "from gerbonara" not in path.read_text(encoding="utf-8")
        and "from shapely" not in path.read_text(encoding="utf-8")
        for path in TOPOLOGY_MODULES
    )


def test_region_geometry_owners_have_direct_source_test_routes() -> None:
    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    routes = {
        route["source"]: set(route["tests"])
        for route in policy["checks"]["source_test_coverage"]["relationships"]
    }

    assert {
        "tests/test_pcb_gerber_x2_regions.py",
        "tests/test_pcb_gerber_x2_regions_native.py",
        "tests/test_pcb_export_lint_incomplete_evidence.py",
    } <= routes["kicad_tooling/hwrepo/pcb_gerber_x2_region_geometry.py"]
    assert {
        "tests/test_pcb_gerber_x2_feature_geometry.py",
        "tests/test_pcb_gerber_x2_regions.py",
        "tests/test_pcb_gerber_x2_regions_native.py",
    } <= routes["kicad_tooling/hwrepo/pcb_gerber_x2_geometry_types.py"]
    assert {
        "tests/test_pcb_gerber_x2_polarity.py",
        "tests/test_pcb_gerber_x2_feature_geometry.py",
    } <= routes["kicad_tooling/hwrepo/pcb_gerber_x2_polarity.py"]

    runtime = (REPO_ROOT / "kicad_tooling" / "hwrepo" / "pcb_gerber_x2_runtime.py").read_text(
        encoding="utf-8"
    )
    geometry = MODULE.read_text(encoding="utf-8")
    assert "pcb_gerber_x2_feature_geometry" not in runtime
    assert "pcb_gerber_x2_runtime" in geometry
    assert "from gerbonara" not in geometry
    assert "from shapely" not in geometry


def test_island_review_owner_has_direct_source_test_routes() -> None:
    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    routes = {
        route["source"]: set(route["tests"])
        for route in policy["checks"]["source_test_coverage"]["relationships"]
    }

    assert {
        "tests/test_pcb_gerber_x2_islands.py",
        "tests/test_pcb_export_lint_island_parity.py",
        "tests/test_pcb_export_lint_native_islands_fixture_lane.py",
        "tests/test_pcb_export_lint_incomplete_evidence.py",
    } <= routes["kicad_tooling/hwrepo/pcb_gerber_x2_island_checks.py"]
    assert {
        "tests/test_pcb_gerber_x2_islands.py",
        "tests/test_pcb_export_lint_island_parity.py",
    } <= routes["kicad_tooling/hwrepo/pcb_gerber_x2_topology.py"]
    assert {
        "tests/test_pcb_gerber_x2_islands.py",
        "tests/test_pcb_gerber_x2_topology.py",
    } <= routes["kicad_tooling/hwrepo/pcb_gerber_x2_topology_models.py"]
    assert {
        "tests/test_pcb_export_lint_island_parity.py",
        "tests/test_pcb_export_lint_mcp_parity.py",
        "tests/test_pcb_export_lint_policy.py",
    } <= routes["kicad_tooling/hwrepo/pcb_gerber_x2_review_findings.py"]
    assert (
        "tests/test_pcb_export_lint_mcp_parity.py"
        in routes["kicad_tooling/hwrepo/pcb_gerber_x2_review_models.py"]
    )
    assert (
        "tests/test_design_lint_catalog.py"
        in routes["kicad_tooling/hwrepo/design_lint_rule_types.py"]
    )


def test_export_review_policy_and_surface_modules_stay_theme_sized() -> None:
    assert all(path.is_file() for path in EXPORT_REVIEW_MODULES)
    assert all(
        len(path.read_text(encoding="utf-8").splitlines()) < 500 for path in EXPORT_REVIEW_MODULES
    )

    review = (REPO_ROOT / "kicad_tooling" / "hwrepo" / "pcb_gerber_x2_review.py").read_text(
        encoding="utf-8"
    )
    findings = (
        REPO_ROOT / "kicad_tooling" / "hwrepo" / "pcb_gerber_x2_review_findings.py"
    ).read_text(encoding="utf-8")
    cli = (REPO_ROOT / "kicad_tooling" / "pcb_export_lint.py").read_text(encoding="utf-8")
    mcp = (REPO_ROOT / "kicad_tooling" / "hwrepo" / "mcp_workflow_pcb_export_lint.py").read_text(
        encoding="utf-8"
    )
    assert "DesignLintPolicyIndexes" in review
    assert "apply_export_topology_policy" in review
    assert "candidate_fingerprint" in findings
    assert "inspect_pcb_export_connectivity" in cli
    assert "inspect_pcb_export_connectivity" in mcp
    assert ".models import" not in review + findings
