"""Minimal synthetic netlists for custom-function connector power-input opens."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract


def named_power_input_netlist(
    *,
    function: str = "USB_VBUS",
    electrical_type: str = "power_in",
    assigned: bool = False,
    dnp: bool = False,
    connector: bool = True,
    inventory: tuple[str, ...] = ("1",),
) -> NetlistContract:
    """Return one source-shaped connector pin with controlled native metadata."""
    reference = "J1" if connector else "U1"
    pin = f"{reference}.1"
    return NetlistContract(
        components={
            reference: ComponentContract(
                value="Synthetic single-contact port",
                footprint="Synthetic:SingleContact",
            )
        },
        nets={"SYNTHETIC_INPUT": (pin,)} if assigned else {},
        dnp_components=(reference,) if dnp else (),
        component_symbols={reference: "Synthetic:Port" if connector else "Device:IC"},
        pin_functions={pin: function},
        pin_electrical_types={pin: electrical_type},
        component_pin_numbers={reference: inventory},
    )
