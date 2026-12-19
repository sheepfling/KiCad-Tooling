"""Review low-resistance resistor links between voltage rails and ground."""

from dataclasses import dataclass
from decimal import Decimal

from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value
from .resistor_paths import resistance_decimal_ohms
from .two_pin_passive_inventory import passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class LowResistanceGroundBridge:
    reference: str
    symbol: str
    value: str
    pins: tuple[str, str]
    nets: tuple[str, str]
    nominal_voltages: tuple[Decimal, Decimal]


def low_resistance_ground_bridges(
    observed: NetlistContract,
) -> tuple[LowResistanceGroundBridge, ...]:
    """Find fitted resistors of at most 10 ohms to ground.

    The labels and nominal value are review clues. Population options and
    actual rail potentials require independent confirmation.
    """
    findings: list[LowResistanceGroundBridge] = []
    for item in passive_terminal_inventory(observed):
        if item.symbol not in {"Device:R", "Device:R_US"}:
            continue
        resistance = resistance_decimal_ohms(item.value)
        if resistance is None or not 0 < resistance <= Decimal(10):
            continue
        first, second = item.nets
        if first is None or second is None or first == second:
            continue
        a, b = explicit_ground_or_voltage_value(first), explicit_ground_or_voltage_value(second)
        if a is None or b is None or (a == 0) == (b == 0):
            continue
        findings.append(
            LowResistanceGroundBridge(
                item.reference, item.symbol, item.value, item.pins, (first, second), (a, b)
            )
        )
    return tuple(findings)
