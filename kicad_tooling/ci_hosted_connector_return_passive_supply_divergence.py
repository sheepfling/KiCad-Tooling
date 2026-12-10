"""Verify source-bound native evidence for passive supply contact divergence."""

from __future__ import annotations

import json
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

RULE_ID = "connector.footprint_passive_supply_assignment_divergence"
FAULT_CASE = "footprint-alias-passive-supply-divergence-fault"
CONTROL_CASE = "footprint-alias-passive-supply-divergence-control"

FIXTURE_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "8fd71bb07b9bb6a9b8e312b18e482477f638fc73d2592f19a1d9e1e193238736",
        CONTROL_CASE: "52fe1fee0412c8186c0169e88c0dae4b2c9f5c7e1c054aeab1b78c126cd132c3",
    }
)


def passive_supply_divergence_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return only the synthetic source pair for this lint's native check."""
    source_root = fixture_root / "connector-footprint-passive-supply-divergence-native"
    return {
        FAULT_CASE: source_root / "fault.kicad_sch",
        CONTROL_CASE: source_root / "control.kicad_sch",
    }


def verify_footprint_alias_passive_supply_divergence(
    ctx: ConnectorReturnFixtureContext,
) -> dict[str, str]:
    """Bind split passive VCC aliases to their common-net native control."""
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
        or not observed.components["J1"].value
        or observed.components["J1"].value != observed.components["J2"].value
        or not observed.components["J1"].footprint
        or observed.components["J1"].footprint != observed.components["J2"].footprint
        or observed.component_symbols["J1"] == observed.component_symbols["J2"]
        or observed.component_pin_numbers["J1"] != ("1", "2")
        or observed.component_pin_numbers["J2"] != ("1", "2")
        or any(
            observed.pin_functions.get(f"{reference}.{number}") != function
            or observed.pin_electrical_types.get(f"{reference}.{number}") != pin_type
            for reference in ("J1", "J2")
            for number, function, pin_type in (
                ("1", "Pin_1", "passive"),
                ("2", "VCC", "passive"),
            )
        )
    ):
        raise ValueError("Native passive supply divergence fixture lost complete peer evidence")

    alias = coverage.footprint_alias_coverage
    nets = {net: set(pins) for net, pins in observed.nets.items()}
    finding = next(item for item in fault.findings if item.rule_id == RULE_ID)
    if (
        nets.get("AUX_DETECT_A") != {"J1.2"}
        or nets.get("AUX_DETECT_B") != {"J2.2"}
        or nets.get("COMMON_ANCHOR") != {"J1.1", "J2.1"}
        or finding.evidence.get("assignments") != ("J1.2=AUX_DETECT_A", "J2.2=AUX_DETECT_B")
        or finding.evidence.get("pin_function") != ("VCC",)
        or finding.evidence.get("pin_electrical_type") != ("passive",)
        or finding.evidence.get("common_anchor_pin_numbers") != ("1",)
        or alias.status != "EVALUATED"
        or alias.candidate_group_count != 1
        or alias.eligible_peer_group_count != 1
        or alias.peer_scope_group_count != 1
        or alias.common_anchor_group_count != 1
        or alias.named_passive_different_assignment_pin_group_count != 1
        or alias.named_passive_divergence_finding_count != 1
        or alias.unanchored_named_passive_divergence_pin_group_count != 0
    ):
        raise ValueError("Native passive supply fault lost exact nets or coverage evidence")

    control = ctx.reports[CONTROL_CASE, "first"]
    control_observed = ctx.observed_contracts[CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    control_alias = None if control_coverage is None else control_coverage.footprint_alias_coverage
    control_nets = {net: set(pins) for net, pins in control_observed.nets.items()}
    if (
        control.status != "PASS"
        or control.findings
        or control_alias is None
        or control_nets.get("AUX_DETECT") != {"J1.2", "J2.2"}
        or control_nets.get("COMMON_ANCHOR") != {"J1.1", "J2.1"}
        or control_alias.named_passive_different_assignment_pin_group_count != 0
        or control_alias.named_passive_divergence_finding_count != 0
    ):
        raise ValueError("Native common-net passive supply control did not remain quiet")

    return {
        FAULT_CASE: json.dumps(
            coverage.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
    }
