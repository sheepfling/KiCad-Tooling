"""Opt-in review for unanchored named power-input opens across connector aliases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import lint_report, peer_netlist
from tests.design_lint_fixtures.connector_footprint_named_power_input_unanchored_open import (
    three_peer_named_power_input_open_netlist,
    unanchored_named_power_input_open_netlist,
)

RULE_ID = "connector.footprint_named_power_input_open_outlier_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_unanchored_named_power_input_open_is_opt_in_review_candidate() -> None:
    source = unanchored_named_power_input_open_netlist()
    report = lint_report(source)
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "PASS"
    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"
    assert finding.evidence["assignments"] == ("J1.1=BIAS_RAIL", "J2.1=<unassigned>")
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert "no common-net anchor" in finding.message
    assert not any(item.rule_id == "connector.unconnected_power_input" for item in report.findings)

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.unanchored_open_peer_pin_group_count == 1
    assert alias.unanchored_named_power_input_open_finding_count == 1


def test_three_peer_power_input_open_is_reviewed_and_common_control_is_quiet() -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project requests review of three similar connector peers.",
            ),
        )
    )
    fault = lint_report(three_peer_named_power_input_open_netlist(third_peer_open=True), policy)
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].evidence["assignments"] == (
        "J1.1=BIAS_RAIL",
        "J2.1=BIAS_RAIL",
        "J3.1=<unassigned>",
    )
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()

    control = lint_report(three_peer_named_power_input_open_netlist(third_peer_open=False), policy)
    assert not any(item.rule_id == RULE_ID for item in control.findings)


def test_anchored_or_ineligible_power_input_opens_are_controls() -> None:
    anchored_open = peer_netlist(
        assignments=(("BIAS_RAIL", None), ("CHANNEL_IO", "CHANNEL_IO")),
        functions=("BIAS_IN", "CHANNEL_IO"),
        electrical_types=("power_in", "bidirectional"),
    )
    controls = (
        peer_netlist(
            assignments=(("BIAS_RAIL", "BIAS_RAIL"), ("PORT_ALPHA", "PORT_BETA")),
            functions=("BIAS_IN", "CHANNEL_IO"),
            electrical_types=("power_in", "bidirectional"),
        ),
        peer_netlist(
            assignments=((None, None), ("PORT_ALPHA", "PORT_BETA")),
            functions=("BIAS_IN", "CHANNEL_IO"),
            electrical_types=("power_in", "bidirectional"),
        ),
        unanchored_named_power_input_open_netlist(pin_function="Pin_1"),
        unanchored_named_power_input_open_netlist(pin_function="VCC"),
        unanchored_named_power_input_open_netlist(pin_function="GND"),
        unanchored_named_power_input_open_netlist(electrical_type="passive"),
        unanchored_named_power_input_open_netlist(electrical_type="power_out"),
        unanchored_named_power_input_open_netlist(dnp=("J2",)),
        unanchored_named_power_input_open_netlist(part_id="SYNTHETIC-PORT-001"),
        unanchored_named_power_input_open_netlist(incomplete_inventory=True),
        unanchored_named_power_input_open_netlist(missing_metadata_pin="J2.1"),
        unanchored_named_power_input_open_netlist(ambiguous_pin="J1.1"),
    )

    for source in (anchored_open, *controls):
        assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}

    anchored_report = lint_report(anchored_open)
    assert "connector.footprint_named_power_input_open_outlier" in {
        item.rule_id for item in anchored_report.findings
    }


def test_unanchored_named_power_input_open_obeys_mode_and_exact_ignore() -> None:
    source = unanchored_named_power_input_open_netlist()
    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project requests review of unlike connector power peers.",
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
                    reason="Synthetic project treats unresolved peer power opens as blocking.",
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
                    reason="Synthetic project records a reviewed connector-specific exception.",
                ),
            ),
        ),
    )

    assert reviewed.status == "REVIEW"
    assert finding.disposition == "OPEN"
    assert blocked.status == "FAIL"
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"
    assert ignored.status == "PASS"
    assert next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == (
        "IGNORED"
    )


def test_unanchored_named_power_input_open_is_stable_under_mapping_order() -> None:
    source = unanchored_named_power_input_open_netlist()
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
