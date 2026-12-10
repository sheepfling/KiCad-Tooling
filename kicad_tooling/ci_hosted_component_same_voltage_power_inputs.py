"""Verify native same-voltage split supply-input fixtures."""

from __future__ import annotations

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

SAME_VOLTAGE_POWER_INPUT_CASES = (
    "same-voltage-power-input-split-fault",
    "same-voltage-power-input-common-control",
)
RULE_ID = "component.same_voltage_power_inputs_split"


def verify_same_voltage_power_input_cases(ctx: ConnectorReturnFixtureContext) -> None:
    """Check source-bound fault/control pin identities and the configured review."""
    if set(ctx.cases) != set(SAME_VOLTAGE_POWER_INPUT_CASES):
        raise ValueError("Same-voltage power-input fixture set is incomplete")

    fault_case, control_case = SAME_VOLTAGE_POWER_INPUT_CASES
    fault = ctx.reports[fault_case, "first"]
    observed_fault = ctx.observed_contracts[fault_case, "first"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    expected_evidence = {
        "U1.1": ("+3V3",),
        "U1.2": ("3.3V",),
        "native_pin_functions": ("U1.1=VDD", "U1.2=VDDIO"),
        "recognized_power_function_keys": ("U1.1=vdd", "U1.2=vddio"),
    }
    fault_checks = {
        "review_status": fault.status == "REVIEW",
        "single_finding": len(findings) == 1,
        "finding_evidence": len(findings) == 1 and findings[0].evidence == expected_evidence,
        "pin_functions": observed_fault.pin_functions == {"U1.1": "VDD", "U1.2": "VDDIO"},
        "pin_electrical_types": observed_fault.pin_electrical_types
        == {"U1.1": "power_in", "U1.2": "power_in"},
        "component_pin_numbers": observed_fault.component_pin_numbers == {"U1": ("1", "2")},
    }
    failed_checks = tuple(name for name, passed in fault_checks.items() if not passed)
    if failed_checks:
        evidence_detail = (
            f"; actual evidence={findings[0].evidence!r}"
            if "finding_evidence" in failed_checks and len(findings) == 1
            else ""
        )
        raise ValueError(
            "Native same-voltage power-input fault evidence failed: "
            f"{', '.join(failed_checks)}{evidence_detail}"
        )

    control = ctx.reports[control_case, "first"]
    observed_control = ctx.observed_contracts[control_case, "first"]
    if (
        any(item.rule_id == RULE_ID for item in control.findings)
        or observed_control.nets.get("+3V3") != ("U1.1", "U1.2")
        or observed_control.pin_functions != {"U1.1": "VDD", "U1.2": "VDDIO"}
        or observed_control.pin_electrical_types != {"U1.1": "power_in", "U1.2": "power_in"}
    ):
        raise ValueError("Native common-rail control no longer clears the target rule")
