"""Review inductors between named voltage rails and ground references."""

from dataclasses import dataclass
from decimal import Decimal

from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value
from .two_pin_passive_inventory import passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class InductorGroundBridge:
    reference: str
    symbol: str
    value: str
    pins: tuple[str, str]
    nets: tuple[str, str]
    nominal_voltages: tuple[Decimal, Decimal]


def inductor_ground_bridges(observed: NetlistContract) -> tuple[InductorGroundBridge, ...]:
    """Find inductors from an explicit nonzero voltage label to GND or 0V."""
    findings: list[InductorGroundBridge] = []
    for item in passive_terminal_inventory(observed):
        if item.symbol not in {"Device:L", "Device:L_Small"}:
            continue
        first, second = item.nets
        if first is None or second is None or first == second:
            continue
        a = explicit_ground_or_voltage_value(first)
        b = explicit_ground_or_voltage_value(second)
        if a is None or b is None or (a == 0) == (b == 0):
            continue
        findings.append(
            InductorGroundBridge(
                item.reference, item.symbol, item.value, item.pins, (first, second), (a, b)
            )
        )
    return tuple(findings)
