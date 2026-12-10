"""Review supply-named passive contacts split across connector aliases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_support import (
    lint_report,
    named_passive_contact_divergence_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]

RULE_ID = "connector.footprint_passive_supply_assignment_divergence"


def _review_policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic fixture opts in to passive supply peer evidence.",
            ),
        )
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_split_passive_vcc_contact_is_reviewed_with_common_peer_anchor() -> None:
    source = named_passive_contact_divergence_netlist(function="VCC")
    report = lint_report(source, _review_policy())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert (
        finding.subject == "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2 (VCC)"
    )
    assert finding.evidence["assignments"] == ("J1.2=AUX_A", "J2.2=AUX_B")
    assert finding.evidence["pin_electrical_type"] == ("passive",)
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "should be joined" in finding.message
    assert not any(
        item.rule_id == "connector.footprint_named_passive_assignment_divergence"
        for item in report.findings
    )

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.named_passive_different_assignment_pin_group_count == 1
    assert alias.unanchored_named_passive_divergence_pin_group_count == 0
    assert alias.named_passive_divergence_finding_count == 1


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_split_supply_contacts_without_complete_anchor_or_passive_role_stay_quiet() -> None:
    controls = (
        named_passive_contact_divergence_netlist(function="VCC", target_assignments=("VCC", "VCC")),
        named_passive_contact_divergence_netlist(
            function="VCC", anchor_assignments=("GND_A", "GND_B")
        ),
        named_passive_contact_divergence_netlist(function="VCC", electrical_type="power_in"),
        named_passive_contact_divergence_netlist(function="AUX_DETECT"),
        named_passive_contact_divergence_netlist(function="GND"),
        named_passive_contact_divergence_netlist(function="VCC", target_assignments=(None, None)),
        named_passive_contact_divergence_netlist(function="VCC", ambiguous_target=True),
        named_passive_contact_divergence_netlist(function="VCC", incomplete_inventory=True),
        named_passive_contact_divergence_netlist(function="VCC", missing_metadata_pin="J2.2"),
        named_passive_contact_divergence_netlist(function="VCC", dnp=("J2",)),
        named_passive_contact_divergence_netlist(function="VCC", part_id="SYNTHETIC-SUPPLY-001"),
    )
    for source in controls:
        report = lint_report(source, _review_policy())
        assert RULE_ID not in {item.rule_id for item in report.findings}

    unanchored = lint_report(controls[1], _review_policy()).connector_peer_pin_coverage
    assert unanchored is not None
    alias = unanchored.footprint_alias_coverage
    assert alias.named_passive_different_assignment_pin_group_count == 1
    assert alias.unanchored_named_passive_divergence_pin_group_count == 1
    assert alias.named_passive_divergence_finding_count == 0


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_supply_divergence_is_stable_under_mapping_order() -> None:
    source = named_passive_contact_divergence_netlist(function="VBUS")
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
def test_passive_supply_divergence_obeys_project_policy_and_exact_ignore() -> None:
    source = named_passive_contact_divergence_netlist(function="VCC")
    default = lint_report(source)
    finding = next(
        item for item in lint_report(source, _review_policy()).findings if item.rule_id == RULE_ID
    )
    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic fixture records review of split passive supply contacts.",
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
                    reason="Synthetic fixture exercises a project override.",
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
                    reason="Synthetic fixture opts in to exact-ignore review.",
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic fixture records intentional split supplies.",
                ),
            ),
        ),
    )

    assert default.status == "REVIEW"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "RULE_OFF" for item in default.findings
    )
    assert any(item.rule_id == "connector.repeated_pin_function" for item in default.findings)
    assert blocked.status == "FAIL"
    assert disabled.status == "REVIEW"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "RULE_OFF" for item in disabled.findings
    )
    assert ignored.status == "REVIEW"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "IGNORED" for item in ignored.findings
    )
