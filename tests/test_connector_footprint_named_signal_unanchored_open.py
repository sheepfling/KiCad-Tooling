"""Opt-in review for named signal opens without a peer assignment anchor."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import lint_report
from tests.design_lint_fixtures.connector_footprint_named_signal_unanchored_open import (
    unanchored_named_signal_open_netlist,
)

RULE_ID = "connector.footprint_named_signal_open_outlier_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_unanchored_named_signal_open_is_opt_in_review_candidate() -> None:
    report = lint_report(unanchored_named_signal_open_netlist())
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "PASS"
    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"
    assert finding.evidence["assignments"] == ("J1.1=UART_TX_A", "J2.1=<unassigned>")
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert "no common-net anchor" in finding.message
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    assert coverage.footprint_alias_coverage.unanchored_named_signal_open_finding_count == 1


def test_anchored_all_open_and_ineligible_signal_opens_are_controls() -> None:
    anchored = unanchored_named_signal_open_netlist(
        assignments=(("UART_TX_A", None), ("PORT", "PORT"))
    )
    controls = (
        anchored,
        unanchored_named_signal_open_netlist(assignments=((None, None), ("A", "B"))),
        unanchored_named_signal_open_netlist(assignments=(("UART_TX", "UART_TX"), ("A", "B"))),
        unanchored_named_signal_open_netlist(pin_function="Pin_1"),
        unanchored_named_signal_open_netlist(pin_function="VCC"),
        unanchored_named_signal_open_netlist(pin_function="GND"),
        unanchored_named_signal_open_netlist(electrical_type="passive"),
        unanchored_named_signal_open_netlist(electrical_type="power_out"),
        unanchored_named_signal_open_netlist(dnp=("J2",)),
        unanchored_named_signal_open_netlist(part_id="SYNTHETIC-PORT-001"),
        unanchored_named_signal_open_netlist(incomplete_inventory=True),
        unanchored_named_signal_open_netlist(missing_metadata_pin="J2.1"),
        unanchored_named_signal_open_netlist(ambiguous_pin="J1.1"),
    )

    for index, source in enumerate(controls):
        assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}, index


@pytest.mark.parametrize(
    "electrical_type",
    ("input", "output", "bidirectional", "tri_state", "open_collector", "open_emitter"),
)
def test_explicit_native_signal_electrical_types_are_supported(electrical_type: str) -> None:
    report = lint_report(unanchored_named_signal_open_netlist(electrical_type=electrical_type))

    assert RULE_ID in {item.rule_id for item in report.findings}


def test_unanchored_named_signal_open_obeys_mode_and_exact_ignore() -> None:
    source = unanchored_named_signal_open_netlist()
    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project requests review of unanchored named signal peers.",
            ),
        )
    )
    reviewed = lint_report(source, review_policy)
    finding = next(item for item in reviewed.findings if item.rule_id == RULE_ID)
    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project blocks unresolved named signal peer opens.",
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
                    reason="Synthetic project records a reviewed connector exception.",
                ),
            ),
        ),
    )

    assert reviewed.status == "REVIEW"
    assert finding.disposition == "OPEN"
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == (
        "IGNORED"
    )


def test_unanchored_named_signal_open_is_stable_under_mapping_order() -> None:
    source = unanchored_named_signal_open_netlist()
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
    first = next(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    second = next(item for item in lint_report(reordered).findings if item.rule_id == RULE_ID)

    assert (first.fingerprint, first.evidence, first.message) == (
        second.fingerprint,
        second.evidence,
        second.message,
    )
