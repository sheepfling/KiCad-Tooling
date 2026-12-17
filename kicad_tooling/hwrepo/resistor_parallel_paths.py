"""Bound equivalent resistance of fitted direct two-terminal bridges."""

from fractions import Fraction

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    assigned_pin_numbers_by_reference,
    native_open_pins,
    netlist_pin_net_assignments,
    netlist_pin_net_index,
)
from .resistor_paths import RESISTOR_REFERENCE_PATTERN, resistance_decimal_ohms


def direct_parallel_resistance(
    observed: NetlistContract, nets: tuple[str, str], excluded: frozenset[str]
) -> tuple[Fraction | None, tuple[str, ...], tuple[str, ...]]:
    """Return exact equivalent, known references and uncertain direct bridges.

    Uncertain branches cannot establish a passing equivalent. Open pins are
    excluded from conduction and DNP parts are ignored.
    """
    assignments = netlist_pin_net_assignments(observed)
    assigned_numbers = assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
    open_pins = native_open_pins(observed)
    symbols = casefolded_unique_index(observed.component_symbols)
    inventory = casefolded_unique_index(observed.component_pin_numbers)
    components = casefolded_unique_index(observed.components)
    skip = {ref.casefold() for ref in (*excluded, *observed.dnp_components)}
    known: list[tuple[str, Fraction]] = []
    uncertain: set[str] = set()
    candidates = set(observed.components) | set(observed.component_symbols)
    for ref in sorted(candidates):
        key = ref.casefold()
        if key in skip:
            continue
        symbol = symbols.get(key)
        if symbol != "Device:R":
            ambiguous_symbol = symbol is None and (
                RESISTOR_REFERENCE_PATTERN.fullmatch(ref) is not None
                or any(
                    name.casefold() == key and value == "Device:R"
                    for name, value in observed.component_symbols.items()
                )
            )
            if ambiguous_symbol:
                first = assignments.get(f"{key}.1", ())
                second = assignments.get(f"{key}.2", ())
                if (
                    len(first) == len(second) == 1
                    and {first[0], second[0]} == set(nets)
                ) or (
                    (len(first) != 1 or len(second) != 1)
                    and (set(first) | set(second)).intersection(nets)
                ):
                    uncertain.add(ref)
            continue
        pins = (f"{key}.1", f"{key}.2")
        first, second = (assignments.get(pin, ()) for pin in pins)
        if any(pin in open_pins for pin in pins):
            # An explicitly open pin cannot conduct. Contradictory native
            # assignments cannot establish an open circuit either.
            if any(pin in open_pins and assignments.get(pin) for pin in pins) and (
                set(first) | set(second)
            ).intersection(nets):
                uncertain.add(ref)
            continue
        numbers = inventory.get(key)
        part = components.get(key)
        value = resistance_decimal_ohms(part.value) if part is not None else None
        if len(first) == len(second) == 1:
            if {first[0], second[0]} != set(nets):
                continue
        elif not (set(first) | set(second)).intersection(nets):
            continue
        else:
            uncertain.add(ref)
            continue
        if (
            key not in components
            or numbers is None
            or len(numbers) != 2
            or set(numbers) != {"1", "2"}
            or assigned_numbers.get(key, frozenset()) != {"1", "2"}
            or value is None
        ):
            uncertain.add(ref)
        else:
            known.append((ref, Fraction(value)))
    known.sort()
    if not known:
        return None, (), tuple(sorted(uncertain))
    equivalent = (
        Fraction(0)
        if any(value == 0 for _, value in known)
        else 1 / sum((1 / value for _, value in known), start=Fraction(0))
    )
    return equivalent, tuple(ref for ref, _ in known), tuple(sorted(uncertain))
