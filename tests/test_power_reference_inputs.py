"""Exact VREF native power-input review heuristic fault and control cases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.power_pin_paths import power_inputs_without_supported_source_paths
from tests.design_lint_fixtures.power_input_paths import RULE_ID, lint_report, source_path_netlist
from tests.design_lint_fixtures.power_reference_inputs import vref_input_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_vref_native_power_input_without_capacitor_is_reviewed() -> None:
    report = lint_report(vref_input_netlist())
    findings = [item for item in report.findings if item.rule_id == RULE_ID]

    assert report.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].subject == "VREF: power-input source-path review"
    assert findings[0].evidence == {
        "net": ("VREF",),
        "power_input_pins": ("U1.1",),
        "fitted_capacitors_to_return": (),
        "recognized_source_nets": (),
        "source_anchor_state": ("not_recognized",),
        "review_basis": ("exact_vref_supply_label",),
    }
    assert "review clues only" in findings[0].message
    assert "do not establish that the net must be powered" in findings[0].message


@pytest.mark.parametrize(
    "netlist",
    (
        pytest.param(vref_input_netlist(electrical_type="input"), id="signal-input"),
        pytest.param(vref_input_netlist(net_name="VREF_OUT"), id="label-prefix"),
        pytest.param(vref_input_netlist(net_name="REF"), id="generic-reference-name"),
        pytest.param(vref_input_netlist(source_present=True), id="native-power-out-anchor"),
        pytest.param(vref_input_netlist(dnp_input=True), id="dnp-load"),
        pytest.param(
            vref_input_netlist(reference="J1", symbol="Connector_Generic:Conn_01x01"),
            id="connector-input",
        ),
    ),
)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_vref_heuristic_controls_remain_quiet(netlist: NetlistContract) -> None:
    assert not power_inputs_without_supported_source_paths(netlist)
    assert RULE_ID not in {item.rule_id for item in lint_report(netlist).findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_authored_input_coverage_suppresses_exact_vref_review() -> None:
    netlist = vref_input_netlist()

    assert not power_inputs_without_supported_source_paths(
        netlist, covered_input_pins=frozenset({"U1.1"})
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_vref_finding_supports_project_rule_override_and_exact_ignore() -> None:
    netlist = vref_input_netlist(physical_peer=True)
    initial = lint_report(netlist)
    finding = next(item for item in initial.findings if item.rule_id == RULE_ID)

    off = lint_report(
        netlist,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic reference domain is reviewed by its project owner",
                ),
            )
        ),
    )
    ignored = lint_report(
        netlist,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic review accepts this exact reference net",
                ),
            )
        ),
    )

    assert off.status == "PASS"
    assert next(item for item in off.findings if item.rule_id == RULE_ID).disposition == "RULE_OFF"
    assert ignored.status == "PASS"
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_vref_review_is_order_stable() -> None:
    netlist = vref_input_netlist()
    original = next(item for item in lint_report(netlist).findings if item.rule_id == RULE_ID)
    reordered = netlist.model_copy(
        update={
            "components": dict(reversed(tuple(netlist.components.items()))),
            "nets": dict(reversed(tuple(netlist.nets.items()))),
            "component_symbols": dict(reversed(tuple(netlist.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(netlist.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(netlist.pin_electrical_types.items()))),
            "component_pin_numbers": dict(reversed(tuple(netlist.component_pin_numbers.items()))),
        }
    )
    reordered_finding = next(
        item for item in lint_report(reordered).findings if item.rule_id == RULE_ID
    )

    assert original == reordered_finding


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_supported_path_from_exact_vref_to_recognized_rail_is_a_control() -> None:
    source = source_path_netlist()
    nets = dict(source.nets)
    nets["VREF"] = nets.pop("VLOAD")
    netlist = source.model_copy(update={"nets": nets})

    assert not power_inputs_without_supported_source_paths(netlist)
    assert RULE_ID not in {item.rule_id for item in lint_report(netlist).findings}
