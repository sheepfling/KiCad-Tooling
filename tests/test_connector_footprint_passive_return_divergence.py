"""Review split passive return assignments across matching connector aliases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore
from tests.connector_footprint_peer_support import (
    lint_report,
    named_passive_contact_divergence_netlist,
)
from tests.design_lint_fixtures.connector_passive_return_divergence import (
    RULE_ID,
    passive_return_divergence_policy,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_split_passive_return_is_reviewed_with_exact_peer_and_anchor_evidence() -> None:
    source = named_passive_contact_divergence_netlist(function="GND")
    report = lint_report(source, passive_return_divergence_policy())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert (
        finding.subject == "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2 (GND)"
    )
    assert finding.evidence["assignments"] == ("J1.2=AUX_A", "J2.2=AUX_B")
    assert finding.evidence["pin_electrical_type"] == ("passive",)
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "does not prove these returns must be bonded" in finding.message
    assert not any(
        item.rule_id == "connector.footprint_named_passive_assignment_divergence"
        for item in report.findings
    )
    assert any(item.rule_id == "connector.repeated_pin_function" for item in report.findings)

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.passive_return_different_assignment_pin_group_count == 1
    assert alias.unanchored_passive_return_divergence_pin_group_count == 0
    assert alias.passive_return_divergence_finding_count == 1


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_zero_volt_return_function_is_reviewed_on_unindexed_split_nets() -> None:
    source = named_passive_contact_divergence_netlist(
        function="0V", target_assignments=("RETURN_A", "RETURN_B")
    )
    report = lint_report(source, passive_return_divergence_policy())

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["assignments"] == ("J1.2=RETURN_A", "J2.2=RETURN_B")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_return_divergence_requires_a_passive_role_and_common_anchor() -> None:
    controls = (
        named_passive_contact_divergence_netlist(function="GND", target_assignments=("GND", "GND")),
        named_passive_contact_divergence_netlist(
            function="GND", anchor_assignments=("GND_A", "GND_B")
        ),
        named_passive_contact_divergence_netlist(function="GND", electrical_type="power_in"),
        named_passive_contact_divergence_netlist(function="GND_SHIELD"),
        named_passive_contact_divergence_netlist(function="AUX_DETECT"),
        named_passive_contact_divergence_netlist(function="GND", target_assignments=(None, None)),
        named_passive_contact_divergence_netlist(function="GND", ambiguous_target=True),
        named_passive_contact_divergence_netlist(function="GND", incomplete_inventory=True),
        named_passive_contact_divergence_netlist(function="GND", missing_metadata_pin="J2.2"),
        named_passive_contact_divergence_netlist(function="GND", dnp=("J2",)),
        named_passive_contact_divergence_netlist(function="GND", part_id="SYNTHETIC-RETURN-001"),
    )
    for source in controls:
        report = lint_report(source, passive_return_divergence_policy())
        assert RULE_ID not in {item.rule_id for item in report.findings}

    unanchored = lint_report(
        controls[1], passive_return_divergence_policy()
    ).connector_peer_pin_coverage
    assert unanchored is not None
    alias = unanchored.footprint_alias_coverage
    assert alias.passive_return_different_assignment_pin_group_count == 1
    assert alias.unanchored_passive_return_divergence_pin_group_count == 1
    assert alias.passive_return_divergence_finding_count == 0


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_split_return_keeps_the_existing_repeated_pin_review() -> None:
    source = named_passive_contact_divergence_netlist(
        function="GND",
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
    )

    report = lint_report(source, passive_return_divergence_policy())
    rule_ids = {item.rule_id for item in report.findings}

    assert RULE_ID not in rule_ids
    assert "connector.repeated_pin_function" in rule_ids
    assert "net.numbered_returns" not in rule_ids
    assert "net.return_labels_without_pin_roles" not in rule_ids
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.passive_return_different_assignment_pin_group_count == 1
    assert alias.unanchored_passive_return_divergence_pin_group_count == 1
    assert alias.passive_return_divergence_finding_count == 0


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_return_peer_stays_with_the_existing_unconnected_return_check() -> None:
    source = named_passive_contact_divergence_netlist(
        function="GND",
        target_assignments=(None, "RETURN_B"),
    )

    report = lint_report(source, passive_return_divergence_policy())

    assert RULE_ID not in {item.rule_id for item in report.findings}
    existing_return_finding = next(
        item for item in report.findings if item.rule_id == "connector.repeated_pin_function"
    )
    assert existing_return_finding.evidence["J1.2"] == ()
    assert existing_return_finding.evidence["J2.2"] == ("RETURN_B",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_return_divergence_is_stable_under_mapping_order() -> None:
    source = named_passive_contact_divergence_netlist(function="GND")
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
        item
        for item in lint_report(source, passive_return_divergence_policy()).findings
        if item.rule_id == RULE_ID
    )
    second = next(
        item
        for item in lint_report(reordered, passive_return_divergence_policy()).findings
        if item.rule_id == RULE_ID
    )

    assert (first.fingerprint, first.evidence) == (second.fingerprint, second.evidence)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_return_divergence_defaults_off_and_obeys_override_and_ignore() -> None:
    source = named_passive_contact_divergence_netlist(function="GND")
    default = lint_report(source)
    finding = next(
        item
        for item in lint_report(source, passive_return_divergence_policy()).findings
        if item.rule_id == RULE_ID
    )
    blocked = lint_report(source, passive_return_divergence_policy(mode="block"))
    disabled = lint_report(source, passive_return_divergence_policy(mode="off"))
    ignored = lint_report(
        source,
        passive_return_divergence_policy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic fixture records intentional return-domain separation.",
                ),
            )
        ),
    )

    default_finding = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert default_finding.mode == "off"
    assert default_finding.disposition == "RULE_OFF"
    assert blocked.status == "FAIL"
    assert disabled.status == "REVIEW"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "RULE_OFF" for item in disabled.findings
    )
    assert ignored.status == "REVIEW"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "IGNORED" for item in ignored.findings
    )
