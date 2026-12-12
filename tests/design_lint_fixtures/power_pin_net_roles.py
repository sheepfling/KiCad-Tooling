"""Small synthetic netlists for named power-pin and net-role checks."""

from __future__ import annotations

from typing import TypedDict

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


class SupplyPinNetlistOverrides(TypedDict, total=False):
    """Optional controls accepted by the synthetic supply-pin netlist."""

    function: str
    dnp: bool
    assigned: bool
    ambiguous: bool


def positive_supply_on_return_netlist() -> NetlistContract:
    """One fitted named VDD pin is assigned to a GND net."""
    return NetlistContract(
        components={"U1": ComponentContract(value="Synthetic IC", footprint="Synthetic:IC")},
        nets={"GND": ("U1.1", "U1.2")},
        component_symbols={"U1": "Synthetic:Logic"},
        component_pin_numbers={"U1": ("1", "2")},
        pin_functions={"U1.1": "VDD", "U1.2": "GND"},
        pin_electrical_types={"U1.1": "passive", "U1.2": "passive"},
    )


def return_pin_on_positive_rail_netlist() -> NetlistContract:
    """One fitted named GND pin is assigned to a positive rail."""
    return NetlistContract(
        components={"U1": ComponentContract(value="Synthetic IC", footprint="Synthetic:IC")},
        nets={"+3V3": ("U1.1", "U1.2")},
        component_symbols={"U1": "Synthetic:Logic"},
        component_pin_numbers={"U1": ("1", "2")},
        pin_functions={"U1.1": "VDD", "U1.2": "GND"},
        pin_electrical_types={"U1.1": "passive", "U1.2": "passive"},
    )


def supply_pin_on_rail_netlist(
    rail: str,
    *,
    function: str = "VDD",
    dnp: bool = False,
    assigned: bool = True,
    ambiguous: bool = False,
) -> NetlistContract:
    """Build a two-pin synthetic supply component with controlled pin metadata."""
    nets: dict[str, tuple[str, ...]] = {"GND": ("U1.2",)}
    if assigned:
        nets[rail] = ("U1.1",)
    if ambiguous:
        nets["ALTERNATE_RAIL"] = (*nets.get("ALTERNATE_RAIL", ()), "U1.1")
    return NetlistContract(
        components={"U1": ComponentContract(value="Synthetic IC", footprint="Synthetic:IC")},
        nets=nets,
        dnp_components=("U1",) if dnp else (),
        component_symbols={"U1": "Synthetic:Logic"},
        component_pin_numbers={"U1": ("1", "2")},
        pin_functions={"U1.1": function, "U1.2": "GND"},
        pin_electrical_types={"U1.1": "passive", "U1.2": "passive"},
    )


def return_like_power_output_netlist(
    *,
    source_net: str = "VSS",
    dnp: bool = False,
    include_pin_inventory: bool = True,
    ambiguous: bool = False,
) -> NetlistContract:
    """Build one native power-output pin assigned to a controlled return-like net."""
    reference = "U1"
    nets: dict[str, tuple[str, ...]] = {
        source_net: (f"{reference}.1",),
        "GND": ("U1.2",),
    }
    if ambiguous:
        nets["GND_ALT"] = (f"{reference}.1",)
    inventory = {"U1": ("1", "2")}
    if not include_pin_inventory:
        inventory = {"U1": ("2",)}
    return NetlistContract(
        components={
            "U1": ComponentContract(value="Synthetic source", footprint="Synthetic:Source")
        },
        nets=nets,
        dnp_components=("U1",) if dnp else (),
        component_symbols={"U1": "Synthetic:Source"},
        component_pin_numbers=inventory,
        pin_functions={f"{reference}.1": "OUT", "U1.2": "GND"},
        pin_electrical_types={f"{reference}.1": "power_out", "U1.2": "power_in"},
    )


def catalog_reachability_netlists() -> tuple[NetlistContract, ...]:
    """Supply synthetic power-pin cases to the active-rule reachability audit."""
    return (
        positive_supply_on_return_netlist(),
        supply_pin_on_rail_netlist("-5V"),
        return_like_power_output_netlist(),
    )
