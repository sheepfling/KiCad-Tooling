"""Guard source ownership for generic footprint-peer candidates."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinScanSource,
)
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintPeerPinCandidate,
    ConnectorFootprintPeerPinScanEvidence,
    project_connector_footprint_peer_pin_scan_evidence,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

RULE_ID = "connector.footprint_peer_pin_assignment_divergence"
OPEN_RULE_ID = "connector.footprint_peer_pin_open_outlier"
EVIDENCE_MODULE = "design_lint_connector_footprint_candidate_evidence.py"


def test_footprint_peer_source_evidence_uses_focused_theme_owners() -> None:
    evidence_path = HWREPO / EVIDENCE_MODULE
    tree = ast.parse(evidence_path.read_text(encoding="utf-8"), filename=EVIDENCE_MODULE)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(evidence_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "connector_footprint_peer_pin_types.py") < IMPLEMENTATION_MAX_LINES
    assert classes == {
        "ConnectorFootprintPeerPinCandidate",
        "ConnectorFootprintPeerPinScanEvidence",
    }
    assert "project_connector_footprint_peer_pin_scan_evidence" in functions
    assert ConnectorFootprintPeerPinScanSource.validate_current_source.__module__.endswith(
        "connector_footprint_peer_pin_types"
    )
    assert ConnectorFootprintPeerPinScanEvidence.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert ConnectorFootprintPeerPinCandidate.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )
    assert project_connector_footprint_peer_pin_scan_evidence.__module__.endswith(
        EVIDENCE_MODULE.removesuffix(".py")
    )


def test_footprint_peer_rule_catalog_names_its_scan_evidence_and_regression() -> None:
    rules = {
        item.rule_id: item
        for item in rule_catalog().rules
        if item.rule_id in {RULE_ID, OPEN_RULE_ID}
    }
    divergence = rules[RULE_ID]
    open_outlier = rules[OPEN_RULE_ID]

    expected_owner = (
        "kicad_tooling/hwrepo/connector_footprint_peer_pins.py#"
        "scan_connector_footprint_peer_pin_assignments"
    )
    assert divergence.default_mode == "review"
    assert open_outlier.default_mode == "review"
    assert divergence.implementation_owner == expected_owner
    assert open_outlier.implementation_owner == expected_owner
    assert (
        "tests.test_connector_footprint_peer_candidate_evidence."
        "test_divergence_candidate_retains_exact_scan_and_rejects_source_drift"
    ) in divergence.metamorphic_fixtures
    assert (
        "tests.test_connector_footprint_peer_candidate_evidence."
        "test_open_outlier_candidate_retains_exact_scan_and_rejects_source_drift"
    ) in open_outlier.metamorphic_fixtures
    assert (
        "tests.test_connector_footprint_peer_candidate_evidence."
        "test_divergence_candidate_retains_exact_scan_and_rejects_source_drift"
    ) in open_outlier.metamorphic_fixtures
    expected_refs = {
        (
            "kicad_tooling/hwrepo/connector_footprint_peer_pin_types.py#"
            "ConnectorFootprintPeerPinScanSource"
        ),
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#ConnectorFootprintPeerPinScanEvidence",
        f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#ConnectorFootprintPeerPinCandidate",
        (
            f"kicad_tooling/hwrepo/{EVIDENCE_MODULE}#"
            "project_connector_footprint_peer_pin_scan_evidence"
        ),
    }
    assert expected_refs <= set(divergence.implementation_refs)
    assert expected_refs <= set(open_outlier.implementation_refs)
