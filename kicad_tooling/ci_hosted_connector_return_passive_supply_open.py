"""Verify native evidence for open passive supply contacts on connector peers."""

from __future__ import annotations

import json
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

RULE_ID = "connector.footprint_passive_supply_open_outlier"
FAULT_CASE = "footprint-alias-passive-supply-open-fault"
CONTROL_CASE = "footprint-alias-passive-supply-open-control"

FIXTURE_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "7bc739f0570fb08f62bea9ccf351152cec70b230e9e385b2c9233e64c532c064",
        CONTROL_CASE: "15b76be649bde94554f9bce85fadb790b10323b7a6d49c8f017e2c4ef915d3b4",
    }
)


def passive_supply_open_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the isolated synthetic fault/control sources for this rule."""
    source_root = fixture_root / "connector-footprint-passive-supply-open-native"
    return {
        FAULT_CASE: source_root / "fault.kicad_sch",
        CONTROL_CASE: source_root / "control.kicad_sch",
    }


def verify_passive_supply_open_fault_and_control(
    ctx: ConnectorReturnFixtureContext,
) -> dict[str, str]:
    """Bind the open-contact prompt to exact native evidence and its common-net control."""
    fault = ctx.reports[FAULT_CASE, "first"]
    observed = ctx.observed_contracts[FAULT_CASE, "first"]
    coverage = fault.connector_peer_pin_coverage
    if (
        fault.status != "REVIEW"
        or coverage is None
        or coverage.netlist_sha256 != ctx.netlist_hashes[FAULT_CASE, "first"]
        or not any(item.rule_id == RULE_ID for item in fault.findings)
        or observed.components["J1"].part_id is not None
        or observed.components["J2"].part_id is not None
        or observed.components["J1"].value != observed.components["J2"].value
        or observed.components["J1"].footprint != observed.components["J2"].footprint
        or observed.component_symbols["J1"] == observed.component_symbols["J2"]
        or observed.component_pin_numbers["J1"] != ("1", "2")
        or observed.component_pin_numbers["J2"] != ("1", "2")
        or any(
            observed.pin_functions.get(f"{reference}.{number}") != function
            or observed.pin_electrical_types.get(f"{reference}.{number}") != "passive"
            for reference in ("J1", "J2")
            for number, function in (("1", "VCC"), ("2", "2"))
        )
    ):
        raise ValueError("Native passive supply-open fixture lost complete peer evidence")

    alias = coverage.footprint_alias_coverage
    nets = {net: set(pins) for net, pins in observed.nets.items()}
    finding = next(item for item in fault.findings if item.rule_id == RULE_ID)
    if (
        nets.get("VCC") != {"J1.1"}
        or nets.get("COMMON_ANCHOR") != {"J1.2", "J2.2"}
        or finding.evidence.get("assignments") != ("J1.1=VCC", "J2.1=<unassigned>")
        or finding.evidence.get("open_pins") != ("J2.1",)
        or finding.evidence.get("pin_function") != ("VCC",)
        or finding.evidence.get("pin_electrical_type") != ("passive",)
        or finding.evidence.get("common_anchor_pin_numbers") != ("2",)
        or alias.open_peer_pin_group_count != 1
        or alias.open_outlier_finding_count != 1
    ):
        raise ValueError("Native passive supply-open fault lost exact assignment evidence")

    control = ctx.reports[CONTROL_CASE, "first"]
    control_observed = ctx.observed_contracts[CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    if control_coverage is None:
        raise ValueError("Native common-net passive supply control lacks coverage")
    control_alias = control_coverage.footprint_alias_coverage
    control_nets = {net: set(pins) for net, pins in control_observed.nets.items()}
    if (
        control.status != "PASS"
        or control.findings
        or control_nets.get("VCC") != {"J1.1", "J2.1"}
        or control_nets.get("COMMON_ANCHOR") != {"J1.2", "J2.2"}
        or control_alias.open_outlier_finding_count != 0
    ):
        raise ValueError("Native common-net passive supply control did not remain quiet")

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
