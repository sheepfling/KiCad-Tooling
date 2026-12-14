"""Synthetic connector-alias cases for named return assignment divergence."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import peer_netlist


def named_return_divergence_netlist(
    *,
    assignments: tuple[tuple[str | None, str | None], ...] = (
        ("RETURN_DOMAIN_A", "RETURN_DOMAIN_B"),
        (None, None),
    ),
    pin_function: str = "GND",
    electrical_type: str = "passive",
    dnp: tuple[str, ...] = (),
    part_id: str | None = None,
    incomplete_inventory: bool = False,
    missing_metadata_pin: str | None = None,
    ambiguous_pin: str | None = None,
) -> NetlistContract:
    """Build two complete footprint peers with a role-controlled return pin."""
    return peer_netlist(
        assignments=assignments,
        functions=(pin_function, "Pin_2"),
        electrical_types=(electrical_type, "passive"),
        dnp=dnp,
        part_id=part_id,
        incomplete_inventory=incomplete_inventory,
        missing_metadata_pin=missing_metadata_pin,
        ambiguous_pin=ambiguous_pin,
    )


def three_peer_named_return_divergence_netlist(*, split_returns: bool) -> NetlistContract:
    """Build three matching peers with a common anchor and controlled returns."""
    return_assignments = (
        ("RETURN_DOMAIN_A", "RETURN_DOMAIN_B")
        if split_returns
        else ("RETURN_COMMON", "RETURN_COMMON")
    )
    observed = named_return_divergence_netlist(
        assignments=(return_assignments, ("COMMON_ANCHOR", "COMMON_ANCHOR"))
    )
    nets = {name: tuple(pins) for name, pins in observed.nets.items()}
    return_net = "RETURN_DOMAIN_C" if split_returns else "RETURN_COMMON"
    nets[return_net] = (*nets.get(return_net, ()), "J3.1")
    nets["COMMON_ANCHOR"] = (*nets["COMMON_ANCHOR"], "J3.2")
    return observed.model_copy(
        update={
            "components": {**observed.components, "J3": observed.components["J2"]},
            "nets": nets,
            "component_symbols": {
                **observed.component_symbols,
                "J3": observed.component_symbols["J2"],
            },
            "component_pin_numbers": {
                **observed.component_pin_numbers,
                "J3": observed.component_pin_numbers["J2"],
            },
            "pin_functions": {
                **observed.pin_functions,
                "J3.1": observed.pin_functions["J2.1"],
                "J3.2": observed.pin_functions["J2.2"],
            },
            "pin_electrical_types": {
                **observed.pin_electrical_types,
                "J3.1": observed.pin_electrical_types["J2.1"],
                "J3.2": observed.pin_electrical_types["J2.2"],
            },
        }
    )
