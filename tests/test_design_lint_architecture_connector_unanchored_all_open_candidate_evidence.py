"""Guard the source evidence and predicate owners of unanchored peer lint."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.architecture,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.generic_peer_pin_all_open_unanchored"
PREDICATE_OWNER = (
    "kicad_tooling/hwrepo/connector_peer_pin_all_open_unanchored.py#"
    "unanchored_all_open_generic_connector_peer_pin_candidates"
)
EVIDENCE_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connector_unanchored_all_open_candidate_evidence.py#"
    "project_unanchored_all_open_peer_pin_evidence"
)


def test_unanchored_all_open_rule_has_focused_predicate_and_evidence_owners() -> None:
    catalog_rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    predicate_path = HWREPO / "connector_peer_pin_all_open_unanchored.py"
    evidence_path = HWREPO / "design_lint_connector_unanchored_all_open_candidate_evidence.py"

    assert catalog_rule.implementation_owner == PREDICATE_OWNER
    assert PREDICATE_OWNER in catalog_rule.implementation_refs
    assert EVIDENCE_OWNER in catalog_rule.implementation_refs
    assert line_count(predicate_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(evidence_path) < IMPLEMENTATION_MAX_LINES
    assert catalog_rule.theme == "connectors"
