"""Source-compatible synthetic netlists for numbered negative power rails."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import NetlistContract


def negative_numbered_power_rail_cases() -> dict[str, NetlistContract]:
    """Return the native-fixture fault and common-net control contracts."""
    identity = {
        "component_symbols": {
            "J1": "Lint:Port6",
            "J2": "Lint:Port6",
        },
        "component_pin_numbers": {
            reference: tuple(str(pin) for pin in range(1, 7)) for reference in ("J1", "J2")
        },
        "pin_functions": {"J1.3": "VDD", "J2.3": "VDD"},
    }
    return {
        "negative-numbered-power-fault": NetlistContract(
            components={},
            nets={"-5V_1": ("J1.3",), "-5.0V-2": ("J2.3",)},
            **identity,
        ),
        "negative-numbered-power-control": NetlistContract(
            components={},
            nets={"-5V_1": ("J1.3", "J2.3")},
            **identity,
        ),
    }
