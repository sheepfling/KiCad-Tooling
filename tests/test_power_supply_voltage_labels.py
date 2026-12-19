"""Review explicit native supply voltage label mismatches."""

import dataclasses

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_supply_voltage_labels import supply_voltage_label_candidates
from kicad_tooling.hwrepo.power_pin_voltage_labels import supply_voltage_label_mismatches
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.compound_connector_supply import compound_connector_supply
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


@pytest.mark.parametrize("net", ("+3.3V", "3V3", "VCC", "-5V", "5V_AUX"))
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


def test_voltage_label_review_supports_project_policy_and_exact_ignore() -> None:
    source = supply_pin_on_rail_netlist("+5V", function="3V3")
    baseline = evaluate("synthetic", coach(source), DesignLintPolicy())
    finding = next(item for item in baseline.findings if item.rule_id == RULE)
    blocked = evaluate(
        "synthetic",
        coach(source),
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE, mode="block", reason="Approved gate"),)
        ),
    )
    disabled = evaluate(
        "synthetic",
        coach(source),
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE, mode="off", reason="Inapplicable"),)
        ),
    )
    ignored = evaluate(
        "synthetic",
        coach(source),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE,
                    fingerprint=finding.fingerprint,
                    reason="Reviewed synthetic exception",
                ),
            )
        ),
    )
    assert blocked.status == "FAIL"
    assert disabled.status == ignored.status == "PASS"
    assert next(item for item in ignored.findings if item.rule_id == RULE).disposition == "IGNORED"


def test_voltage_label_candidate_cannot_be_rewritten() -> None:
    source = supply_pin_on_rail_netlist("+5V", function="3V3")
    candidate = supply_voltage_label_candidates(source)[0]
    with pytest.raises(ValueError, match="must match its source"):
        dataclasses.replace(candidate, subject="Unrelated pin")


def test_compound_connector_voltage_label_requests_review() -> None:
    source = compound_connector_supply().model_copy(
        update={
            "pin_functions": {"J1.1": "USB_3V3", "J1.2": "GND"},
            "nets": {"+5V": ("J1.1",), "GND": ("J1.2",)},
        }
    )
    finding = next(
        item
        for item in evaluate("synthetic", coach(source), DesignLintPolicy()).findings
        if item.rule_id == RULE
    )
    assert finding.evidence["native_function"] == ("USB_3V3",)
    assert finding.evidence["pin_label_volts"] == ("3.3",)


@pytest.mark.parametrize(
    "function", ("USB_3V3_SENSE", "USB_SHIELD_3V3", "USB_3V3_5V", "CUSTOM_3V3", "USB_VBUS")
)
def test_compound_connector_unknown_labels_are_controls(function: str) -> None:
    source = compound_connector_supply().model_copy(
        update={
            "pin_functions": {"J1.1": function, "J1.2": "GND"},
            "nets": {"+5V": ("J1.1",), "GND": ("J1.2",)},
        }
    )
    assert not supply_voltage_label_mismatches(source)


@pytest.mark.parametrize(
    "changes",
    (
        {"complete_symbol_inventories": ()},
        {"pin_electrical_types": {"J1.1": "input", "J1.2": "passive"}},
        {"component_symbols": {}},
        {"dnp_components": ("J1",)},
    ),
)
def test_compound_connector_incomplete_evidence_is_control(changes: dict[str, object]) -> None:
    source = (
        compound_connector_supply()
        .model_copy(
            update={
                "pin_functions": {"J1.1": "USB_3V3", "J1.2": "GND"},
                "nets": {"+5V": ("J1.1",), "GND": ("J1.2",)},
            }
        )
        .model_copy(update=changes)
    )
    assert not supply_voltage_label_mismatches(source)


@pytest.mark.parametrize("net", ("GND", "0V"))
def test_negative_pin_on_reference_label_requests_review(net: str) -> None:
    source = supply_pin_on_rail_netlist(net, function="-5V")
    findings = supply_voltage_label_mismatches(source)
    assert len(findings) == 1
    assert findings[0].net_voltage == 0


@pytest.mark.parametrize("net", ("AGND", "VSS", "CHASSIS", "GND_AUX"))
def test_unresolved_reference_names_are_controls(net: str) -> None:
    assert not supply_voltage_label_mismatches(supply_pin_on_rail_netlist(net, function="-5V"))


def test_positive_pin_on_reference_remains_with_role_conflict() -> None:
    assert not supply_voltage_label_mismatches(supply_pin_on_rail_netlist("0V", function="3V3"))


def test_conflicting_native_function_spellings_are_controls() -> None:
    source = supply_pin_on_rail_netlist("+5V", function="3V3").model_copy(
        update={"pin_functions": {"U1.1": "3V3", "u1.1": "5V", "U1.2": "GND"}}
    )
    assert not supply_voltage_label_mismatches(source)
