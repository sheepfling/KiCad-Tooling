"""Review oppositely oriented polarized capacitors across the same native nets."""

from dataclasses import dataclass
from itertools import combinations

from .casefold_mapping_lookup import casefolded_unique_index
from .component_polarized_capacitor_symbols import polarized_capacitor_terminal_numbers
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class OpposedPolarizedCapacitors:
    references: tuple[str, str]
    symbols: tuple[str, str]
    positive_pins: tuple[str, str]
    negative_pins: tuple[str, str]
    nets: tuple[str, str]


def opposed_polarized_capacitors(
    observed: NetlistContract,
) -> tuple[OpposedPolarizedCapacitors, ...]:
    """Find fitted supported capacitors with opposite 1+/2- assignments."""
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    components = {ref.casefold() for ref in observed.components}
    dnp = {ref.casefold() for ref in observed.dnp_components}
    complete = {ref.casefold() for ref in observed.complete_symbol_inventories}
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    groups: dict[frozenset[str], list[tuple[str, str, str, str, str, str]]] = {}
    for ref, symbol in sorted(observed.component_symbols.items()):
        key = ref.casefold()
        if key not in components or key in dnp or key not in complete or symbols.get(key) != symbol:
            continue
        roles = polarized_capacitor_terminal_numbers(symbol, inventories.get(key, ()))
        if roles is None:
            continue
        positive, negative = f"{ref}.{roles.positive}", f"{ref}.{roles.negative}"
        a, b = assignments.get(positive.casefold()), assignments.get(negative.casefold())
        if a is None or b is None or a == b:
            continue
        groups.setdefault(frozenset((a, b)), []).append((ref, symbol, positive, negative, a, b))

    findings: list[OpposedPolarizedCapacitors] = []
    for group in groups.values():
        for first, second in combinations(group, 2):
            if first[4] == second[5] and first[5] == second[4]:
                findings.append(
                    OpposedPolarizedCapacitors(
                        (first[0], second[0]),
                        (first[1], second[1]),
                        (first[2], second[2]),
                        (first[3], second[3]),
                        (first[4], first[5]),
                    )
                )
    return tuple(findings)
