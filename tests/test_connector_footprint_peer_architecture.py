"""Keep footprint-alias grouping and metadata checks in focused modules."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

PEER_MODULES = (
    "connector_footprint_peer_groups.py",
    "connector_footprint_peer_pins.py",
    "connector_footprint_peer_metadata.py",
    "connector_footprint_peer_metadata_open.py",
    "connector_footprint_peer_missing_metadata.py",
    "connector_footprint_peer_missing_metadata_open.py",
    "connector_footprint_peer_missing_metadata_all_open.py",
)

ANCHOR_MODULES = ("connector_footprint_peer_anchors.py",)
OPEN_OUTLIER_MODULES = (
    "connector_footprint_peer_open_outliers.py",
    "connector_footprint_open_named_candidates.py",
    "design_lint_connector_footprint_named_open_evidence.py",
)
UNANCHORED_MODULES = (
    "connector_footprint_peer_unanchored_divergence.py",
    "connector_footprint_peer_unanchored_coverage_review.py",
    "design_lint_connector_unanchored_assignment_evidence.py",
    "design_lint_connector_unanchored_source_evidence.py",
    "design_lint_connector_unanchored_coverage_evidence.py",
    "design_lint_connector_unanchored_scope_evidence.py",
)
ASSIGNMENT_MODULES = ("connector_footprint_peer_assignments.py",)


def test_connector_footprint_peer_modules_stay_below_review_limit() -> None:
    sizes = {
        name: line_count(HWREPO / name)
        for name in (
            *PEER_MODULES,
            *ANCHOR_MODULES,
            *OPEN_OUTLIER_MODULES,
            *UNANCHORED_MODULES,
            *ASSIGNMENT_MODULES,
        )
    }
    oversized = {name: size for name, size in sizes.items() if size >= IMPLEMENTATION_MAX_LINES}

    assert not oversized, f"Split connector footprint peer modules: {oversized}"


def test_connector_alias_scans_share_candidate_and_inventory_owners() -> None:
    expected_helpers = {
        "connector_footprint_peer_candidate_groups",
        "complete_connector_footprint_peer_pin_inventory",
    }
    for filename in PEER_MODULES[1:]:
        source = HWREPO / filename
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=filename)
        imports = {
            alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "connector_footprint_peer_groups"
            for alias in node.names
        }
        assert expected_helpers <= imports, (
            f"{filename} duplicated alias grouping or inventory logic"
        )


def test_connector_footprint_peer_candidates_use_typed_projection_owner() -> None:
    owner_path = HWREPO / "design_lint_connector_footprint_candidate_evidence.py"
    service_path = HWREPO / "design_lint_connector_footprint_candidates.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.name)
    service_tree = ast.parse(service_path.read_text(encoding="utf-8"), filename=service_path.name)

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(service_path) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "project_connector_footprint_peer_pin_evidence"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_types"
        and "CandidateEvidenceProjection" in {alias.name for alias in node.names}
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "ConnectorFootprintPeerPinCandidate"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_connector_footprint_candidate_evidence"
        and "connector_footprint_peer_pin_candidate" in {alias.name for alias in node.names}
        for node in service_tree.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "connector_footprint_peer_pin_candidate"
        for node in ast.walk(service_tree)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(service_tree)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(service_tree)
    )


def test_peer_pin_net_index_uses_the_canonical_netlist_owner() -> None:
    index_consumers = (
        "connector_footprint_peer_pins.py",
        "design_lint_connector_footprint_peer_metadata_evidence.py",
        "design_lint_connector_footprint_named_divergence_evidence.py",
        "design_lint_connector_unanchored_source_evidence.py",
    )
    for filename in index_consumers:
        tree = ast.parse((HWREPO / filename).read_text(encoding="utf-8"), filename=filename)
        imports = {
            alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "netlist_pin_assignments"
            for alias in node.names
        }
        assert "netlist_pin_net_index" in imports, (
            f"{filename} must reuse the canonical source-netlist index"
        )

    assignments = HWREPO / "connector_footprint_peer_assignments.py"
    assignment_tree = ast.parse(assignments.read_text(encoding="utf-8"), filename=assignments.name)
    definitions = {node.name for node in assignment_tree.body if isinstance(node, ast.FunctionDef)}
    assert definitions == {"connector_footprint_peer_pin_assignments"}
    assert "NetlistPinNetIndex" in (HWREPO / "connector_footprint_peer_assignments.py").read_text(
        encoding="utf-8"
    )


def test_named_divergence_report_rows_have_theme_owned_source_and_adapter() -> None:
    model_path = HWREPO / "connector_footprint_named_divergence_report_models.py"
    adapter_path = HWREPO / "connector_footprint_named_divergence_report_candidates.py"
    for path in (model_path, adapter_path):
        assert line_count(path) < IMPLEMENTATION_MAX_LINES

    model_tree = ast.parse(model_path.read_text(encoding="utf-8"), filename=model_path.name)
    adapter_tree = ast.parse(adapter_path.read_text(encoding="utf-8"), filename=adapter_path.name)
    model_imports = {node.module for node in model_tree.body if isinstance(node, ast.ImportFrom)}
    adapter_imports = {
        node.module for node in adapter_tree.body if isinstance(node, ast.ImportFrom)
    }
    definitions = {node.name for node in model_tree.body if isinstance(node, ast.ClassDef)}

    assert "connector_identity" not in model_imports
    assert "connector_pin_roles" in model_imports
    assert {
        "ConnectorFootprintNamedDivergencePeerSource",
        "ConnectorFootprintNamedDivergenceCandidateSource",
    } <= definitions
    assert "connector_footprint_named_divergence_report_models" in adapter_imports
    assert "design_lint_connector_footprint_named_divergence_evidence" in adapter_imports

    coverage_models = HWREPO / "connector_peer_pin_models.py"
    finding_results = HWREPO / "connector_peer_pin_candidate_results.py"
    report_validation = HWREPO / "design_lint_report_connector_peer_pin_validation.py"
    assert "connector_footprint_named_divergence_report_models" in coverage_models.read_text(
        encoding="utf-8"
    )
    assert "connector_footprint_named_divergence_report_source" in finding_results.read_text(
        encoding="utf-8"
    )
    assert "connector_footprint_named_divergence_report_candidate" in report_validation.read_text(
        encoding="utf-8"
    )


def test_named_all_open_report_rows_have_theme_owned_source_and_adapter() -> None:
    model_path = HWREPO / "connector_footprint_all_open_report_models.py"
    adapter_path = HWREPO / "connector_footprint_all_open_report_candidates.py"
    for path in (model_path, adapter_path):
        assert line_count(path) < IMPLEMENTATION_MAX_LINES

    model_tree = ast.parse(model_path.read_text(encoding="utf-8"), filename=model_path.name)
    adapter_tree = ast.parse(adapter_path.read_text(encoding="utf-8"), filename=adapter_path.name)
    model_imports = {node.module for node in model_tree.body if isinstance(node, ast.ImportFrom)}
    adapter_imports = {
        node.module for node in adapter_tree.body if isinstance(node, ast.ImportFrom)
    }
    model_definitions = {node.name for node in model_tree.body if isinstance(node, ast.ClassDef)}
    adapter_definitions = {
        node.name for node in adapter_tree.body if isinstance(node, ast.FunctionDef)
    }

    assert "connector_identity" not in model_imports
    assert "connector_pin_roles" in model_imports
    assert {
        "ConnectorFootprintAllOpenPeerSource",
        "ConnectorFootprintAllOpenAnchorSource",
        "ConnectorFootprintAllOpenCandidateSource",
    } <= model_definitions
    assert "connector_footprint_all_open_report_models" in adapter_imports
    assert {
        "connector_footprint_all_open_report_source",
        "connector_footprint_all_open_report_candidate",
        "project_connector_footprint_all_open_report_source",
    } <= adapter_definitions

    live_evidence = HWREPO / "design_lint_connector_footprint_all_open_candidate_evidence.py"
    finding_results = HWREPO / "connector_peer_pin_candidate_results.py"
    coverage_models = HWREPO / "connector_peer_pin_models.py"
    report_validation = HWREPO / "design_lint_report_connector_peer_pin_validation.py"
    assert "connector_footprint_all_open_report_candidates" in live_evidence.read_text(
        encoding="utf-8"
    )
    assert "connector_footprint_all_open_report_source" in finding_results.read_text(
        encoding="utf-8"
    )
    assert "footprint_named_all_open_candidate_sources" in coverage_models.read_text(
        encoding="utf-8"
    )
    assert "connector_footprint_all_open_report_candidate" in report_validation.read_text(
        encoding="utf-8"
    )


def test_generic_footprint_report_rows_have_a_theme_owned_source_route() -> None:
    model_path = HWREPO / "connector_footprint_peer_coverage_models.py"
    adapter_path = HWREPO / "connector_footprint_peer_pin_report_candidates.py"
    for path in (model_path, adapter_path):
        assert line_count(path) < IMPLEMENTATION_MAX_LINES

    model_text = model_path.read_text(encoding="utf-8")
    adapter_text = adapter_path.read_text(encoding="utf-8")
    assert "class ConnectorFootprintPeerPinCoverage" in model_text
    assert "class ConnectorFootprintPeerPinCandidateSource" in model_text
    assert "connector_footprint_peer_pin_candidate" in adapter_text
    assert "project_connector_footprint_peer_pin_evidence" in adapter_text

    compatibility_model = HWREPO / "connector_peer_pin_models.py"
    assert (
        "from .connector_footprint_peer_coverage_models import ConnectorFootprintPeerPinCoverage"
        in (compatibility_model.read_text(encoding="utf-8"))
    )
    live_coverage = HWREPO / "connector_footprint_peer_coverage.py"
    assert (
        "from .connector_footprint_peer_coverage_models import ConnectorFootprintPeerPinCoverage"
        in (live_coverage.read_text(encoding="utf-8"))
    )
    finding_results = HWREPO / "connector_peer_pin_candidate_results.py"
    assert "connector_footprint_peer_pin_report_source" in finding_results.read_text(
        encoding="utf-8"
    )
    report_validation = HWREPO / "design_lint_report_connector_peer_pin_validation.py"
    assert "connector_footprint_peer_pin_report_candidate" in report_validation.read_text(
        encoding="utf-8"
    )
