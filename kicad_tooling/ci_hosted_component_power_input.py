"""Verify source-bound generic component power-input lint fixtures."""

from __future__ import annotations

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

GENERIC_COMPONENT_POWER_INPUT_CASES = (
    "unconnected-generic-component-power-input-fault",
    "unconnected-generic-component-power-input-no-connect-fault",
    "unconnected-generic-component-power-input-control",
    "unconnected-generic-component-power-input-dnp-control",
)


def verify_generic_component_power_input_cases(ctx: ConnectorReturnFixtureContext) -> None:
    """Check native evidence for missing, no-connect, assigned, and DNP pins."""
    if not set(GENERIC_COMPONENT_POWER_INPUT_CASES) <= set(ctx.cases):
        raise ValueError("Generic component power-input fixture set is incomplete")

    fault_cases = (
        "unconnected-generic-component-power-input-fault",
        "unconnected-generic-component-power-input-no-connect-fault",
    )
    expected_subject = "U1.1: generic native power-input pin is unassigned"
    for case in fault_cases:
        report = ctx.reports[case, "first"]
        findings = tuple(
            finding
            for finding in report.findings
            if finding.rule_id == "component.unconnected_power_input"
        )
        if (
            report.status != "REVIEW"
            or len(findings) != 1
            or findings[0].subject != expected_subject
        ):
            raise ValueError(f"{case} lost its exact native power-input review finding")

    control = ctx.reports["unconnected-generic-component-power-input-control", "first"]
    if control.status != "REVIEW" or tuple(
        item.rule_id for item in control.findings if item.mode != "off"
    ) != ("component.power_input_without_physical_peer",):
        raise ValueError(
            f"Assigned power-input control has unexpected findings: {control.findings}"
        )
    dnp = ctx.reports["unconnected-generic-component-power-input-dnp-control", "first"]
    if dnp.status != "PASS" or any(item.mode != "off" for item in dnp.findings):
        raise ValueError("DNP power-input control no longer passes without lint findings")

    if (
        ctx.observed_contracts[
            "unconnected-generic-component-power-input-fault", "first"
        ].pin_electrical_types
        != {"U1.1": "power_in", "U1.2": "passive"}
        or ctx.observed_contracts[
            "unconnected-generic-component-power-input-control", "first"
        ].nets.get("POWER_INPUT_TEST")
        != ("U1.1",)
        or "U1"
        not in ctx.observed_contracts[
            "unconnected-generic-component-power-input-dnp-control", "first"
        ].dnp_components
    ):
        raise ValueError("Generic component power-input fixture lost native pin evidence")
