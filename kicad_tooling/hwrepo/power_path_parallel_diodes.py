"""Review parallel diode branches across mapped series diodes."""

from .casefold_mapping_lookup import casefolded_unique_index
from .component_diode_symbols import diode_terminal_numbers
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pins,
    contradictory_native_pins,
    native_open_pins,
    netlist_pin_net_assignments,
)
from .power_path_models import PowerPathRequirement


def parallel_diode_issues(path: PowerPathRequirement, observed: NetlistContract) -> tuple[str, ...]:
    """Find fitted supported diode branches in the requested direction."""
    if not (path.review_parallel_diodes or path.review_reverse_diode_bypass):
        return ()
    excluded = {
        ref.casefold()
        for ref in (
            path.start.reference,
            path.end.reference,
            *(element.reference for element in path.elements),
            *path.forbidden_bypass_references,
            *observed.dnp_components,
        )
    }
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    components = casefolded_unique_index(observed.components)
    functions = casefolded_unique_index(observed.pin_functions)
    assignments = netlist_pin_net_assignments(observed)
    unusable = (
        native_open_pins(observed)
        | ambiguous_native_pins(observed)
        | contradictory_native_pins(observed)
    )
    issues: list[str] = []
    for element in path.elements:
        if element.entry_diode_role is None:
            continue
        expected = (
            (element.side_a_net, element.side_b_net)
            if element.entry_diode_role == "anode"
            else (element.side_b_net, element.side_a_net)
        )
        for ref, symbol in sorted(symbols.items()):
            if ref in excluded or ref not in components:
                continue
            numbers = inventories.get(ref)
            if numbers is None:
                continue
            roles = diode_terminal_numbers(ref, symbol, numbers, functions)
            if roles is None:
                continue
            pins = (f"{ref}.{roles.anode}", f"{ref}.{roles.cathode}")
            if any(pin.casefold() in unusable for pin in pins):
                continue
            nets = tuple(assignments.get(pin.casefold(), ()) for pin in pins)
            if path.review_reverse_diode_bypass and nets == ((expected[1],), (expected[0],)):
                issues.append(
                    f"{ref} opposes {element.reference} across {expected[0]} and {expected[1]}; "
                    "review possible reverse-blocking bypass"
                )
            if path.review_parallel_diodes and nets == ((expected[0],), (expected[1],)):
                issues.append(
                    f"{ref} parallels {element.reference} in the authored forward direction "
                    f"across {expected[0]} and {expected[1]}; review current sharing and intent"
                )
    return tuple(issues)
