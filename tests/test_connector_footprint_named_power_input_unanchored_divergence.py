"""Review unanchored named power-input splits without duplicated voltage prompts."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import lint_report, peer_netlist

RULE_ID = "connector.footprint_named_power_input_assignment_divergence_unanchored"
SAME_VOLTAGE_RULE_ID = "connector.footprint_same_voltage_power_input_unanchored"
DISTINCT_VOLTAGE_RULE_ID = "connector.footprint_distinct_voltage_power_input_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _unanchored_power_input_split(
    *,
    target_assignments: tuple[str | None, str | None] = (
        "SOURCE_DOMAIN_ALPHA",
        "SOURCE_DOMAIN_BETA",
    ),
    anchor_assignments: tuple[str | None, str | None] = ("REFERENCE_A", "REFERENCE_B"),
    function: str = "BIAS_IN",
    electrical_type: str = "power_in",
    part_id: str | None = None,
    dnp: tuple[str, ...] = (),
    incomplete_inventory: bool = False,
    missing_metadata_pin: str | None = None,
    ambiguous_pin: str | None = None,
):
    return peer_netlist(
        assignments=(anchor_assignments, target_assignments),
        functions=("AUX_REF", function),
        electrical_types=("passive", electrical_type),
        part_id=part_id,
        dnp=dnp,
        incomplete_inventory=incomplete_inventory,
        missing_metadata_pin=missing_metadata_pin,
        ambiguous_pin=ambiguous_pin,
    )


def test_unanchored_power_input_split_without_voltage_classification_is_reviewed() -> None:
    report = lint_report(_unanchored_power_input_split())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "PASS"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"
    assert finding.evidence["assignments"] == (
        "J1.2=SOURCE_DOMAIN_ALPHA",
        "J2.2=SOURCE_DOMAIN_BETA",
    )
    assert finding.evidence["pin_electrical_type"] == ("power_in",)
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert "same-voltage" in finding.message
    assert "should not be joined" in finding.message

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.unanchored_named_power_input_divergence_pin_group_count == 1
    assert alias.unanchored_general_named_power_input_divergence_pin_group_count == 1
    assert alias.unanchored_general_named_power_input_divergence_finding_count == 1
    assert alias.named_power_input_divergence_finding_count == 0


def test_voltage_specific_and_anchored_power_input_cases_remain_with_existing_rules() -> None:
    same_voltage = lint_report(_unanchored_power_input_split(target_assignments=("+3V3", "3.3V")))
    distinct_voltage = lint_report(_unanchored_power_input_split(target_assignments=("+3V3", "5V")))
    anchored = lint_report(
        _unanchored_power_input_split(anchor_assignments=("REFERENCE", "REFERENCE"))
    )

    assert RULE_ID not in {item.rule_id for item in same_voltage.findings}
    assert SAME_VOLTAGE_RULE_ID in {item.rule_id for item in same_voltage.findings}
    assert RULE_ID not in {item.rule_id for item in distinct_voltage.findings}
    assert DISTINCT_VOLTAGE_RULE_ID in {item.rule_id for item in distinct_voltage.findings}
    assert RULE_ID not in {item.rule_id for item in anchored.findings}
    assert "connector.footprint_named_power_input_assignment_divergence" in {
        item.rule_id for item in anchored.findings
    }


def test_common_or_ineligible_unanchored_power_inputs_are_controls() -> None:
    controls = (
        _unanchored_power_input_split(target_assignments=("SOURCE_DOMAIN", "SOURCE_DOMAIN")),
        _unanchored_power_input_split(function="Pin_2"),
        _unanchored_power_input_split(function="VCC"),
        _unanchored_power_input_split(function="GND"),
        _unanchored_power_input_split(electrical_type="power_out"),
        _unanchored_power_input_split(target_assignments=("SOURCE_DOMAIN_ALPHA", None)),
        _unanchored_power_input_split(ambiguous_pin="J1.2"),
        _unanchored_power_input_split(incomplete_inventory=True),
        _unanchored_power_input_split(missing_metadata_pin="J2.2"),
        _unanchored_power_input_split(dnp=("J2",)),
        _unanchored_power_input_split(part_id="SYNTHETIC-POWER-INPUT-001"),
    )
    for source in controls:
        assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}


def test_unanchored_power_input_candidate_obeys_policy_and_exact_ignore() -> None:
    source = _unanchored_power_input_split()
    finding = next(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic policy requests review of unclassified power-input peers.",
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
                    reason="Synthetic policy blocks unresolved power-input peer splits.",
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
                    reason="Synthetic policy records intentional input-domain separation.",
                ),
            ),
        ),
    )

    assert reviewed.status == "REVIEW"
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "IGNORED" for item in ignored.findings
    )


def test_unanchored_power_input_finding_is_stable_under_mapping_order() -> None:
    source = _unanchored_power_input_split()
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

    assert (first.fingerprint, first.evidence) == (second.fingerprint, second.evidence)
