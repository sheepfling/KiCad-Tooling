"""Review fitted fuses directly connected in parallel."""

from dataclasses import dataclass
from itertools import combinations

from .netlist_contract_models import NetlistContract
from .two_pin_passive_inventory import PassiveTerminalInventory, passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class ParallelFuses:
    references: tuple[str, str]
    symbols: tuple[str, str]
    pins: tuple[tuple[str, str], tuple[str, str]]
    nets: tuple[str, str]
    second_nets: tuple[str, str]


def parallel_fuses(observed: NetlistContract) -> tuple[ParallelFuses, ...]:
    """Find fitted supported fuses sharing both distinct, uniquely assigned nets."""
    groups: dict[frozenset[str], list[PassiveTerminalInventory]] = {}
    for item in passive_terminal_inventory(observed):
        first, second = item.nets
        if (
            item.symbol not in {"Device:Fuse", "Device:Polyfuse"}
            or first is None
            or second is None
            or first.casefold() == second.casefold()
        ):
            continue
        groups.setdefault(frozenset((first.casefold(), second.casefold())), []).append(item)
    findings: list[ParallelFuses] = []
    for group in groups.values():
        for a, b in combinations(group, 2):
            first, second = a.nets
            third, fourth = b.nets
            assert first is not None and second is not None
            assert third is not None and fourth is not None
            findings.append(
                ParallelFuses(
                    (a.reference, b.reference),
                    (a.symbol, b.symbol),
                    (a.pins, b.pins),
                    (first, second),
                    (third, fourth),
                )
            )
    return tuple(findings)
