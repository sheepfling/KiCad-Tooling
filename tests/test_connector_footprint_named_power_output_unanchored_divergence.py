"""Opt-in review for unanchored named power-output splits across connector peers."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import (
    lint_report,
    peer_netlist,
)

RULE_ID = "connector.footprint_named_power_output_assignment_divergence_unanchored"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _unanchored_output_split():
    return peer_netlist(
        assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
        functions=("AUX_REF", "AUX_OUT"),
        electrical_types=("passive", "power_out"),
    )


def test_unanchored_named_power_output_split_is_default_off_review_candidate() -> None:
    report = lint_report(_unanchored_output_split())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "PASS"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"
    assert finding.evidence["assignments"] == ("J1.2=OUTPUT_A", "J2.2=OUTPUT_B")
    assert finding.evidence["pin_electrical_type"] == ("power_out",)
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert "should be joined" in finding.message

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.named_power_output_different_assignment_pin_group_count == 1
    assert alias.named_power_output_divergence_finding_count == 0
    assert alias.unanchored_named_power_output_divergence_pin_group_count == 1
    assert alias.unanchored_named_power_output_divergence_finding_count == 1


def test_common_or_ineligible_power_output_assignments_are_controls() -> None:
    controls = (
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT", "OUTPUT")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_out"),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "Pin_2"),
            electrical_types=("passive", "power_out"),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "VDD"),
            electrical_types=("passive", "power_out"),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "GND"),
            electrical_types=("passive", "power_out"),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_in"),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "output"),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", None)),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_out"),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_out"),
            ambiguous_pin="J1.2",
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_out"),
            incomplete_inventory=True,
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_out"),
            missing_metadata_pin="J2.2",
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_out"),
            dnp=("J2",),
        ),
        peer_netlist(
            assignments=(("AUX_REF_A", "AUX_REF_B"), ("OUTPUT_A", "OUTPUT_B")),
            functions=("AUX_REF", "AUX_OUT"),
            electrical_types=("passive", "power_out"),
            part_id="SYNTHETIC-POWER-OUTPUT-002",
        ),
    )
    for source in controls:
        assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}


def test_unanchored_named_power_output_candidate_obeys_policy_and_exact_ignore() -> None:
    source = _unanchored_output_split()
    finding = next(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic policy requests review of unanchored power-output peers.",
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
                    reason="Synthetic policy blocks unresolved power-output peer splits.",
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
                    reason="Synthetic policy records intentional output-domain separation.",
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


def test_unanchored_named_power_output_finding_is_stable_under_mapping_order() -> None:
    source = _unanchored_output_split()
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
