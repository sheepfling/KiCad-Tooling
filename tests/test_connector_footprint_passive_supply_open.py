"""Review passive named supply contacts left open across similar connectors."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate as evaluate_design_lint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.interface_catalog_models import (
    InterfaceCatalogSourceIdentity,
    InterfacePin,
    InterfaceRecord,
)
from tests.connector_footprint_peer_support import (
    lint_report,
    named_passive_contact_divergence_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]

RULE_ID = "connector.footprint_passive_supply_open_outlier"


def _review_policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic fixture enables the passive supply contact prompt.",
            ),
        )
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_passive_vcc_contact_is_reviewed_with_a_common_peer_anchor() -> None:
    source = named_passive_contact_divergence_netlist(
        function="VCC",
        target_assignments=("VCC", None),
    )
    report = lint_report(source, _review_policy())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["assignments"] == ("J1.2=VCC", "J2.2=<unassigned>")
    assert finding.evidence["open_pins"] == ("J2.2",)
    assert finding.evidence["pin_electrical_type"] == ("passive",)
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "do not establish that the contact must connect" in finding.message
    assert not any(
        item.rule_id == "connector.footprint_named_passive_open_outlier" for item in report.findings
    )

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.open_peer_pin_group_count == 1
    assert alias.open_outlier_finding_count == 1


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_split_supply_and_ineligible_open_contacts_stay_quiet_for_this_rule() -> None:
    controls = (
        named_passive_contact_divergence_netlist(function="VCC", target_assignments=("VCC", "VCC")),
        named_passive_contact_divergence_netlist(
            function="VCC", target_assignments=("VCC_A", "VCC_B")
        ),
        named_passive_contact_divergence_netlist(function="VCC", target_assignments=(None, None)),
        named_passive_contact_divergence_netlist(
            function="VCC",
            anchor_assignments=("GND_A", "GND_B"),
            target_assignments=("VCC", None),
        ),
        named_passive_contact_divergence_netlist(
            function="VCC", electrical_type="power_in", target_assignments=("VCC", None)
        ),
        named_passive_contact_divergence_netlist(
            function="AUX_DETECT", target_assignments=("VCC", None)
        ),
        named_passive_contact_divergence_netlist(function="GND", target_assignments=("VCC", None)),
        named_passive_contact_divergence_netlist(
            function="VCC", target_assignments=("VCC", None), dnp=("J2",)
        ),
        named_passive_contact_divergence_netlist(
            function="VCC", target_assignments=("VCC", None), part_id="SYNTHETIC-PORT-001"
        ),
        named_passive_contact_divergence_netlist(
            function="VCC", target_assignments=("VCC", None), incomplete_inventory=True
        ),
        named_passive_contact_divergence_netlist(
            function="VCC", target_assignments=("VCC", None), missing_metadata_pin="J2.2"
        ),
        named_passive_contact_divergence_netlist(
            function="VCC", target_assignments=("VCC", None), ambiguous_target=True
        ),
    )
    for source in controls:
        report = lint_report(source, _review_policy())
        assert RULE_ID not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_passive_supply_finding_is_stable_under_mapping_order() -> None:
    source = named_passive_contact_divergence_netlist(
        function="VBUS",
        target_assignments=("VBUS", None),
    )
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
def test_passive_supply_scope_requires_source_matched_connector_reviews() -> None:
    source = named_passive_contact_divergence_netlist(
        function="VCC",
        target_assignments=("VCC", None),
    )
    interface_id = "synthetic-passive-supply-port"
    catalog_identity = InterfaceCatalogSourceIdentity(
        path="catalog/interfaces.json",
        sha256="d" * 64,
    )
    interfaces = {
        interface_id: InterfaceRecord(
            id=interface_id,
            revision="synthetic-1",
            pins=(
                InterfacePin(
                    number="1",
                    signal="COMMON_REFERENCE",
                    role="return",
                    direction="passive",
                    voltage_domain="signal-return",
                    mating="COMMON_REFERENCE",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                ),
                InterfacePin(
                    number="2",
                    signal="VCC",
                    role="supply",
                    direction="power_out",
                    voltage_domain="logic-3v3",
                    mating="VCC",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                ),
            ),
        )
    }
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis=f"Reviewed {reference} as a synthetic supply connector",
            interface_id=interface_id,
            pin_map={"1": "1", "2": "2"},
            peer_assignment_group=group,
            peer_assignment_basis=f"Reviewed {reference} in {group}",
        )
        for reference, group in (("J1", "supply-port-1"), ("J2", "supply-port-2"))
    )
    coverage = evaluate_connector_coverage(
        source,
        (interface_id,),
        reviews,
        interfaces=interfaces,
        interface_catalog_path=catalog_identity.path,
        interface_catalog_sha256=catalog_identity.sha256,
        inventory_review=ConnectorInventoryReview(
            basis="Reviewed the complete synthetic connector inventory"
        ),
        netlist_sha256="a" * 64,
    )
    assert tuple(entry.status for entry in coverage.entries) == ("COVERED", "COVERED")
    assert tuple((entry.reference, entry.peer_assignment_group) for entry in coverage.entries) == (
        ("J1", "supply-port-1"),
        ("J2", "supply-port-2"),
    )

    current_report = evaluate_design_lint(
        "synthetic-current-peer-scopes",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-current-peer-scopes",
            observed=source,
            netlist_sha256="a" * 64,
        ),
        _review_policy(),
        connector_coverage=coverage,
        current_interface_catalog_source_identity=catalog_identity,
    )
    assert RULE_ID not in {item.rule_id for item in current_report.findings}

    renamed_anchor = source.model_copy(
        update={
            "nets": {
                "COMMON_REFERENCE" if net == "GND" else net: pins
                for net, pins in source.nets.items()
            }
        }
    )
    stale_scope_report = evaluate_design_lint(
        "synthetic-stale-peer-scopes",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-stale-peer-scopes",
            observed=renamed_anchor,
            netlist_sha256="b" * 64,
        ),
        _review_policy(),
        connector_coverage=coverage,
        current_interface_catalog_source_identity=catalog_identity,
    )
    finding = next(item for item in stale_scope_report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["assignments"] == ("J1.2=VCC", "J2.2=<unassigned>")
    assert "peer_assignment_group" not in finding.evidence


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_passive_supply_obeys_review_block_off_and_exact_ignore_policy() -> None:
    source = named_passive_contact_divergence_netlist(
        function="VCC",
        target_assignments=("VCC", None),
    )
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
                    reason="Synthetic project promotes the connector review to a gate.",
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
                    reason="Synthetic project exercises the rule-off path.",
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
                    reason="Synthetic project enables the exact-ignore review path.",
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic project records the reviewed intentional open.",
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
