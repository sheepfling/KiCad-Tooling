"""Small synthetic native-netlist models for exact VREF input checks."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def vref_input_netlist(
    *,
    net_name: str = "VREF",
    electrical_type: str = "power_in",
    reference: str = "U1",
    symbol: str = "Synthetic:ReferenceLoad",
    source_present: bool = False,
    dnp_input: bool = False,
) -> NetlistContract:
    """Build an exact, minimal pin/net case without project-derived data."""
    components = {
        reference: ComponentContract(value="Synthetic reference load", footprint="Synthetic:IC")
    }
    symbols = {reference: symbol}
    pin_numbers = {reference: ("1",)}
    pin_functions = {f"{reference}.1": "REF"}
    pin_types = {f"{reference}.1": electrical_type}
    nets = {net_name: (f"{reference}.1",)}
    dnp_components = (reference,) if dnp_input else ()
    if source_present:
        components["P1"] = ComponentContract(
            value="Synthetic source marker", footprint="Synthetic:Source"
        )
        symbols["P1"] = "Synthetic:PowerAnchor"
        pin_numbers["P1"] = ("1",)
        pin_functions["P1.1"] = "VOUT"
        pin_types["P1.1"] = "power_out"
        nets[net_name] = (*nets[net_name], "P1.1")
    return NetlistContract(
        components=components,
        nets=nets,
        dnp_components=dnp_components,
        component_symbols=symbols,
        pin_functions=pin_functions,
        pin_electrical_types=pin_types,
        component_pin_numbers=pin_numbers,
    )
