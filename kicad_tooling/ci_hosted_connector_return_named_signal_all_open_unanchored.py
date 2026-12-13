"""Verify source-bound evidence for unanchored named-signal all-open review."""

from __future__ import annotations

import json

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

RULE_ID = "connector.footprint_named_signal_all_open_unanchored"
FAULT_CASE = "footprint-alias-named-signal-unanchored-all-open-fault"
CONTROL_CASE = "footprint-alias-named-signal-unanchored-all-open-control"


def verify_unanchored_named_signal_all_open(
    ctx: ConnectorReturnFixtureContext,
) -> dict[str, str]:
    """Bind the unanchored signal prompt to both native assignments and control."""
    fault = ctx.reports[FAULT_CASE, "first"]
    observed = ctx.observed_contracts[FAULT_CASE, "first"]
    coverage = fault.connector_peer_pin_coverage
    if (
        coverage is None
        or coverage.netlist_sha256 != ctx.netlist_hashes[FAULT_CASE, "first"]
        or any(
            observed.components[reference].part_id is not None
            or observed.components[reference].value != "Synthetic named signal-output peer"
            or observed.components[reference].footprint != "Synthetic:Package"
            for reference in ("J1", "J2")
        )
        or observed.component_symbols["J1"] == observed.component_symbols["J2"]
        or observed.component_pin_numbers["J1"] != ("1", "2")
        or observed.component_pin_numbers["J2"] != ("1", "2")
        or any(
            observed.pin_functions.get(f"{reference}.{number}") != function
            or observed.pin_electrical_types.get(f"{reference}.{number}") != pin_type
            for reference in ("J1", "J2")
            for number, function, pin_type in (
                ("1", "UART_TX", "output"),
                ("2", "2", "passive"),
            )
        )
    ):
        raise ValueError("Unanchored named-signal fixture lost complete peer evidence")

    alias = coverage.footprint_alias_coverage
    nets = {net: set(pins) for net, pins in observed.nets.items()}
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    if (
        len(findings) != 1
        or "UART_TX" in nets
        or nets.get("PORT_A") != {"J1.2"}
        or nets.get("PORT_B") != {"J2.2"}
        or findings[0].evidence.get("assignments") != ("J1.1=<unassigned>", "J2.1=<unassigned>")
        or findings[0].evidence.get("common_anchor_pin_numbers") != ()
        or alias.named_signal_all_open_peer_pin_group_count != 1
        or alias.named_signal_all_open_finding_count != 0
        or alias.unanchored_named_signal_all_open_peer_pin_group_count != 1
        or alias.unanchored_named_signal_all_open_finding_count != 1
    ):
        raise ValueError("Native unanchored signal fault lost its exact pin/net evidence")

    control = ctx.reports[CONTROL_CASE, "first"]
    control_observed = ctx.observed_contracts[CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    control_alias = None if control_coverage is None else control_coverage.footprint_alias_coverage
    control_nets = {net: set(pins) for net, pins in control_observed.nets.items()}
    if (
        control_alias is None
        or any(item.rule_id == RULE_ID for item in control.findings)
        or control_nets.get("UART_TX_A") != {"J1.1"}
        or control_nets.get("UART_TX_B") != {"J2.1"}
        or control_nets.get("PORT_A") != {"J1.2"}
        or control_nets.get("PORT_B") != {"J2.2"}
        or control_alias.named_signal_all_open_peer_pin_group_count != 0
        or control_alias.unanchored_named_signal_all_open_finding_count != 0
    ):
        raise ValueError("Assigned unanchored named-signal control produced a false prompt")

    return {
        FAULT_CASE: json.dumps(
            coverage.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
    }
