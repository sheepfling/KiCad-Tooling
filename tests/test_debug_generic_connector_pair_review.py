"""Synthetic SWD/JTAG generic connector review regressions."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate_request
from kicad_tooling.hwrepo.design_lint_policy_models import (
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
from tests.design_lint_fixtures.debug_connector_pair import generic_debug_connector_pair_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]

RULE_ID = "bus.debug_generic_connector_pair_review"


def _report(
    observed=None,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    override: DesignLintRuleOverride | None = None,
    ignore: DesignLintIgnore | None = None,
):
    netlist = observed or generic_debug_connector_pair_netlist()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-debug-generic-connector",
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


def _findings(report):
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


def _mapped_connector_coverage() -> ConnectorCoverageReport:
    signals = (
        ("1", "SWDIO", "DEBUG_DATA"),
        ("2", "SWCLK", "DEBUG_CLOCK"),
        ("3", "TDI", "DEBUG_TDI"),
        ("4", "TDO", "DEBUG_TDO"),
    )
    return ConnectorCoverageReport(
        status="COMPLETE",
        netlist_sha256=SYNTHETIC_CONNECTOR_NETLIST_SHA256,
        interface_catalog_path=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_PATH,
        scope="Synthetic debug header inventory",
        project_interfaces=("synthetic-debug",),
        inventory_review_basis="Synthetic complete connector inventory",
        interface_catalog_sha256=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_SOURCE.sha256,
        entries=(
            ConnectorCoverageEntry(
                reference="J1",
                status="COVERED",
                interface_id="synthetic-debug",
                basis="Synthetic approved SWD pin map",
                interface_pin_map={signal: number for number, signal, _net in signals},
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
def test_generic_contacts_on_exact_swd_jtag_pair_emit_one_review() -> None:
    findings = _findings(_report())

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.subject == "J1: generic pins match JTAG/SWD debug signal nets"
    assert finding.evidence["debug_signal_nets"] == ("DEBUG_CLOCK", "DEBUG_DATA")
    assert finding.evidence["generic_connector_pins_by_net"] == (
        "DEBUG_CLOCK:J1.2",
        "DEBUG_DATA:J1.1",
    )
    assert finding.evidence["debug_endpoint_pairs"] == (
        "U1:JTAG:TMS=U1.1/DEBUG_DATA;TCK=U1.2/DEBUG_CLOCK",
        "U1:SWD:SWDIO=U1.1/DEBUG_DATA;SWCLK=U1.2/DEBUG_CLOCK",
    )
    assert "does not infer that reset, reference, power" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("endpoint_functions", "expected_mode"),
    [
        (("SWDIO", "SWCLK"), "SWD"),
        (("JTMS", "JTCK"), "JTAG"),
    ],
)
def test_swd_and_jtag_single_mode_pin_functions_are_recognized(
    endpoint_functions: tuple[str, str],
    expected_mode: str,
) -> None:
    observed = generic_debug_connector_pair_netlist(endpoint_functions=endpoint_functions)
    finding = _findings(_report(observed))[0]

    assert finding.subject == f"J1: generic pins match {expected_mode} debug signal nets"
    assert all(expected_mode in item for item in finding.evidence["debug_endpoint_pairs"])


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_roles_source_matched_pin_map_and_not_applicable_are_quiet() -> None:
    named = generic_debug_connector_pair_netlist(
        connector_functions=("SWDIO", "SWCLK", "TDI", "TDO")
    )
    not_applicable = ConnectorCoverageReport(
        status="COMPLETE",
        netlist_sha256=SYNTHETIC_CONNECTOR_NETLIST_SHA256,
        interface_catalog_path=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_PATH,
        scope="Reviewed unrelated connector",
        project_interfaces=("synthetic-debug",),
        inventory_review_basis="Synthetic inventory reviewed",
        interface_catalog_sha256=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_SOURCE.sha256,
        entries=(ConnectorCoverageEntry(reference="J1", status="NOT_APPLICABLE"),),
    )

    assert not _findings(_report(named))
    assert not _findings(_report(connector_coverage=_mapped_connector_coverage()))
    assert not _findings(_report(connector_coverage=not_applicable))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_incomplete_ambiguous_open_same_net_and_dnp_cases_are_quiet() -> None:
    complete = generic_debug_connector_pair_netlist()
    incomplete = complete.model_copy(
        update={
            "pin_electrical_types": {
                pin: kind for pin, kind in complete.pin_electrical_types.items() if pin != "J1.4"
            }
        }
    )
    open_contact = complete.model_copy(update={"nets": {"DEBUG_CLOCK": ("U1.2",)}})
    ambiguous = complete.model_copy(update={"nets": {**complete.nets, "SECOND_CLOCK": ("J1.2",)}})

    controls = (
        incomplete,
        open_contact,
        ambiguous,
        generic_debug_connector_pair_netlist(same_signal_net=True),
        generic_debug_connector_pair_netlist(connector_dnp=True),
        generic_debug_connector_pair_netlist(endpoint_dnp=True),
        generic_debug_connector_pair_netlist(endpoint_functions=("GPIO", "GPIO")),
    )
    assert all(not _findings(_report(case)) for case in controls)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_policy_and_exact_ignore_remain_available() -> None:
    finding = _findings(_report())[0]
    blocked = _findings(
        _report(
            override=DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="block",
                reason="Synthetic blocking-policy control",
            )
        )
    )[0]
    off = _report(
        override=DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="off",
            reason="Synthetic disabled-policy control",
        )
    )
    ignored = _report(
        ignore=DesignLintIgnore(
            rule_id=RULE_ID,
            fingerprint=finding.fingerprint,
            reason="Reviewed as an unrelated connector",
        )
    )

    assert blocked.mode == "block"
    assert _findings(off)[0].disposition == "RULE_OFF"
    assert _findings(ignored)[0].disposition == "IGNORED"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_report_is_stable_when_netlist_mappings_are_reordered() -> None:
    observed = generic_debug_connector_pair_netlist()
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

    first = _findings(_report(observed))[0]
    second = _findings(_report(reordered))[0]
    assert (second.fingerprint, second.evidence) == (first.fingerprint, first.evidence)
