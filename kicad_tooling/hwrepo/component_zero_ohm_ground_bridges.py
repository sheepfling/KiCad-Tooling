"""Review zero-ohm links between named voltage rails and ground references."""

from .component_zero_ohm_rail_bridges import ZeroOhmRailBridge
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value
from .resistor_paths import resistance_decimal_ohms
from .two_pin_passive_inventory import passive_terminal_inventory


def zero_ohm_ground_bridges(observed: NetlistContract) -> tuple[ZeroOhmRailBridge, ...]:
    """Find zero-ohm links from an explicit nonzero voltage label to GND or 0V."""
    findings: list[ZeroOhmRailBridge] = []
    for item in passive_terminal_inventory(observed):
        if item.symbol not in {"Device:R", "Device:R_US"}:
            continue
        if resistance_decimal_ohms(item.value) != 0:
            continue
        first, second = item.nets
        if first is None or second is None or first == second:
            continue
        a = explicit_ground_or_voltage_value(first)
        b = explicit_ground_or_voltage_value(second)
        if a is None or b is None or (a == 0) == (b == 0):
            continue
        findings.append(
            ZeroOhmRailBridge(
                item.reference, item.symbol, item.value, item.pins, (first, second), (a, b)
            )
        )
    return tuple(findings)
