"""Typed contracts matching the native repeated supply-pin fixture sources."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def native_repeated_supply_pin_netlist(*, split: bool = True) -> NetlistContract:
    """Return native-shaped pin metadata for a split fault or shared-net control."""
    nets = {"+3V3": ("U1.1",), "3.3V": ("U1.2",)} if split else {"+3V3": ("U1.1", "U1.2")}
    return NetlistContract(
        components={
            "U1": ComponentContract(
                value="Synthetic multi-supply IC", footprint="Synthetic:MultiSupplyIC"
            )
        },
        nets=nets,
        component_symbols={"U1": "Lint:MultiSupplyIC"},
        component_pin_numbers={"U1": ("1", "2")},
        pin_functions={"U1.1": "VDD", "U1.2": "VDD"},
        pin_electrical_types={"U1.1": "power_in", "U1.2": "power_in"},
    )
