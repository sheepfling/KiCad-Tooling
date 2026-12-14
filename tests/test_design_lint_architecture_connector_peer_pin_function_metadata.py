"""Guard typed ownership for connector peer pin-function metadata reviews."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.footprint_peer_pin_function_metadata_incomplete"
OWNER = "kicad_tooling/hwrepo/connector_footprint_peer_pin_function_metadata.py"
SUPPORT = "kicad_tooling/hwrepo/connector_footprint_peer_pin_function_support.py"
DISPATCHER = "kicad_tooling/hwrepo/design_lint_connector_footprint_candidates.py"


def test_peer_function_metadata_rule_has_a_focused_source_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    owner_path = HWREPO / "connector_footprint_peer_pin_function_metadata.py"
    support_path = HWREPO / "connector_footprint_peer_pin_function_support.py"
    dispatcher_path = HWREPO / "design_lint_connector_footprint_candidates.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.name)
    dispatcher_tree = ast.parse(
        dispatcher_path.read_text(encoding="utf-8"),
        filename=dispatcher_path.name,
    )
    imports_owner = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "connector_footprint_peer_pin_function_metadata"
        and any(
            alias.name == "connector_footprint_peer_pin_function_metadata_gaps"
            for alias in node.names
        )
        for node in dispatcher_tree.body
    )
    dispatches_owner = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "connector_footprint_peer_pin_function_metadata_gaps"
        for node in ast.walk(dispatcher_tree)
    )
    definitions = {
        node.name
        for node in ast.walk(owner_tree)
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
    }

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(support_path) < IMPLEMENTATION_MAX_LINES
    assert imports_owner and dispatches_owner
    assert (
        rule.implementation_owner == f"{OWNER}#connector_footprint_peer_pin_function_metadata_gaps"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert f"{OWNER}#ConnectorFootprintPeerPinFunctionMetadataEvidence" in rule.implementation_refs
    assert f"{OWNER}#ConnectorFootprintPeerPinFunctionMetadataCandidate" in rule.implementation_refs
    assert f"{SUPPORT}#connector_footprint_peer_pin_function_rows" in rule.implementation_refs
    assert f"{DISPATCHER}#connector_footprint_peer_pin_candidates" in rule.implementation_refs
    assert "ConnectorFootprintPeerPinFunctionMetadataEvidence" in definitions
    assert "ConnectorFootprintPeerPinFunctionMetadataCandidate" in definitions
