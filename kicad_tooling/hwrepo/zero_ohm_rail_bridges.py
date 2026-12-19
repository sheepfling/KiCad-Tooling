"""Review zero-ohm resistor links between different named voltage rails."""

from dataclasses import dataclass
from decimal import Decimal

from .netlist_contract_models import NetlistContract
from .power_rails import explicit_voltage_rail_value
from .resistor_paths import resistance_decimal_ohms
from .two_pin_passive_inventory import passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class ZeroOhmRailBridge:
    reference: str
    symbol: str
    value: str
    pins: tuple[str, str]
    nets: tuple[str, str]
    nominal_voltages: tuple[Decimal, Decimal]


def zero_ohm_rail_bridges(observed: NetlistContract) -> tuple[ZeroOhmRailBridge, ...]:
    """Find fitted zero-ohm links across different explicit voltage labels.

    The labels and nominal value are review clues. Population options and
    actual rail potentials require independent confirmation.
    """
    findings: list[ZeroOhmRailBridge] = []
    for item in passive_terminal_inventory(observed):
        if item.symbol not in {"Device:R", "Device:R_US"}:
            continue
        if resistance_decimal_ohms(item.value) != 0:
            continue
        first, second = item.nets
        if first is None or second is None or first == second:
            continue
        a, b = explicit_voltage_rail_value(first), explicit_voltage_rail_value(second)
        if a is None or b is None or a == b:
            continue
        findings.append(
            ZeroOhmRailBridge(
                item.reference, item.symbol, item.value, item.pins, (first, second), (a, b)
            )
        )
    return tuple(findings)
