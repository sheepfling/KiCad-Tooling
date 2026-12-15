"""Verify native source evidence for named connector return-net splits."""

from __future__ import annotations

import json

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

RULE_ID = "connector.footprint_named_return_assignment_divergence"
FAULT_CASE = "footprint-alias-named-return-divergence-fault"
CONTROL_CASE = "footprint-alias-named-return-divergence-control"
THREE_PEER_FAULT_CASE = "footprint-alias-named-return-three-peer-fault"
THREE_PEER_CONTROL_CASE = "footprint-alias-named-return-three-peer-control"


def verify_footprint_alias_named_return_divergence(
    ctx: ConnectorReturnFixtureContext,
) -> dict[str, str]:
    """Bind the return review cue to current native assignments and coverage."""
    fault = ctx.reports[FAULT_CASE, "first"]
    observed = ctx.observed_contracts[FAULT_CASE, "first"]
    coverage = fault.connector_peer_pin_coverage
    finding = next((item for item in fault.findings if item.rule_id == RULE_ID), None)
    nets = {net: set(pins) for net, pins in observed.nets.items()}
    if (
        coverage is None
        or coverage.netlist_sha256 != ctx.netlist_hashes[FAULT_CASE, "first"]
        or finding is None
        or finding.mode != "review"
        or finding.disposition != "OPEN"
        or observed.components["J1"].part_id is not None
        or observed.components["J2"].part_id is not None
        or observed.components["J1"].value != "Synthetic named return divergence peer"
        or observed.components["J2"].value != "Synthetic named return divergence peer"
        or observed.components["J1"].footprint != "Synthetic:Package"
        or observed.components["J2"].footprint != "Synthetic:Package"
        or observed.component_symbols["J1"] == observed.component_symbols["J2"]
        or observed.component_pin_numbers["J1"] != ("1", "2")
        or observed.component_pin_numbers["J2"] != ("1", "2")
        or observed.pin_functions.get("J1.1") != "GND"
        or observed.pin_functions.get("J2.1") != "GND"
        or observed.pin_electrical_types.get("J1.1") != "passive"
        or observed.pin_electrical_types.get("J2.1") != "passive"
        or nets.get("RETURN_DOMAIN_A") != {"J1.1"}
        or nets.get("RETURN_DOMAIN_B") != {"J2.1"}
        or finding.evidence.get("assignments") != ("J1.1=RETURN_DOMAIN_A", "J2.1=RETURN_DOMAIN_B")
        or finding.evidence.get("common_anchor_pin_numbers") != ("2",)
    ):
        raise ValueError("Native named return fixture lost complete peer evidence")

    alias = coverage.footprint_alias_coverage
    if (
        alias.named_return_different_assignment_pin_group_count != 1
        or alias.named_return_divergence_finding_count != 1
        or alias.common_anchor_group_count != 1
    ):
        raise ValueError("Native named return coverage must match the exact split candidate")

    control = ctx.reports[CONTROL_CASE, "first"]
    control_observed = ctx.observed_contracts[CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    control_alias = None if control_coverage is None else control_coverage.footprint_alias_coverage
    control_nets = {net: set(pins) for net, pins in control_observed.nets.items()}
    if (
        control_alias is None
        or control_nets.get("GND") != {"J1.1", "J2.1"}
        or control_nets.get("COMMON_ANCHOR") != {"J1.2", "J2.2"}
        or any(item.rule_id == RULE_ID for item in control.findings)
        or control_alias.named_return_different_assignment_pin_group_count != 0
        or control_alias.named_return_divergence_finding_count != 0
    ):
        raise ValueError("Native common-return control is not quiet")

    three_peer_receipt = _verify_three_peer_named_return_divergence(ctx)

    return {
        FAULT_CASE: json.dumps(
            coverage.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ),
        THREE_PEER_FAULT_CASE: three_peer_receipt,
    }


def _verify_three_peer_named_return_divergence(ctx: ConnectorReturnFixtureContext) -> str:
    """Validate a three-peer return split and its all-common native control."""
    fault = ctx.reports[THREE_PEER_FAULT_CASE, "first"]
    observed = ctx.observed_contracts[THREE_PEER_FAULT_CASE, "first"]
    coverage = fault.connector_peer_pin_coverage
    finding = next((item for item in fault.findings if item.rule_id == RULE_ID), None)
    nets = {net: set(pins) for net, pins in observed.nets.items()}
    if (
        coverage is None
        or coverage.netlist_sha256 != ctx.netlist_hashes[THREE_PEER_FAULT_CASE, "first"]
        or finding is None
        or finding.mode != "review"
        or finding.disposition != "OPEN"
        or any(observed.components[ref].part_id is not None for ref in ("J1", "J2", "J3"))
        or any(
            observed.components[ref].value != "Synthetic named return divergence peer"
            or observed.components[ref].footprint != "Synthetic:Package"
            or observed.component_pin_numbers[ref] != ("1", "2")
            for ref in ("J1", "J2", "J3")
        )
        or len({observed.component_symbols[ref] for ref in ("J1", "J2", "J3")}) != 2
        or any(observed.pin_functions.get(f"{ref}.1") != "GND" for ref in ("J1", "J2", "J3"))
        or any(
            observed.pin_electrical_types.get(f"{ref}.1") != "passive" for ref in ("J1", "J2", "J3")
        )
        or nets.get("RETURN_DOMAIN_A") != {"J1.1"}
        or nets.get("RETURN_DOMAIN_B") != {"J2.1"}
        or nets.get("RETURN_DOMAIN_C") != {"J3.1"}
        or nets.get("COMMON_ANCHOR") != {"J1.2", "J2.2", "J3.2"}
        or finding.evidence.get("assignments")
        != (
            "J1.1=RETURN_DOMAIN_A",
            "J2.1=RETURN_DOMAIN_B",
            "J3.1=RETURN_DOMAIN_C",
        )
        or finding.evidence.get("common_anchor_pin_numbers") != ("2",)
    ):
        raise ValueError("Native three-peer named return fault lost source-bound peer evidence")

    alias = coverage.footprint_alias_coverage
    if (
        alias.named_return_different_assignment_pin_group_count != 1
        or alias.named_return_divergence_finding_count != 1
        or alias.common_anchor_group_count != 1
    ):
        raise ValueError("Native three-peer return coverage must match the split candidate")

    control = ctx.reports[THREE_PEER_CONTROL_CASE, "first"]
    control_observed = ctx.observed_contracts[THREE_PEER_CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    control_alias = None if control_coverage is None else control_coverage.footprint_alias_coverage
    control_nets = {net: set(pins) for net, pins in control_observed.nets.items()}
    if (
        control_alias is None
        or control_nets.get("GND") != {"J1.1", "J2.1", "J3.1"}
        or control_nets.get("COMMON_ANCHOR") != {"J1.2", "J2.2", "J3.2"}
        or any(item.rule_id == RULE_ID for item in control.findings)
        or control_alias.named_return_different_assignment_pin_group_count != 0
        or control_alias.named_return_divergence_finding_count != 0
    ):
        raise ValueError("Native three-peer common-return control is not quiet")

    return json.dumps(coverage.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
