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
