"""Synthetic connector with an assigned named passive contact and a return."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def passive_contact_connector_netlist(
    *,
    function: str = "UART_TX",
    electrical_type: str = "passive",
    connected: bool = True,
    dnp: bool = False,
) -> NetlistContract:
    """Build a single connector so peer-comparison rules cannot own the contact."""
    nets = {"BOARD_GND": ("J1.2",)}
    if connected:
        nets["UART_TX"] = ("J1.1",)
    return NetlistContract(
        components={"J1": ComponentContract(value="Synthetic serial port", footprint="Synthetic")},
        nets=nets,
        dnp_components=("J1",) if dnp else (),
        component_symbols={"J1": "Synthetic:PassiveContactConnector"},
        component_pin_numbers={"J1": ("1", "2")},
        pin_functions={"J1.1": function, "J1.2": "GND"},
        pin_electrical_types={"J1.1": electrical_type, "J1.2": "passive"},
    )
