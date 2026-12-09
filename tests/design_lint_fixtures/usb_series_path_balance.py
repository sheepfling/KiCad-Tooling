"""Small synthetic netlists for USB D+/D- path symmetry review."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.usb_peer_reference_support import usb_peer_netlist


def usb_series_path_balance_netlist(
    *,
    positive_resistor: str | None = None,
    negative_resistor: str | None = None,
) -> NetlistContract:
    """Build one exact USB peer pair with optional fitted series resistors."""
    base = usb_peer_netlist()
    nets = {name: pins for name, pins in base.nets.items() if name not in {"USB_DP", "USB_DM"}}
    components = dict(base.components)
    symbols = dict(base.component_symbols)
    functions = dict(base.pin_functions)
    electrical_types = dict(base.pin_electrical_types)
    pin_numbers = dict(base.component_pin_numbers)
    for net, connector_pin, phy_pin, resistor, value in (
        ("USB_DP", "J1.1", "U1.1", "R1", positive_resistor),
        ("USB_DM", "J1.2", "U1.2", "R2", negative_resistor),
    ):
        if value is None:
            nets[net] = (connector_pin, phy_pin)
            continue
        phy_net = f"{net}_PHY"
        nets[net] = (connector_pin, f"{resistor}.1")
        nets[phy_net] = (f"{resistor}.2", phy_pin)
        components[resistor] = ComponentContract(value=value, footprint="Synthetic:0603")
        symbols[resistor] = "Device:R"
        functions.update({f"{resistor}.1": "~", f"{resistor}.2": "~"})
        electrical_types.update({f"{resistor}.1": "passive", f"{resistor}.2": "passive"})
        pin_numbers[resistor] = ("1", "2")
    return base.model_copy(
        update={
            "components": components,
            "nets": nets,
            "component_symbols": symbols,
            "pin_functions": functions,
            "pin_electrical_types": electrical_types,
            "component_pin_numbers": pin_numbers,
        }
    )
