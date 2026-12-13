"""Opt-in review for unanchored named signal splits across connector peers."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import lint_report, peer_netlist
from tests.design_lint_fixtures.connector_footprint_named_signal_unanchored_divergence import (
    unanchored_named_signal_divergence_netlist,
)

RULE_ID = "connector.footprint_named_signal_assignment_divergence_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_unanchored_named_signal_splits_are_opt_in_review_candidates() -> None:
    report = lint_report(unanchored_named_signal_divergence_netlist())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "PASS", tuple(
        (item.rule_id, item.disposition, item.subject) for item in report.findings
    )
    assert len(findings) == 2
    assert all(item.mode == "off" and item.disposition == "RULE_OFF" for item in findings)
    assert {item.evidence["pin_function"] for item in findings} == {
        ("CHANNEL_ALPHA",),
        ("CHANNEL_BETA",),
    }
    assert all(item.evidence["common_anchor_pin_numbers"] == () for item in findings)
    assert {item.evidence["assignments"] for item in findings} == {
        ("J1.1=CHANNEL_ALPHA_LEFT", "J2.1=CHANNEL_ALPHA_RIGHT"),
        ("J1.2=CHANNEL_BETA_LEFT", "J2.2=CHANNEL_BETA_RIGHT"),
    }
    assert all("should be joined" in item.message for item in findings)

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.named_signal_different_assignment_pin_group_count == 2
    assert alias.named_signal_divergence_finding_count == 0
    assert alias.unanchored_named_signal_divergence_pin_group_count == 2
    assert alias.unanchored_named_signal_divergence_finding_count == 2


def test_anchored_common_or_ineligible_signal_assignments_are_controls() -> None:
    controls = (
        peer_netlist(
            assignments=(("GND", "GND"), ("UART_TX_A", "UART_TX_B")),
            functions=("GND", "UART_TX"),
            electrical_types=("passive", "output"),
        ),
        peer_netlist(
            assignments=(("UART_TX", "UART_TX"), ("UART_RX", "UART_RX")),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "input"),
        ),
        peer_netlist(
            assignments=(("PORT_A", "PORT_B"), ("AUX_A", "AUX_B")),
            functions=("Pin_1", "Pin_2"),
            electrical_types=("output", "output"),
        ),
        peer_netlist(
            assignments=(("VDD_A", "VDD_B"), ("RET_A", "RET_B")),
            functions=("VDD", "GND"),
            electrical_types=("power_in", "passive"),
        ),
        peer_netlist(
            assignments=(("UART_TX", "UART_TX"), ("RX_A", None)),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "input"),
        ),
        peer_netlist(
            assignments=(("TX_A", "TX_B"), ("UART_RX", "UART_RX")),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "passive"),
        ),
        peer_netlist(
            assignments=(("TX_A", "TX_B"), ("RX_A", "RX_B")),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "input"),
            dnp=("J2",),
        ),
        peer_netlist(
            assignments=(("TX_A", "TX_B"), ("RX_A", "RX_B")),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "input"),
            part_id="SYNTHETIC-PORT-001",
        ),
        peer_netlist(
            assignments=(("TX_A", "TX_B"), ("RX_A", "RX_B")),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "input"),
            incomplete_inventory=True,
        ),
        peer_netlist(
            assignments=(("TX_A", "TX_B"), ("RX_A", "RX_B")),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "input"),
            missing_metadata_pin="J2.1",
        ),
        peer_netlist(
            assignments=(("TX_A", "TX_B"), ("UART_RX", "UART_RX")),
            functions=("UART_TX", "UART_RX"),
            electrical_types=("output", "input"),
            ambiguous_pin="J1.1",
        ),
    )

    for source in controls:
        assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}


@pytest.mark.parametrize(
    "electrical_type",
    ("input", "output", "bidirectional", "tri_state", "open_collector", "open_emitter"),
)
def test_explicit_native_signal_types_are_supported(electrical_type: str) -> None:
    source = peer_netlist(
        assignments=(("ALPHA_LEFT", "ALPHA_RIGHT"), ("BETA_LEFT", "BETA_RIGHT")),
        functions=("CHANNEL_ALPHA", "Pin_2"),
        electrical_types=(electrical_type, "passive"),
    )
    findings = tuple(item for item in lint_report(source).findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    assert findings[0].evidence["pin_electrical_type"] == (electrical_type,)


def test_unanchored_named_signal_candidates_obey_policy_and_exact_ignore() -> None:
    source = unanchored_named_signal_divergence_netlist()
    finding = next(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project requests an explicit peer-port review.",
            ),
        )
    )
    reviewed = lint_report(source, review_policy)
    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project acceptance policy blocks unresolved peer splits.",
                ),
            )
        ),
    )
    ignored = lint_report(
        source,
        DesignLintPolicy(
            rules=review_policy.rules,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic disposition retains intentionally separated ports.",
                ),
            ),
        ),
    )

    assert reviewed.status == "REVIEW"
    assert blocked.status == "FAIL"
    ignored_candidates = tuple(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert ignored.status == "REVIEW"
    assert sum(item.disposition == "IGNORED" for item in ignored_candidates) == 1
    assert sum(item.disposition == "OPEN" for item in ignored_candidates) == 1


def test_unanchored_named_signal_candidate_is_stable_under_mapping_order() -> None:
    source = unanchored_named_signal_divergence_netlist()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
        }
    )
    first = tuple(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    second = tuple(item for item in lint_report(reordered).findings if item.rule_id == RULE_ID)

    assert tuple((item.fingerprint, item.evidence) for item in first) == tuple(
        (item.fingerprint, item.evidence) for item in second
    )
