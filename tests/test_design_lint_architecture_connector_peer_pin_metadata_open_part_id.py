"""Guard ownership and selector coverage for exact-part open metadata lint."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

RULE_ID = "connector.footprint_peer_pin_metadata_open_part_id"
UNANCHORED_RULE_ID = "connector.footprint_peer_pin_metadata_open_part_id_without_anchor"
OWNER = "kicad_tooling/hwrepo/connector_footprint_peer_pin_metadata_open_part_id.py"
DISPATCHER = "kicad_tooling/hwrepo/design_lint_connector_footprint_candidates.py"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
    pytest.mark.evidence_lint,
]


@pytest.mark.design_lint_rule(rule_id=UNANCHORED_RULE_ID)
def test_rule_has_a_focused_theme_owner_and_dispatcher() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    owner_path = HWREPO / "connector_footprint_peer_pin_metadata_open_part_id.py"
    dispatcher_path = HWREPO / "design_lint_connector_footprint_candidates.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.name)
    dispatcher_tree = ast.parse(
        dispatcher_path.read_text(encoding="utf-8"), filename=dispatcher_path.name
    )
    definitions = {
        node.name
        for node in ast.walk(owner_tree)
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
    }
    imports_owner = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "connector_footprint_peer_pin_metadata_open_part_id"
        and any(
            alias.name == "connector_footprint_peer_pin_metadata_open_part_id_outliers"
            for alias in node.names
        )
        for node in dispatcher_tree.body
    )
    dispatches_owner = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "connector_footprint_peer_pin_metadata_open_part_id_outliers"
        for node in ast.walk(dispatcher_tree)
    )

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(dispatcher_path) < IMPLEMENTATION_MAX_LINES
    assert imports_owner and dispatches_owner
    assert (
        rule.implementation_owner
        == f"{OWNER}#connector_footprint_peer_pin_metadata_open_part_id_outliers"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert f"{OWNER}#ConnectorPeerMetadataOpenPartIdEvidence" in rule.implementation_refs
    assert f"{OWNER}#ConnectorPeerMetadataOpenPartIdCandidate" in rule.implementation_refs
    assert "connector" in str(rule.theme)
    assert "ConnectorPeerMetadataOpenPartIdEvidence" in definitions
    assert "ConnectorPeerMetadataOpenPartIdCandidate" in definitions
    assert (
        "connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers" in definitions
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "connector_footprint_peer_pin_metadata_open_part_id"
        and any(
            alias.name
            == "connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers"
            for alias in node.names
        )
        for node in dispatcher_tree.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id
        == "connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers"
        for node in ast.walk(dispatcher_tree)
    )

    unanchored_rule = next(
        item for item in rule_catalog().rules if item.rule_id == UNANCHORED_RULE_ID
    )
    unanchored_owner = (
        f"{OWNER}#connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers"
    )
    assert unanchored_rule.default_mode == "off"
    assert unanchored_rule.implementation_owner == unanchored_owner
    assert unanchored_owner in unanchored_rule.implementation_refs


def test_rule_selector_collects_its_dedicated_fault_and_control_suite() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=("tests/test_connector_footprint_peer_pin_metadata_open_part_id.py",),
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "test_exact_part_open_metadata_difference_is_localized_as_review" in result.stdout
    assert "test_ambiguous_or_inapplicable_peer_evidence_stays_quiet" in result.stdout


@pytest.mark.design_lint_rule(rule_id=UNANCHORED_RULE_ID)
def test_unanchored_rule_selector_collects_its_fault_and_control_suite() -> None:
    result = collect_rule_nodes(
        UNANCHORED_RULE_ID,
        test_paths=("tests/test_connector_footprint_peer_pin_metadata_open_without_anchor.py",),
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        "test_anchorless_exact_part_open_metadata_difference_is_an_opt_in_review" in result.stdout
    )
    assert "test_inapplicable_or_non_open_anchorless_cases_stay_quiet" in result.stdout
