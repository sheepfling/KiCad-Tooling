"""Find potential fuse bypass chains with unparseable resistor values."""

from fractions import Fraction

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments
from .resistor_paths import resistance_decimal_ohms


def unknown_resistive_bypass_paths(
    observed: NetlistContract, nets: tuple[str, str], max_parts: int, max_ohms: float
) -> tuple[tuple[str, ...], ...]:
    """Return bounded simple paths whose unknown values prevent a decision."""
    assignments = netlist_pin_net_assignments(observed)
    dnp = {ref.casefold() for ref in observed.dnp_components}
    ceiling = Fraction(str(max_ohms))
    edges: dict[str, list[tuple[str, str, Fraction | None]]] = {}
    for reference, component in observed.components.items():
        if (
            reference.casefold() in dnp
            or observed.component_symbols.get(reference) != "Device:R"
            or set(observed.component_pin_numbers.get(reference, ())) != {"1", "2"}
        ):
            continue
        first = assignments.get(f"{reference}.1".casefold(), ())
        second = assignments.get(f"{reference}.2".casefold(), ())
        if len(first) != 1 or len(second) != 1 or first == second:
            continue
        value = resistance_decimal_ohms(component.value)
        resistance = None if value is None else Fraction(value)
        if resistance is not None and resistance > ceiling:
            continue
        edges.setdefault(first[0], []).append((second[0], reference, resistance))
        edges.setdefault(second[0], []).append((first[0], reference, resistance))

    found: set[tuple[str, ...]] = set()

    def walk(
        net: str, seen: frozenset[str], refs: tuple[str, ...], total: Fraction, unknown: bool
    ) -> None:
        if len(refs) >= max_parts:
            return
        for neighbor, reference, resistance in sorted(
            edges.get(net, ()), key=lambda edge: (edge[0], edge[1])
        ):
            subtotal = total + (resistance or Fraction(0))
            if neighbor in seen or subtotal > ceiling:
                continue
            next_refs = (*refs, reference)
            next_unknown = unknown or resistance is None
            if neighbor == nets[1]:
                if next_unknown:
                    found.add(next_refs)
            else:
                walk(neighbor, seen | {neighbor}, next_refs, subtotal, next_unknown)

    walk(nets[0], frozenset({nets[0]}), (), Fraction(0), False)
    return tuple(sorted(found))
