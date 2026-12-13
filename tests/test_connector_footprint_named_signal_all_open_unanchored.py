"""Review named signal contacts open across unanchored connector aliases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import lint_report, named_signal_all_open_netlist

RULE_ID = "connector.footprint_named_signal_all_open_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _unanchored_source():
    return named_signal_all_open_netlist(anchor_assignments=("PORT_A", "PORT_B"))


def _review_policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project opts into unanchored named-signal review.",
            ),
        )
    )


def test_unanchored_named_signal_all_open_is_default_off_review_candidate() -> None:
    report = lint_report(_unanchored_source())
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"
    assert finding.evidence["assignments"] == (
        "J1.2=<unassigned>",
        "J2.2=<unassigned>",
    )
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert finding.evidence["pin_electrical_type"] == ("output",)
    assert "no other pin has one common assigned net" in finding.message

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.named_signal_all_open_peer_pin_group_count == 1
    assert alias.named_signal_all_open_finding_count == 0
    assert alias.unanchored_named_signal_all_open_peer_pin_group_count == 1
    assert alias.unanchored_named_signal_all_open_finding_count == 1


@pytest.mark.parametrize(
    "source",
    (
        named_signal_all_open_netlist(anchor_assignments=("GND", "GND")),
        named_signal_all_open_netlist(target_assignments=("TX_A", "TX_B")),
        named_signal_all_open_netlist(target_assignments=("TX_A", None)),
        named_signal_all_open_netlist(function="Pin_2"),
        named_signal_all_open_netlist(function="VDD"),
        named_signal_all_open_netlist(function="GND"),
        named_signal_all_open_netlist(electrical_type="power_in"),
        named_signal_all_open_netlist(electrical_type="power_out"),
        named_signal_all_open_netlist(electrical_type="passive"),
        named_signal_all_open_netlist(electrical_type="free"),
        named_signal_all_open_netlist(electrical_type="unspecified"),
        named_signal_all_open_netlist(ambiguous_target=True),
        named_signal_all_open_netlist(incomplete_inventory=True),
        named_signal_all_open_netlist(missing_metadata_pin="J2.2"),
        named_signal_all_open_netlist(dnp=("J2",)),
        named_signal_all_open_netlist(part_id="SYNTHETIC-SIGNAL-ALL-OPEN-001"),
    ),
)
def test_anchored_assigned_or_ineligible_signals_are_controls(source) -> None:
    assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}


def test_unanchored_named_signal_all_open_supports_policy_and_exact_ignore() -> None:
    source = _unanchored_source()
    finding = next(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    review_policy = _review_policy()
    review = lint_report(source, review_policy)
    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic policy exercises an explicit blocking override.",
                ),
            )
        ),
    )
    disabled = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic policy exercises an explicit off override.",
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
                    reason="Synthetic policy records this contact as intentionally unused.",
                ),
            ),
        ),
    )

    assert review.status == "REVIEW"
    assert next(item for item in review.findings if item.rule_id == RULE_ID).disposition == "OPEN"
    assert blocked.status == "FAIL"
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"
    assert (
        next(item for item in disabled.findings if item.rule_id == RULE_ID).disposition
        == "RULE_OFF"
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


def test_unanchored_named_signal_all_open_is_stable_under_mapping_order() -> None:
    source = _unanchored_source()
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
    first = next(
        item for item in lint_report(source, _review_policy()).findings if item.rule_id == RULE_ID
    )
    second = next(
        item
        for item in lint_report(reordered, _review_policy()).findings
        if item.rule_id == RULE_ID
    )

    assert (first.fingerprint, first.evidence) == (second.fingerprint, second.evidence)
