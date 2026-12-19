"""Review fitted series elements between distinct explicit voltage labels."""

from dataclasses import dataclass
from decimal import Decimal

from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value
from .two_pin_passive_inventory import passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class SeriesElementRailBridge:
    reference: str
    symbol: str
    value: str
    pins: tuple[str, str]
    nets: tuple[str, str]
    nominal_voltages: tuple[Decimal, Decimal]


def series_element_rail_bridges(observed: NetlistContract) -> tuple[SeriesElementRailBridge, ...]:
    """Find supported series elements between distinct nonzero named rails."""
    findings: list[SeriesElementRailBridge] = []
    for item in passive_terminal_inventory(observed):
        if item.symbol not in {
            "Device:L",
            "Device:L_Small",
            "Device:FerriteBead",
            "Device:Fuse",
            "Device:Polyfuse",
        }:
            continue
        first, second = item.nets
        if first is None or second is None or first == second:
            continue
        a, b = explicit_ground_or_voltage_value(first), explicit_ground_or_voltage_value(second)
        if a is None or b is None or a == 0 or b == 0 or a == b:
            continue
        findings.append(
            SeriesElementRailBridge(
                item.reference, item.symbol, item.value, item.pins, (first, second), (a, b)
            )
        )
    return tuple(findings)
