"""Review a fitted low-value link directly parallel to a fitted fuse."""

from dataclasses import dataclass
from decimal import Decimal

from .netlist_contract_models import NetlistContract
from .resistor_paths import resistance_decimal_ohms
from .two_pin_passive_inventory import passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class FuseLowResistanceBypass:
    fuse: str
    link: str
    fuse_symbol: str
    link_symbol: str
    link_value: str
    nets: tuple[str, str]
    fuse_pins: tuple[str, str]
    link_pins: tuple[str, str]
    link_nets: tuple[str, str]


def fuse_low_resistance_bypasses(observed: NetlistContract) -> tuple[FuseLowResistanceBypass, ...]:
    """Find exact supported fitted fuses and low-value links sharing both distinct nets."""
    inventory = passive_terminal_inventory(observed)
    links: dict[frozenset[str], list[tuple[str, str, str, tuple[str, str], tuple[str, str]]]] = {}
    for item in inventory:
        first, second = item.nets
        if (
            item.symbol not in {"Device:R", "Device:R_US"}
            or first is None
            or second is None
            or first.casefold() == second.casefold()
        ):
            continue
        resistance = resistance_decimal_ohms(item.value)
        if resistance is None or not 0 < resistance <= Decimal(10):
            continue
        pair = frozenset((first.casefold(), second.casefold()))
        links.setdefault(pair, []).append(
            (item.reference, item.symbol, item.value, item.pins, (first, second))
        )

    findings: list[FuseLowResistanceBypass] = []
    for item in inventory:
        first, second = item.nets
        if (
            item.symbol not in {"Device:Fuse", "Device:Polyfuse"}
            or first is None
            or second is None
            or first.casefold() == second.casefold()
        ):
            continue
        for reference, symbol, value, pins, link_nets in links.get(
            frozenset((first.casefold(), second.casefold())), ()
        ):
            findings.append(
                FuseLowResistanceBypass(
                    item.reference,
                    reference,
                    item.symbol,
                    symbol,
                    value,
                    (first, second),
                    item.pins,
                    pins,
                    link_nets,
                )
            )
    return tuple(findings)
