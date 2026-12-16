"""Bounded simple resistor chains between authored power-path nets."""

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal

from .resistor_paths import DirectResistor


@dataclass(frozen=True, slots=True)
class ResistiveChain:
    references: tuple[str, ...]
    resistance_ohms: float


def low_resistance_chains(
    resistors: tuple[DirectResistor, ...],
    first: str,
    second: str,
    max_parts: int,
    max_ohms: float = 1.0,
) -> Iterator[ResistiveChain]:
    """Yield simple paths within the decimal resistance ceiling in stable order."""
    limit = Decimal(str(max_ohms))
    edges: dict[str, list[tuple[str, DirectResistor]]] = {}
    for resistor in resistors:
        edges.setdefault(resistor.first_net, []).append((resistor.second_net, resistor))
        edges.setdefault(resistor.second_net, []).append((resistor.first_net, resistor))
    for neighbors in edges.values():
        neighbors.sort(key=lambda item: (item[0], item[1].reference))

    def walk(
        net: str, seen: frozenset[str], refs: tuple[str, ...], total: Decimal
    ) -> Iterator[ResistiveChain]:
        if len(refs) >= max_parts:
            return
        for neighbor, resistor in edges.get(net, ()):
            resistance = total + Decimal(str(resistor.resistance_ohms))
            if neighbor in seen or resistance > limit:
                continue
            next_refs = (*refs, resistor.reference)
            if neighbor == second:
                yield ResistiveChain(next_refs, float(resistance))
            else:
                yield from walk(neighbor, seen | {neighbor}, next_refs, resistance)

    yield from walk(first, frozenset({first}), (), Decimal(0))
