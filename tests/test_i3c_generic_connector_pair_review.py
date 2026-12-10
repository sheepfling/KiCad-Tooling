"""Review generic connector contacts on explicitly identified I3C pairs."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
)
from kicad_tooling.hwrepo.design_lint import evaluate_request
from kicad_tooling.hwrepo.i2c_generic_connector_candidates import generic_i2c_connector_pairs
from kicad_tooling.hwrepo.i3c_generic_connector_candidates import generic_i3c_connector_pairs
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from tests.design_lint_evaluation_support import (
    SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_PATH,
    SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_SOURCE,
    SYNTHETIC_CONNECTOR_NETLIST_SHA256,
    connector_coverage_evaluation_request,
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
        netlist_sha256=SYNTHETIC_CONNECTOR_NETLIST_SHA256,
    )
    policy = DesignLintPolicy(
        rules=() if override is None else (override,),
        ignores=() if ignore is None else (ignore,),
    )
    return evaluate_request(
        connector_coverage_evaluation_request(
            coach.project_id,
            coach,
            policy,
            connector_coverage,
        )
    )


def _finding(report):
    return next(item for item in report.findings if item.rule_id == RULE_ID)


def _source_matched_i3c_pin_map(
    *, sda_signal: str = "I3C0_SDA", scl_signal: str = "I3C0_SCL"
) -> ConnectorCoverageReport:
    signals = (
        ("1", sda_signal, "DATA_A"),
        ("2", scl_signal, "DATA_B"),
        ("3", "3V3", "+3V3"),
        ("4", "GND", "BOARD_GND"),
    )
    return ConnectorCoverageReport(
        status="COMPLETE",
        netlist_sha256=SYNTHETIC_CONNECTOR_NETLIST_SHA256,
        interface_catalog_path=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_PATH,
        scope="Synthetic I3C connector inventory",
        project_interfaces=("synthetic-i3c",),
        inventory_review_basis="Synthetic complete connector inventory",
        interface_catalog_sha256=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_SOURCE.sha256,
        entries=(
            ConnectorCoverageEntry(
                reference="J1",
                status="COVERED",
                interface_id="synthetic-i3c",
                basis="Synthetic approved I3C pin map",
                interface_pin_map={signal: number for number, signal, _ in signals},
                mapped_pins=tuple(
                    ConnectorMappedPinEvidence(
                        interface_pin_number=signal,
                        interface_signal=signal,
                        component_pin=f"J1.{number}",
                        symbol_function=f"Pin_{number}",
                        nets=(net,),
                    )
                    for number, signal, net in signals
                ),
            ),
        ),
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_generic_contacts_on_exact_i3c_channel_emit_review_without_i2c_duplicate() -> None:
    observed = generic_i3c_connector_pair_netlist()
    finding = _finding(_report(observed))

    assert finding.mode == "review"
    assert finding.subject == "J1: generic pins match I3C SDA/SCL bus nets"
    assert finding.evidence["I3C_SDA_generic_connector_pins"] == ("J1.1",)
    assert finding.evidence["I3C_SCL_generic_connector_pins"] == ("J1.2",)
    assert finding.evidence["I3C_SDA_net"] == ("DATA_A",)
    assert finding.evidence["I3C_SCL_net"] == ("DATA_B",)
    assert finding.evidence["I3C_endpoint_pairs"] == (
        "U1:channel=0:U1.1=I3C_SDA/DATA_A;U1.2=I3C_SCL/DATA_B",
    )
    assert "does not infer connector identity" in finding.message
    assert "require common grounds or power" in finding.message
    assert generic_i3c_connector_pairs(observed)
    assert not generic_i2c_connector_pairs(observed)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_roles_and_exact_channel_map_suppress_review() -> None:
    named = generic_i3c_connector_pair_netlist(
        connector_functions=("I3C0_SDA", "I3C0_SCL", "3V3", "GND")
    )
    stale_map = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Synthetic stale connector review",
        entries=(ConnectorCoverageEntry(reference="J1", status="STALE"),),
    )

    assert not any(item.rule_id == RULE_ID for item in _report(named).findings)
    assert not any(
        item.rule_id == RULE_ID
        for item in _report(connector_coverage=_source_matched_i3c_pin_map()).findings
    )
    assert any(item.rule_id == RULE_ID for item in _report(connector_coverage=stale_map).findings)
    wrong_channel_map = _source_matched_i3c_pin_map(sda_signal="I3C1_SDA", scl_signal="I3C1_SCL")
    assert any(
        item.rule_id == RULE_ID for item in _report(connector_coverage=wrong_channel_map).findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_partial_ambiguous_dnp_and_incomplete_cases_stay_quiet() -> None:
    observed = generic_i3c_connector_pair_netlist()
    ambiguous_connector = observed.model_copy(
        update={"nets": {**observed.nets, "OTHER": ("J1.1",)}}
    )
    same_net_endpoint = observed.model_copy(
        update={
            "nets": {
                **observed.nets,
                "DATA_A": ("J1.1", "J1.2", "U1.1", "U1.2"),
                "DATA_B": (),
            }
        }
    )
    wrong_channel_pair = generic_i3c_connector_pair_netlist(
        endpoint_functions=("I3C0_SDA", "I3C1_SCL")
    )
    dnp_connector = observed.model_copy(update={"dnp_components": ("J1",)})
    dnp_endpoint = observed.model_copy(update={"dnp_components": ("U1",)})
    incomplete_connector = observed.model_copy(
        update={"component_pin_numbers": {"J1": ("1", "2", "3"), "U1": ("1", "2", "3", "4")}}
    )
    missing_metadata = observed.model_copy(
        update={
            "pin_functions": {
                "J1.1": "Pin_1",
                "J1.2": "Pin_2",
                "J1.3": "Pin_3",
                "J1.4": "Pin_4",
                "U1.1": "I3C0_SDA",
                "U1.2": "I3C0_SCL",
            }
        }
    )
    not_applicable = ConnectorCoverageReport(
        status="COMPLETE",
        netlist_sha256=SYNTHETIC_CONNECTOR_NETLIST_SHA256,
        scope="Synthetic reviewed connector inventory",
        inventory_review_basis="Reviewed connector inventory",
        entries=(ConnectorCoverageEntry(reference="J1", status="NOT_APPLICABLE"),),
    )

    for case in (
        generic_i3c_connector_pair_netlist(include_scl_contact=False),
        ambiguous_connector,
        same_net_endpoint,
        wrong_channel_pair,
        dnp_connector,
        dnp_endpoint,
        incomplete_connector,
        missing_metadata,
    ):
        assert not any(item.rule_id == RULE_ID for item in _report(case).findings)
    assert not any(
        item.rule_id == RULE_ID for item in _report(connector_coverage=not_applicable).findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_i2c_only_endpoint_functions_do_not_enter_i3c_review() -> None:
    i2c_only = generic_i3c_connector_pair_netlist(endpoint_functions=("SDA", "SCL"))

    assert not any(item.rule_id == RULE_ID for item in _report(i2c_only).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_override_exact_ignore_and_mapping_order_are_stable() -> None:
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
                reason="Reviewed as an intentionally separate accessory interface",
            )
        )
    )
    observed = generic_i3c_connector_pair_netlist()
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
        }
    )
    reordered_finding = _finding(_report(reordered))

    assert blocked.mode == "block"
    assert _finding(off_report).disposition == "RULE_OFF"
    assert ignored.disposition == "IGNORED"
    assert base.evidence == reordered_finding.evidence
    assert base.fingerprint == reordered_finding.fingerprint
