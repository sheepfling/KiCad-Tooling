"""Verify native evidence for named return contacts open on peer aliases."""

from __future__ import annotations

import json

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

RULE_ID = "connector.footprint_named_return_open_outlier_unanchored"
FAULT_CASE = "footprint-alias-named-return-unanchored-open-fault"
CONTROL_CASE = "footprint-alias-named-return-unanchored-open-control"


def verify_footprint_alias_named_return_unanchored_open(
    ctx: ConnectorReturnFixtureContext,
) -> dict[str, str]:
    """Bind the review prompt to the synthetic native source and valid control."""
    fault = ctx.reports[FAULT_CASE, "first"]
    observed = ctx.observed_contracts[FAULT_CASE, "first"]
    coverage = fault.connector_peer_pin_coverage
    if (
        fault.status != "REVIEW"
        or coverage is None
        or coverage.netlist_sha256 != ctx.netlist_hashes[FAULT_CASE, "first"]
        or tuple(item.rule_id for item in fault.findings if item.disposition != "RULE_OFF")
        != (RULE_ID,)
        or any(
            observed.components[reference].part_id is not None
            or observed.components[reference].value != "Synthetic named return peer"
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
                ("1", "SIGNAL_GND", "passive"),
                ("2", "2", "passive"),
            )
        )
    ):
        raise ValueError("Native named return fixture lost complete peer evidence")

    alias = coverage.footprint_alias_coverage
    nets = {net: set(pins) for net, pins in observed.nets.items()}
    finding = next(item for item in fault.findings if item.rule_id == RULE_ID)
    if (
        nets.get("SIGNAL_GND") != {"J1.1"}
        or (nets.get("ANCHOR_A") != {"J1.2"} or nets.get("ANCHOR_B") != {"J2.2"})
        or finding.evidence.get("assignments") != ("J1.1=SIGNAL_GND", "J2.1=<unassigned>")
        or finding.evidence.get("open_pins") != ("J2.1",)
        or finding.evidence.get("pin_electrical_type") != ("passive",)
        or finding.evidence.get("common_anchor_pin_numbers") != ()
        or alias.unanchored_open_peer_pin_group_count != 1
        or alias.open_outlier_finding_count != 0
    ):
        raise ValueError("Native named return fault lost exact assignment evidence")

    control = ctx.reports[CONTROL_CASE, "first"]
    control_observed = ctx.observed_contracts[CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    if control_coverage is None:
        raise ValueError("Native common-net return control lacks coverage")
    control_alias = control_coverage.footprint_alias_coverage
    control_nets = {net: set(pins) for net, pins in control_observed.nets.items()}
    if (
        control.status != "PASS"
        or any(item.disposition != "RULE_OFF" for item in control.findings)
        or control_nets.get("SIGNAL_GND") != {"J1.1", "J2.1"}
        or (control_nets.get("ANCHOR_A") != {"J1.2"} or control_nets.get("ANCHOR_B") != {"J2.2"})
        or control_alias.open_outlier_finding_count != 0
    ):
        raise ValueError("Native common-net return control did not remain quiet")

    return {
        FAULT_CASE: json.dumps(
            coverage.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ),
        CONTROL_CASE: json.dumps(
            control_coverage.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ),
    }
