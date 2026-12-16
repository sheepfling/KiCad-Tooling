"""Review generic connector contacts assigned to recognized I3C line pairs."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from tests.design_lint_fixtures.i3c_generic_connector_pair import (
    generic_i3c_connector_pair_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]

RULE_ID = "bus.i3c_generic_connector_pair_review"


def _report(
    observed=None,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    override: DesignLintRuleOverride | None = None,
    ignore: DesignLintIgnore | None = None,
):
    netlist = observed or generic_i3c_connector_pair_netlist()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-i3c-generic-connector",
        observed=netlist,
        netlist_sha256="a" * 64,
    )
    policy = DesignLintPolicy(
        rules=() if override is None else (override,),
        ignores=() if ignore is None else (ignore,),
    )
    return evaluate(coach.project_id, coach, policy, connector_coverage)


def _finding(report):
    return next(item for item in report.findings if item.rule_id == RULE_ID)


def _source_matched_i3c_pin_map() -> ConnectorCoverageReport:
    signals = (
        ("1", "I3C1_SDA", "I3C_SDA"),
        ("2", "I3C1_SCL", "I3C_SCL"),
        ("3", "3V3", "+3V3"),
        ("4", "GND", "BOARD_GND"),
    )
    return ConnectorCoverageReport(
        status="COMPLETE",
        scope="Synthetic I3C connector inventory",
        project_interfaces=("synthetic-i3c",),
        inventory_review_basis="Synthetic complete connector inventory",
        interface_catalog_sha256="b" * 64,
        entries=(
            ConnectorCoverageEntry(
                reference="J1",
                status="COVERED",
                native_symbol="Connector_Generic:Conn_01x04",
                interface_id="synthetic-i3c",
                basis="Synthetic approved I3C pin map",
                interface_pin_map={signal: number for number, signal, _net in signals},
                mapped_pins=tuple(
                    ConnectorMappedPinEvidence(
                        interface_pin_number=signal,
                        interface_signal=signal,
                        component_pin=f"J1.{number}",
                        symbol_function=f"Pin_{number}",
                        electrical_type="passive",
                        nets=(net,),
                    )
                    for number, signal, net in signals
                ),
            ),
        ),
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_generic_contacts_on_exact_i3c_pair_emit_review() -> None:
    finding = _finding(_report())

    assert finding.mode == "review"
    assert finding.subject == "J1: generic pins match I3C SDA/SCL bus nets"
    assert finding.evidence["I3C_SDA_generic_connector_pins"] == ("J1.1",)
    assert finding.evidence["I3C_SCL_generic_connector_pins"] == ("J1.2",)
    assert finding.evidence["I3C_SDA_net"] == ("I3C_SDA",)
    assert finding.evidence["I3C_SCL_net"] == ("I3C_SCL",)
    assert finding.evidence["I3C_endpoint_pairs"] == (
        "U1:channel=1;U1.1=I3C1_SDA/I3C_SDA;U1.2=I3C1_SCL/I3C_SCL",
    )
    assert "does not infer connector identity" in finding.message
    assert "require common grounds or power" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_case_variant_native_i3c_nets_remain_distinct_for_pair_review() -> None:
    observed = generic_i3c_connector_pair_netlist()
    nets = dict(observed.nets)
    nets["i3c_sda"] = nets.pop("I3C_SCL")
    split_case_variant = observed.model_copy(update={"nets": nets})

    finding = _finding(_report(split_case_variant))

    assert finding.evidence["I3C_SDA_net"] == ("I3C_SDA",)
    assert finding.evidence["I3C_SCL_net"] == ("i3c_sda",)
    assert finding.evidence["I3C_endpoint_pairs"] == (
        "U1:channel=1;U1.1=I3C1_SDA/I3C_SDA;U1.2=I3C1_SCL/i3c_sda",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_case_variant_connector_nets_do_not_match_i3c_endpoint_pair() -> None:
    observed = generic_i3c_connector_pair_netlist()
    nets = dict(observed.nets)
    nets["I3C_SDA"] = ("U1.1",)
    nets["I3C_SCL"] = ("U1.2",)
    nets["i3c_sda"] = ("J1.1",)
    nets["i3c_scl"] = ("J1.2",)
    split_connector_nets = observed.model_copy(update={"nets": nets})

    assert not any(item.rule_id == RULE_ID for item in _report(split_connector_nets).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_roles_source_matched_map_and_not_applicable_are_quiet() -> None:
    named = generic_i3c_connector_pair_netlist(
        connector_functions=("I3C1_SDA", "I3C1_SCL", "3V3", "GND")
    )
    not_applicable = ConnectorCoverageReport(
        status="COMPLETE",
        scope="Reviewed connector inventory",
        inventory_review_basis="Reviewed not applicable connector",
        entries=(ConnectorCoverageEntry(reference="J1", status="NOT_APPLICABLE"),),
    )

    assert not any(item.rule_id == RULE_ID for item in _report(named).findings)
    assert not any(
        item.rule_id == RULE_ID
        for item in _report(connector_coverage=_source_matched_i3c_pin_map()).findings
    )
    assert not any(
        item.rule_id == RULE_ID for item in _report(connector_coverage=not_applicable).findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_one_sided_dnp_incomplete_and_ambiguous_evidence_stays_quiet() -> None:
    base = generic_i3c_connector_pair_netlist()
    incomplete = generic_i3c_connector_pair_netlist(include_scl_contact=False)
    dnp_connector = generic_i3c_connector_pair_netlist(dnp=("J1",))
    dnp_endpoint = generic_i3c_connector_pair_netlist(dnp=("U1",))
    incomplete_inventory = base.model_copy(
        update={"component_pin_numbers": {"J1": ("1", "2", "3"), "U1": ("1", "2", "3", "4")}}
    )
    missing_endpoint_inventory = base.model_copy(
        update={
            "pin_functions": {"J1.1": "Pin_1", "J1.2": "Pin_2", "J1.3": "Pin_3", "J1.4": "Pin_4"}
        }
    )
    ambiguous_connector = base.model_copy(update={"nets": {**base.nets, "OTHER": ("J1.1",)}})
    duplicate_endpoint_role = base.model_copy(
        update={"pin_functions": {**base.pin_functions, "U1.4": "I3C1_SDA"}}
    )
    same_net_endpoint = base.model_copy(
        update={
            "nets": {
                "I3C_SHARED": ("J1.1", "J1.2", "U1.1", "U1.2"),
                "BOARD_GND": ("J1.4", "U1.3"),
                "+3V3": ("J1.3", "U1.4"),
            }
        }
    )

    for observed in (
        incomplete,
        dnp_connector,
        dnp_endpoint,
        incomplete_inventory,
        missing_endpoint_inventory,
        ambiguous_connector,
        duplicate_endpoint_role,
        same_net_endpoint,
    ):
        assert not any(item.rule_id == RULE_ID for item in _report(observed).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_policy_override_and_exact_ignore_are_project_configurable() -> None:
    base = _finding(_report())
    blocked = _finding(
        _report(
            override=DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="block",
                reason="This project requires reviewed I3C connector pinouts",
            )
        )
    )
    off_report = _report(
        override=DesignLintRuleOverride(
            rule_id=RULE_ID, mode="off", reason="This project has no I3C connectors"
        )
    )
    ignored = _finding(
        _report(
            ignore=DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=base.fingerprint,
                reason="Reviewed as a non-I3C accessory connector",
            )
        )
    )

    assert blocked.mode == "block"
    assert _finding(off_report).disposition == "RULE_OFF"
    assert ignored.disposition == "IGNORED"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_neutral_net_rename_and_mapping_reorder_preserve_candidate() -> None:
    original = generic_i3c_connector_pair_netlist()
    renamed = original.model_copy(
        update={
            "nets": {
                "WIRE_A": ("J1.1", "U1.1"),
                "WIRE_B": ("J1.2", "U1.2"),
                "BOARD_GND": ("J1.4", "U1.3"),
                "+3V3": ("J1.3", "U1.4"),
            }
        }
    )
    reordered = original.model_copy(
        update={
            "components": dict(reversed(tuple(original.components.items()))),
            "nets": dict(reversed(tuple(original.nets.items()))),
            "component_symbols": dict(reversed(tuple(original.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(original.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(original.pin_electrical_types.items()))),
            "component_pin_numbers": dict(reversed(tuple(original.component_pin_numbers.items()))),
        }
    )

    baseline = _finding(_report())
    renamed_finding = _finding(_report(renamed))
    reordered_finding = _finding(_report(reordered))
    assert baseline.subject == renamed_finding.subject == reordered_finding.subject
    assert baseline.evidence != renamed_finding.evidence
    assert baseline.fingerprint != renamed_finding.fingerprint
    assert baseline.evidence == reordered_finding.evidence
    assert baseline.fingerprint == reordered_finding.fingerprint


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_one_native_endpoint_can_expose_two_exact_i3c_channels() -> None:
    observed = generic_i3c_connector_pair_netlist().model_copy(
        update={
            "components": {
                **generic_i3c_connector_pair_netlist().components,
                "U1": generic_i3c_connector_pair_netlist()
                .components["U1"]
                .model_copy(update={"value": "Synthetic dual I3C endpoint"}),
            },
            "nets": {
                "I3C1_SDA": ("J1.1", "U1.1"),
                "I3C1_SCL": ("J1.2", "U1.2"),
                "I3C2_SDA": ("J1.5", "U1.5"),
                "I3C2_SCL": ("J1.6", "U1.6"),
                "BOARD_GND": ("J1.4", "U1.3"),
                "+3V3": ("J1.3", "U1.4"),
            },
            "pin_functions": {
                **generic_i3c_connector_pair_netlist().pin_functions,
                "J1.5": "Pin_5",
                "J1.6": "Pin_6",
                "U1.5": "I3C2_SDA",
                "U1.6": "I3C2_SCL",
            },
            "pin_electrical_types": {
                **generic_i3c_connector_pair_netlist().pin_electrical_types,
                "J1.5": "passive",
                "J1.6": "passive",
                "U1.5": "bidirectional",
                "U1.6": "bidirectional",
            },
            "component_pin_numbers": {
                "J1": ("1", "2", "3", "4", "5", "6"),
                "U1": ("1", "2", "3", "4", "5", "6"),
            },
        }
    )

    findings = tuple(item for item in _report(observed).findings if item.rule_id == RULE_ID)
    assert tuple(item.evidence["I3C_SDA_net"] for item in findings) == (
        ("I3C1_SDA",),
        ("I3C2_SDA",),
    )
