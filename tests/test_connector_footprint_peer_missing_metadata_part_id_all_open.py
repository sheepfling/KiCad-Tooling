"""All-open peer review when distinct connector symbols share an exact PART_ID."""

from __future__ import annotations

import pytest

from tests.connector_footprint_peer_support import lint_report
from tests.design_lint_fixtures.connector_peer_missing_metadata_open import (
    missing_metadata_open_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]

RULE_ID = "connector.footprint_peer_pin_missing_metadata_all_open"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_distinct_symbols_with_matching_part_id_allow_unanchored_missing_metadata_review() -> None:
    observed = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        part_ids=("SYNTHETIC-PART-42", "SYNTHETIC-PART-42"),
    )

    findings = tuple(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    assert findings[0].evidence["part_id"] == ("SYNTHETIC-PART-42",)
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    assert "same exact PART_ID" in findings[0].message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_matching_part_id_peers_stay_quiet_with_complete_metadata_or_mismatched_identity() -> None:
    complete = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        missing_fields=(),
        part_ids=("SYNTHETIC-PART-42", "SYNTHETIC-PART-42"),
    )
    mismatched = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        part_ids=("SYNTHETIC-PART-42", "SYNTHETIC-PART-43"),
    )

    assert not any(item.rule_id == RULE_ID for item in lint_report(complete).findings)
    assert not any(item.rule_id == RULE_ID for item in lint_report(mismatched).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_part_id_only_peer_finding_is_stable_under_mapping_order() -> None:
    observed = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        part_ids=("SYNTHETIC-PART-42", "SYNTHETIC-PART-42"),
    )
    reversed_observed = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
        }
    )
    original = next(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)
    reordered = next(
        item for item in lint_report(reversed_observed).findings if item.rule_id == RULE_ID
    )

    assert (reordered.fingerprint, reordered.evidence) == (original.fingerprint, original.evidence)
