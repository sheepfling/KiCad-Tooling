"""Verify native fault/control evidence for repeated supply-function pins."""

from __future__ import annotations

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

REPEATED_SUPPLY_PIN_CASES = (
    "repeated-supply-pin-split-fault",
    "repeated-supply-pin-common-control",
)
RULE_ID = "component.repeated_supply_pin_function"


def verify_repeated_supply_pin_cases(ctx: ConnectorReturnFixtureContext) -> None:
    """Require native evidence for the split fault and common-net control."""
    if set(ctx.cases) != set(REPEATED_SUPPLY_PIN_CASES):
        raise ValueError("Repeated supply-pin fixture set is incomplete")

    fault_case, control_case = REPEATED_SUPPLY_PIN_CASES
    fault = ctx.reports[fault_case, "first"]
    observed_fault = ctx.observed_contracts[fault_case, "first"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    expected_nets = {"+3V3": ("U1.1",), "3.3V": ("U1.2",)}
    expected_functions = {"U1.1": "VDD", "U1.2": "VDD"}
    if (
        fault.status != "REVIEW"
        or len(findings) != 1
        or findings[0].evidence != {"U1.1": ("+3V3",), "U1.2": ("3.3V",)}
        or observed_fault.nets != expected_nets
        or observed_fault.pin_functions != expected_functions
        or observed_fault.component_pin_numbers != {"U1": ("1", "2")}
    ):
        raise ValueError("Native repeated supply-pin fault lost its expected evidence")

    control = ctx.reports[control_case, "first"]
    observed_control = ctx.observed_contracts[control_case, "first"]
    if (
        any(item.rule_id == RULE_ID for item in control.findings)
        or observed_control.nets != {"+3V3": ("U1.1", "U1.2")}
        or observed_control.pin_functions != expected_functions
    ):
        raise ValueError("Native repeated supply-pin control no longer clears the target rule")
