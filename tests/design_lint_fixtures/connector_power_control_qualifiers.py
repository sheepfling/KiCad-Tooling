"""Typed fault/control contracts for compound connector power qualifiers."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import NetlistContract


def connector_power_control_qualifier_cases() -> dict[str, NetlistContract]:
    """Return the typed projections for the qualifier native fixtures."""
    symbols = {
        "J1": "Synthetic:UsbPort",
        "J2": "Synthetic:SerialPort",
        "J3": "Synthetic:ShieldPort",
    }
    pin_numbers = {"J1": ("1", "2", "4"), "J2": ("7", "9", "10"), "J3": ("1",)}
    pin_functions = {
        "J1.1": "USB_VCC",
        "J1.2": "USB_3V3",
        "J1.4": "USB_GND",
        "J2.7": "SERIAL_RETURN",
        "J2.9": "SERIAL_VCC_EN",
        "J2.10": "SERIAL_3V3_PG",
        "J3.1": "USB_SHIELD_GND",
    }
    common = {
        "COMMON_RETURN": ("J1.4", "J2.7"),
        "CHASSIS": ("J3.1",),
    }
    return {
        "power-control-qualifiers-fault": NetlistContract(
            components={},
            nets={
                **common,
                "USB_SUPPLY": ("J1.1",),
                "SERIAL_SUPPLY": ("J2.9",),
                "USB_AUX_SUPPLY": ("J1.2",),
                "SERIAL_AUX_SUPPLY": ("J2.10",),
            },
            component_symbols=symbols,
            component_pin_numbers=pin_numbers,
            pin_functions=pin_functions,
        ),
        "power-control-qualifiers-control": NetlistContract(
            components={},
            nets={
                **common,
                "COMMON_SUPPLY": ("J1.1", "J2.9"),
                "COMMON_AUX_SUPPLY": ("J1.2", "J2.10"),
            },
            component_symbols=symbols,
            component_pin_numbers=pin_numbers,
            pin_functions=pin_functions,
        ),
    }
