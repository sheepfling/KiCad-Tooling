"""Verify source-bound connector return-to-supply fault and control fixtures."""

from __future__ import annotations

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext


def verify_positive_rail_return_cases(ctx: ConnectorReturnFixtureContext) -> None:
    """Require the native fault to warn and its common-return control to stay clear."""
    fault_case = "return-positive-rail-fault"
    control_case = "return-positive-rail-control"
    fault = ctx.reports[fault_case, "first"]
    fault_source = ctx.observed_contracts[fault_case, "first"]
    control = ctx.reports[control_case, "first"]

    findings = {
        item.subject
        for item in fault.findings
        if item.rule_id == "connector.return_pin_on_positive_rail"
    }
    expected_subjects = {
        "J1.1: return assigned to +5V",
        "J1.2: return assigned to +5V",
    }
    expected_pins = ("J1.1", "J1.2")
    if (
        fault.status != "REVIEW"
        or findings != expected_subjects
        or set(fault_source.nets.get("+5V", ())) != {"J1.1", "J1.2"}
        or any(fault_source.pin_functions.get(pin) != "GND" for pin in expected_pins)
    ):
        raise ValueError(
            "Positive-rail return fault lost its exact native connector pin evidence: "
            f"status={fault.status}, findings={findings}, nets={fault_source.nets.get('+5V')!r}"
        )
    if control.status != "PASS" or any(
        item.rule_id == "connector.return_pin_on_positive_rail" for item in control.findings
    ):
        raise ValueError("Common-return control unexpectedly triggered the positive-rail lint")


def verify_vmot_positive_rail_cases(ctx: ConnectorReturnFixtureContext) -> None:
    """Require exact VMOT return review and keep the VMOT_SIGNAL control clear."""
    fault_case = "return-vmot-positive-rail-fault"
    control_case = "return-vmot-positive-rail-control"
    vmot_fault = ctx.reports[fault_case, "first"]
    vmot_source = ctx.observed_contracts[fault_case, "first"]
    vmot_control = ctx.reports[control_case, "first"]
    expected_pins = ("J1.1", "J1.2")
    vmot_findings = {
        item.subject
        for item in vmot_fault.findings
        if item.rule_id == "connector.return_pin_on_positive_rail"
    }
    if (
        vmot_fault.status != "REVIEW"
        or vmot_findings != {"J1.1: return assigned to VMOT", "J1.2: return assigned to VMOT"}
        or set(vmot_source.nets.get("VMOT", ())) != {"J1.1", "J1.2"}
        or any(vmot_source.pin_functions.get(pin) != "GND" for pin in expected_pins)
    ):
        raise ValueError(
            "VMOT return fault lost its exact native connector pin evidence: "
            f"status={vmot_fault.status}, findings={vmot_findings}, "
            f"nets={vmot_source.nets.get('VMOT')!r}"
        )
    if vmot_control.status != "PASS" or vmot_control.findings:
        raise ValueError("VMOT_SIGNAL control unexpectedly triggered a design-lint finding")
