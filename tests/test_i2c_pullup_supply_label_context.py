"""Review-only context for explicit I2C supply and pull-up rail labels."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.bus_heuristics import i2c_pullup_heuristic_coverage
from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.models import NetlistContract
from tests.electrical_i2c_support import i2c_series_pullup_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]

RULE_ID = "bus.i2c_pullup_input_limit_coverage"


def _netlist_with_rail_labels(supply_rail: str, pullup_rail: str) -> NetlistContract:
    base = i2c_series_pullup_netlist()
    old_pullup_pins = base.nets["+3V3"]
    nets = {name: pins for name, pins in base.nets.items() if name != "+3V3"}
    if supply_rail == pullup_rail:
        nets[supply_rail] = ("U1.3", *old_pullup_pins)
    else:
        nets[supply_rail] = ("U1.3",)
        nets[pullup_rail] = old_pullup_pins
    return base.model_copy(
        update={
            "nets": nets,
            "component_pin_numbers": {**base.component_pin_numbers, "U1": ("1", "2", "3")},
            "complete_symbol_inventories": ("U1",),
            "pin_functions": {**base.pin_functions, "U1.3": "VDD"},
            "pin_electrical_types": {
                "U1.1": "bidirectional",
                "U1.2": "bidirectional",
                "U1.3": "power_in",
            },
        }
    )


def _coverage(netlist: NetlistContract):
    return i2c_pullup_heuristic_coverage(
        netlist,
        netlist_sha256="a" * 64,
        source_path="projects/synthetic/electrical.json",
        source_sha256="b" * 64,
        state="required",
    )


def _input_limit_findings(netlist: NetlistContract):
    report = _coverage(netlist)
    findings = tuple(
        item
        for item in candidates(netlist, i2c_pullup_heuristic_coverage=report)
        if item.rule_id == RULE_ID
    )
    return report, findings


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_i2c_voltage_review_includes_differing_native_supply_labels() -> None:
    netlist = _netlist_with_rail_labels("+3V3", "+5V")
    report, findings = _input_limit_findings(netlist)

    sda = next(entry for entry in report.voltage_entries if entry.line == "SDA")
    assert [
        (item.endpoint_pin, item.supply_net, item.pullup_rail) for item in sda.supply_label_contexts
    ] == [("U1.1", "+3V3", "+5V")]
    finding = next(item for item in findings if item.evidence["line"] == ("SDA",))
    assert finding.evidence["supply_label_contexts"] == ("U1.1: supply +3V3; pull-up +5V",)
    assert "explicit native rail labels differ in nominal voltage" in finding.message.casefold()
    assert "review clues only, not a compatibility verdict" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_equal_named_supply_and_pullup_rails_add_no_label_context() -> None:
    report, findings = _input_limit_findings(_netlist_with_rail_labels("+3V3", "+3V3"))

    assert all(not entry.supply_label_contexts for entry in report.voltage_entries)
    assert findings
    assert all(not finding.evidence["supply_label_contexts"] for finding in findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_equivalent_explicit_voltage_labels_add_no_label_context() -> None:
    report, _findings = _input_limit_findings(_netlist_with_rail_labels("+3V3", "+3.3V"))

    assert all(not entry.supply_label_contexts for entry in report.voltage_entries)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unknown_voltage_labels_do_not_create_context() -> None:
    report, _findings = _input_limit_findings(_netlist_with_rail_labels("VCC", "+5V"))

    assert all(not entry.supply_label_contexts for entry in report.voltage_entries)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_supply_label_context_is_stable_under_net_and_pin_order() -> None:
    netlist = _netlist_with_rail_labels("+3V3", "+5V")
    permuted = netlist.model_copy(
        update={
            "nets": {
                name: tuple(reversed(pins)) for name, pins in reversed(tuple(netlist.nets.items()))
            }
        }
    )

    original, original_findings = _input_limit_findings(netlist)
    reordered, reordered_findings = _input_limit_findings(permuted)
    assert original.voltage_entries == reordered.voltage_entries
    assert original_findings == reordered_findings
