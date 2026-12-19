"""Review explicit native supply voltage label mismatches."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.power_pin_voltage_labels import supply_voltage_label_mismatches
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.power_pin_net_roles import supply_pin_on_rail_netlist

RULE = "power.named_supply_voltage_label_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def test_different_positive_labels_request_review() -> None:
    source = supply_pin_on_rail_netlist("+5V", function="3V3")
    report = evaluate("synthetic", coach(source), DesignLintPolicy())
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.mode == "review"
    assert finding.evidence == {
        "pin": ("U1.1",),
        "native_function": ("3V3",),
        "assigned_net": ("+5V",),
        "pin_label_volts": ("3.3",),
        "net_label_volts": ("5",),
    }


@pytest.mark.parametrize("net", ("+3.3V", "3V3", "VCC", "-5V", "GND", "5V_AUX"))
def test_matching_or_unsupported_labels_are_controls(net: str) -> None:
    source = supply_pin_on_rail_netlist(net, function="3V3")
    assert not supply_voltage_label_mismatches(source)


@pytest.mark.parametrize("options", ({"dnp": True}, {"assigned": False}, {"ambiguous": True}))
def test_unreliable_assignments_are_controls(options: dict[str, bool]) -> None:
    source = supply_pin_on_rail_netlist("+5V", function="3V3", **options)
    assert not supply_voltage_label_mismatches(source)


def test_correcting_assignment_clears_review() -> None:
    assert supply_voltage_label_mismatches(supply_pin_on_rail_netlist("+5V", function="3V3"))
    assert not supply_voltage_label_mismatches(supply_pin_on_rail_netlist("+3.3V", function="3V3"))


def test_different_negative_labels_request_review() -> None:
    source = supply_pin_on_rail_netlist("-12V", function="-5V")
    finding = next(
        item
        for item in evaluate("synthetic", coach(source), DesignLintPolicy()).findings
        if item.rule_id == RULE
    )
    assert finding.evidence["pin_label_volts"] == ("-5",)
    assert finding.evidence["net_label_volts"] == ("-12",)


@pytest.mark.parametrize(("function", "net"), (("-5V", "-5.0V"), ("VEE", "-12V")))
def test_negative_label_controls(function: str, net: str) -> None:
    assert not supply_voltage_label_mismatches(supply_pin_on_rail_netlist(net, function=function))


def test_negative_pin_on_positive_rail_requests_review() -> None:
    source = supply_pin_on_rail_netlist("+5V", function="-5V")
    finding = next(
        item
        for item in evaluate("synthetic", coach(source), DesignLintPolicy()).findings
        if item.rule_id == RULE
    )
    assert finding.evidence["pin_label_volts"] == ("-5",)
    assert finding.evidence["net_label_volts"] == ("5",)
