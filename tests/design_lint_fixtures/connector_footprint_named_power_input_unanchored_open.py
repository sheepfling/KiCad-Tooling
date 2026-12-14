"""Synthetic peer cases for unanchored named power-input opens."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import peer_netlist


def unanchored_named_power_input_open_netlist(
    *,
    assignments: tuple[tuple[str | None, str | None], ...] = (
        ("BIAS_RAIL", None),
        ("PORT_ALPHA", "PORT_BETA"),
    ),
    pin_function: str = "BIAS_IN",
    electrical_type: str = "power_in",
    dnp: tuple[str, ...] = (),
    part_id: str | None = None,
    incomplete_inventory: bool = False,
    missing_metadata_pin: str | None = None,
    ambiguous_pin: str | None = None,
) -> NetlistContract:
    """Build matching connector aliases with no common assignment anchor."""
    return peer_netlist(
        assignments=assignments,
        functions=(pin_function, "CHANNEL_IO"),
        electrical_types=(electrical_type, "bidirectional"),
        dnp=dnp,
        part_id=part_id,
        incomplete_inventory=incomplete_inventory,
        missing_metadata_pin=missing_metadata_pin,
        ambiguous_pin=ambiguous_pin,
    )


def three_peer_named_power_input_open_netlist(*, third_peer_open: bool) -> NetlistContract:
    """Build a three-peer case with two assigned inputs and no common anchor."""
    observed = unanchored_named_power_input_open_netlist(
        assignments=(
            ("BIAS_RAIL", "BIAS_RAIL"),
            ("AUXILIARY_LEFT", "AUXILIARY_RIGHT"),
        )
    )
    nets = {name: tuple(pins) for name, pins in observed.nets.items()}
    nets["AUXILIARY_THIRD"] = ("J3.2",)
    if not third_peer_open:
        nets["BIAS_RAIL"] = (*nets["BIAS_RAIL"], "J3.1")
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
