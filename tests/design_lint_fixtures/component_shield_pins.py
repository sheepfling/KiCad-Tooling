"""Synthetic native-netlist cases for named open component shield pins."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def component_shield_pin_netlist(
    *,
    reference: str = "U1",
    function: str = "SHIELD",
    connected: bool = False,
    dnp: tuple[str, ...] = (),
    pin_inventory: tuple[str, ...] = ("1", "2"),
    include_symbol: bool = True,
    include_electrical_type: bool = True,
) -> NetlistContract:
    """Build one exact shield function and one assigned ordinary signal pin."""
    shield_pin = f"{reference}.1"
    signal_pin = f"{reference}.2"
    nets = {"SIGNAL": (signal_pin,)}
    if connected:
        nets["CHASSIS_TEST"] = (shield_pin,)
    return NetlistContract(
        components={
            reference: ComponentContract(
                value="Synthetic shield interface", footprint="Synthetic:Interface"
            )
        },
        nets=nets,
        dnp_components=dnp,
        component_symbols={reference: "Synthetic:ShieldInterface"} if include_symbol else {},
        pin_functions={shield_pin: function, signal_pin: "DATA"},
        pin_electrical_types=(
            {shield_pin: "passive", signal_pin: "input"}
            if include_electrical_type
            else {signal_pin: "input"}
        ),
        component_pin_numbers={reference: pin_inventory},
    )
