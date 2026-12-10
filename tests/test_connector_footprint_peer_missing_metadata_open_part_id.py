"""PART_ID-scoped no-anchor controls for partial-open connector peers."""

from __future__ import annotations

import pytest

from tests.connector_footprint_peer_support import lint_report
from tests.design_lint_fixtures.connector_peer_missing_metadata_open import (
    missing_metadata_open_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]

RULE_ID = "connector.footprint_peer_pin_missing_metadata_open_outlier"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_shared_part_id_allows_partial_open_review_without_common_anchor() -> None:
    report = lint_report(
        missing_metadata_open_peer_netlist(
            anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
            part_ids=("SYNTHETIC-PEER-42", "synthetic-peer-42"),
        )
    )
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.evidence["part_id"] == ("SYNTHETIC-PEER-42",)
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert finding.evidence["assignments"] == (
        "J1.1=UART_RX_NET",
        "J2.1=<unassigned>",
    )
    assert "share one exact PART_ID" in finding.message
    assert "do not establish a shared role" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "part_ids",
    ((None, None), ("SYNTHETIC-PEER-42", "SYNTHETIC-PEER-43")),
    ids=("absent", "mismatched"),
)
def test_unanchored_partial_open_without_exact_part_id_is_quiet(
    part_ids: tuple[str | None, str | None],
) -> None:
    report = lint_report(
        missing_metadata_open_peer_netlist(
            anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
            part_ids=part_ids,
        )
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("target_assignments", "missing_fields"),
    ((("SHARED_PORT", "SHARED_PORT"), ("pin_function",)), (("UART_RX_NET", None), ())),
    ids=("common-target", "complete-metadata"),
)
def test_part_id_no_anchor_requires_partial_open_and_missing_metadata(
    target_assignments: tuple[str | None, str | None],
    missing_fields: tuple[str, ...],
) -> None:
    report = lint_report(
        missing_metadata_open_peer_netlist(
            target_assignments=target_assignments,
            anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
            missing_fields=missing_fields,
            part_ids=("SYNTHETIC-PEER-42", "SYNTHETIC-PEER-42"),
        )
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_part_id_no_anchor_finding_is_stable_under_mapping_order() -> None:
    observed = missing_metadata_open_peer_netlist(
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        part_ids=("SYNTHETIC-PEER-42", "SYNTHETIC-PEER-42"),
    )
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    original = next(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)
    shuffled = next(item for item in lint_report(reordered).findings if item.rule_id == RULE_ID)

    assert (shuffled.fingerprint, shuffled.evidence) == (original.fingerprint, original.evidence)
