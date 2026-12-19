"""Find bounded fitted resistor chains with explicit unknown values."""

from dataclasses import dataclass
from fractions import Fraction

from .casefold_mapping_lookup import casefolded_unique_index
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    assigned_pin_numbers_by_reference,
    native_open_pins,
    netlist_pin_net_assignments,
    netlist_pin_net_index,
)
from .resistor_paths import resistance_decimal_ohms
from .resistor_search_limits import ResistorSearchBudget


@dataclass(frozen=True, slots=True)
class ResistorChainPath:
    references: tuple[str, ...]
    resistance: Fraction | None


def resistor_chain_paths(
    observed: NetlistContract,
    nets: tuple[str, str],
    max_parts: int,
    max_ohms: float | None,
    *,
    excluded_references: frozenset[str] = frozenset(),
    budget: ResistorSearchBudget | None = None,
) -> tuple[ResistorChainPath, ...]:
    """Return bounded paths using exact decimal values and explicit unknowns."""
    assignments = netlist_pin_net_assignments(observed)
    reliable = reliable_native_pin_assignments(observed)
    open_pins = native_open_pins(observed)
    assigned_numbers = assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
    excluded = {ref.casefold() for ref in (*observed.dnp_components, *excluded_references)}
    ceiling = None if max_ohms is None else Fraction(str(max_ohms))
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    components = casefolded_unique_index(observed.components)
    edges: dict[str, list[tuple[str, str, Fraction | None]]] = {}
    for reference, component in observed.components.items():
        if (
            reference.casefold() in excluded
            or f"{reference}.1".casefold() in open_pins
            or f"{reference}.2".casefold() in open_pins
            or reference.casefold() not in components
            or symbols.get(reference.casefold()) != "Device:R"
            or len(inventories.get(reference.casefold(), ())) != 2
            or set(inventories.get(reference.casefold(), ())) != {"1", "2"}
            or assigned_numbers.get(reference.casefold(), frozenset()) != {"1", "2"}
        ):
            continue
        first = assignments.get(f"{reference}.1".casefold(), ())
        second = assignments.get(f"{reference}.2".casefold(), ())
        if (
            len(first) != 1
            or len(second) != 1
            or first == second
            or reliable.get(f"{reference}.1".casefold()) != first[0]
            or reliable.get(f"{reference}.2".casefold()) != second[0]
        ):
            continue
        value = resistance_decimal_ohms(component.value)
        resistance = None if value is None else Fraction(value)
        if ceiling is not None and resistance is not None and resistance > ceiling:
            continue
        edges.setdefault(first[0], []).append((second[0], reference, resistance))
        edges.setdefault(second[0], []).append((first[0], reference, resistance))

    found: list[ResistorChainPath] = []

    def walk(
        net: str, seen: frozenset[str], refs: tuple[str, ...], total: Fraction, unknown: bool
    ) -> None:
        if len(refs) >= max_parts:
            return
        for neighbor, reference, resistance in sorted(
            edges.get(net, ()), key=lambda edge: (edge[0], edge[1])
        ):
            if budget is not None:
                budget.consume()
            subtotal = total + (resistance or Fraction(0))
            if neighbor in seen or (ceiling is not None and subtotal > ceiling):
                continue
            next_refs = (*refs, reference)
            next_unknown = unknown or resistance is None
            if neighbor == nets[1]:
                found.append(ResistorChainPath(next_refs, None if next_unknown else subtotal))
            else:
                walk(neighbor, seen | {neighbor}, next_refs, subtotal, next_unknown)

    walk(nets[0], frozenset({nets[0]}), (), Fraction(0), False)
    return tuple(sorted(found, key=lambda path: path.references))
