"""Compare authored pin functions with unambiguous native symbol metadata."""

from collections.abc import Mapping

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import ambiguous_native_pin_spellings


def pin_function_issues(observed: NetlistContract, expected: Mapping[str, str]) -> tuple[str, ...]:
    """Require exact native function strings for the reviewed rule pins."""
    if not expected:
        return ()
    functions = casefolded_unique_index(observed.pin_functions)
    ambiguous = ambiguous_native_pin_spellings(observed)
    return tuple(
        f"{pin} expected function {function!r}, observed {functions.get(pin.casefold())!r}"
        for pin, function in sorted(expected.items())
        if pin.casefold() in ambiguous or functions.get(pin.casefold()) != function
    )


def pin_electrical_type_issues(
    observed: NetlistContract, expected: Mapping[str, str]
) -> tuple[str, ...]:
    """Compare native electrical types without accepting missing or conflicting metadata."""
    if not expected:
        return ()
    types = casefolded_unique_index(observed.pin_electrical_types)
    ambiguous = ambiguous_native_pin_spellings(observed)
    return tuple(
        f"{pin} expected electrical type {kind!r}, observed {types.get(pin.casefold())!r}"
        for pin, kind in sorted(expected.items())
        if pin.casefold() in ambiguous
        or types.get(pin.casefold(), "").strip().casefold() != kind.strip().casefold()
    )


def component_symbol_issues(
    observed: NetlistContract, expected: Mapping[str, str]
) -> tuple[str, ...]:
    """Compare exact native library symbol identities for reviewed components."""
    if not expected:
        return ()
    symbols = casefolded_unique_index(observed.component_symbols)
    return tuple(
        f"{ref} expected symbol {symbol!r}, observed {symbols.get(ref.casefold())!r}"
        for ref, symbol in sorted(expected.items())
        if symbols.get(ref.casefold()) != symbol
    )


def component_footprint_issues(
    observed: NetlistContract, expected: Mapping[str, str]
) -> tuple[str, ...]:
    """Compare exact native footprint IDs for reviewed components."""
    if not expected:
        return ()
    components = casefolded_unique_index(observed.components)
    return tuple(
        f"{ref} expected footprint {footprint!r}, observed "
        f"{component.footprint if component else None!r}"
        for ref, footprint in sorted(expected.items())
        if (component := components.get(ref.casefold())) is None or component.footprint != footprint
    )


def component_part_id_issues(
    observed: NetlistContract, expected: Mapping[str, str]
) -> tuple[str, ...]:
    """Compare exact native PART_ID fields for reviewed components."""
    if not expected:
        return ()
    components = casefolded_unique_index(observed.components)
    return tuple(
        f"{ref} expected part ID {part_id!r}, observed {component.part_id if component else None!r}"
        for ref, part_id in sorted(expected.items())
        if (component := components.get(ref.casefold())) is None or component.part_id != part_id
    )
