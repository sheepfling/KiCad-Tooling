"""Configurable review for unanchored passive connector peer splits."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import (
    lint_report,
    named_passive_contact_divergence_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]

RULE_ID = "connector.footprint_named_passive_assignment_divergence_unanchored"


def _review_policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project opts into unanchored connector peer review.",
            ),
        )
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_passive_peer_split_is_default_off_and_reviewable() -> None:
    source = named_passive_contact_divergence_netlist(anchor_assignments=(None, None))
    default = lint_report(source)
    prompt = next(item for item in default.findings if item.rule_id == RULE_ID)

    assert default.status == "PASS"
    assert prompt.disposition == "RULE_OFF"
    assert prompt.evidence["assignments"] == ("J1.2=AUX_A", "J2.2=AUX_B")
    assert prompt.evidence["common_anchor_pin_numbers"] == ()
    assert "should be joined" in prompt.message

    reviewed = lint_report(source, _review_policy())
    finding = next(item for item in reviewed.findings if item.rule_id == RULE_ID)
    assert reviewed.status == "REVIEW"
    assert finding.disposition == "OPEN"
    coverage = reviewed.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.named_passive_different_assignment_pin_group_count == 1
    assert alias.named_passive_divergence_finding_count == 0
    assert alias.unanchored_named_passive_divergence_pin_group_count == 1
    assert alias.unanchored_named_passive_divergence_finding_count == 1


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_anchored_common_open_and_ineligible_passives_are_controls() -> None:
    controls = (
        named_passive_contact_divergence_netlist(),
        named_passive_contact_divergence_netlist(target_assignments=("AUX", "AUX")),
        named_passive_contact_divergence_netlist(target_assignments=("AUX_A", None)),
        named_passive_contact_divergence_netlist(target_assignments=(None, None)),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), function="Pin_2"
        ),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), function="VDD"
        ),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), function="GND"
        ),
        *(
            named_passive_contact_divergence_netlist(
                anchor_assignments=("PORT_A", "PORT_B"), electrical_type=value
            )
            for value in ("input", "output", "bidirectional", "power_in", "power_out")
        ),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), ambiguous_target=True
        ),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), incomplete_inventory=True
        ),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), missing_metadata_pin="J2.2"
        ),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), dnp=("J2",)
        ),
        named_passive_contact_divergence_netlist(
            anchor_assignments=("PORT_A", "PORT_B"), part_id="SYNTHETIC-PASSIVE-001"
        ),
    )
    for source in controls:
        assert RULE_ID not in {item.rule_id for item in lint_report(source).findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_passive_candidate_is_stable_under_mapping_order() -> None:
    source = named_passive_contact_divergence_netlist(anchor_assignments=(None, None))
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


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_passive_candidate_obeys_block_off_and_exact_ignore() -> None:
    source = named_passive_contact_divergence_netlist(anchor_assignments=(None, None))
    reviewed = lint_report(source, _review_policy())
    finding = next(item for item in reviewed.findings if item.rule_id == RULE_ID)
    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic acceptance gate exercises project policy.",
                ),
            )
        ),
    )
    ignored = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic project opts into the heuristic.",
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic record documents intentional port separation.",
                ),
            ),
        ),
    )

    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "IGNORED" for item in ignored.findings
    )
