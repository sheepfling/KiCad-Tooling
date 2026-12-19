"""Find incomplete native resistor evidence that could conceal a bounded bridge."""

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
from .resistor_paths import RESISTOR_REFERENCE_PATTERN, resistance_decimal_ohms
from .resistor_search_limits import ResistorSearchBudget


def incomplete_resistor_bridges(
    observed: NetlistContract,
    nets: tuple[str, str],
    max_parts: int,
    max_ohms: float | None,
    excluded_references: frozenset[str],
    *,
    budget: ResistorSearchBudget | None = None,
) -> tuple[str, ...]:
    """Identify incomplete resistors on a possible bounded route between the nets.

    A missing terminal can reach the destination only when the other terminal
    is source-bound to the current route. Entirely unassigned parts provide no
    evidence of a bridge. Known resistance still constrains the route.
    """
    assignments = netlist_pin_net_assignments(observed)
    reliable = reliable_native_pin_assignments(observed)
    open_pins = native_open_pins(observed)
    assigned_numbers = assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    components = casefolded_unique_index(observed.components)
    excluded = {ref.casefold() for ref in (*observed.dnp_components, *excluded_references)}
    ceiling = None if max_ohms is None else Fraction(str(max_ohms))
    edges: list[tuple[str, tuple[str, ...], tuple[str, ...], Fraction | None, bool]] = []
    for ref in sorted(set(observed.components) | set(observed.component_symbols)):
        key = ref.casefold()
        if key in excluded:
            continue
        symbol = symbols.get(key)
        if symbol != "Device:R" and (
            symbol is not None
            or not (
                RESISTOR_REFERENCE_PATTERN.fullmatch(ref)
                or any(
                    name.casefold() == key and value == "Device:R"
                    for name, value in observed.component_symbols.items()
                )
            )
        ):
            continue
        first = assignments.get(f"{ref}.1".casefold(), ())
        second = assignments.get(f"{ref}.2".casefold(), ())
        inventory = inventories.get(key)
        complete = (
            key in components
            and symbol == "Device:R"
            and inventory is not None
            and len(inventory) == 2
            and set(inventory) == {"1", "2"}
            and assigned_numbers.get(key, frozenset()) == {"1", "2"}
            and len(first) == len(second) == 1
            and reliable.get(f"{ref}.1".casefold()) == first[0]
            and reliable.get(f"{ref}.2".casefold()) == second[0]
            and f"{ref}.1".casefold() not in open_pins
            and f"{ref}.2".casefold() not in open_pins
        )
        component = components.get(key)
        value = resistance_decimal_ohms(component.value) if component is not None else None
        resistance = None if value is None else Fraction(value)
        if ceiling is not None and resistance is not None and resistance > ceiling:
            continue
        if first or second:
            edges.append((ref, first, second, resistance, complete))

    uncertain: set[str] = set()

    def walk(
        net: str, target: str, used: frozenset[str], total: Fraction, incomplete: frozenset[str]
    ) -> None:
        if len(used) >= max_parts:
            return
        for ref, first, second, resistance, complete in edges:
            if budget is not None:
                budget.consume()
            if ref in used:
                continue
            for start, end in ((first, second), (second, first)):
                if net not in start:
                    continue
                subtotal = total + (resistance or Fraction(0))
                if ceiling is not None and subtotal > ceiling:
                    continue
                pending = incomplete if complete else incomplete | {ref}
                # An open terminal could reach the target, but cannot prove it.
                for neighbor in end or (target,):
                    if neighbor == target:
                        uncertain.update(pending)
                    elif neighbor != net:
                        walk(neighbor, target, used | {ref}, subtotal, pending)

    for start, target in (nets, tuple(reversed(nets))):
        walk(start, target, frozenset(), Fraction(0), frozenset())
    return tuple(sorted(uncertain, key=lambda ref: (ref.casefold(), ref)))
