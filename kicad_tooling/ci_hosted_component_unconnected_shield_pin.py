"""Verify native source evidence for an open component shield pin."""

from __future__ import annotations

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

COMPONENT_UNCONNECTED_SHIELD_PIN_CASES = (
    "unconnected-component-shield-pin-fault",
    "connected-component-shield-pin-control",
)


def verify_component_unconnected_shield_pin_cases(
    ctx: ConnectorReturnFixtureContext,
) -> None:
    """Require one exact open-pin finding and a quiet assigned control."""
    if set(ctx.cases) != set(COMPONENT_UNCONNECTED_SHIELD_PIN_CASES):
        raise ValueError("Component shield-pin fixture set is incomplete")

    fault_name = "unconnected-component-shield-pin-fault"
    fault = ctx.reports[fault_name, "first"]
    observed_fault = ctx.observed_contracts[fault_name, "first"]
    if (
        fault.status != "REVIEW"
        or {(item.rule_id, item.subject) for item in fault.findings}
        != {("component.unconnected_shield_pin", "U1.2: SHIELD")}
        or observed_fault.component_symbols != {"U1": "Lint:ShieldRoleComponent"}
        or observed_fault.pin_functions != {"U1.1": "VDD", "U1.2": "SHIELD"}
        or observed_fault.nets.get("+3V3") != ("U1.1",)
        or observed_fault.component_pin_numbers.get("U1") != ("1", "2")
    ):
        raise ValueError("Native component shield-pin fault lost its exact source evidence")

    control_name = "connected-component-shield-pin-control"
    control = ctx.reports[control_name, "first"]
    observed_control = ctx.observed_contracts[control_name, "first"]
    if (
        control.status != "PASS"
        or control.findings
        or observed_control.pin_functions != {"U1.1": "VDD", "U1.2": "SHIELD"}
        or observed_control.nets.get("+3V3") != ("U1.1",)
        or observed_control.nets.get("SHIELD") != ("U1.2",)
        or observed_control.component_pin_numbers.get("U1") != ("1", "2")
    ):
        raise ValueError("Native component shield-pin assigned control no longer passes")
