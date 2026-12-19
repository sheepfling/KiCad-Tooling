"""Check native evidence against a rated connector's declared inventory."""

from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import ambiguous_native_pin_spellings


def rating_inventory_issues(
    observed: NetlistContract, reference: str, numbers: set[str]
) -> tuple[str, ...]:
    """Reject extra native states or metadata and conflicting pin spellings."""
    ref = reference.casefold()
    pins = (
        *(
            f"{component}.{number}"
            for component, values in observed.component_pin_numbers.items()
            for number in values
        ),
        *observed.pin_functions,
        *observed.pin_electrical_types,
        *(pin for values in observed.nets.values() for pin in values),
        *(pin for values in observed.unconnected_nets.values() for pin in values),
    )
    found = {
        number
        for pin in pins
        if is_native_pin_reference(pin)
        for component, number in (native_pin_key(pin),)
        if component == ref
    }
    extra = sorted(found - numbers)
    ambiguous = sorted(
        pin for pin in ambiguous_native_pin_spellings(observed) if pin.rpartition(".")[0] == ref
    )
    issues: list[str] = []
    if extra:
        issues.append(f"native pin evidence exceeds the inventory: {', '.join(extra)}")
    if ambiguous:
        issues.append(f"native pin spellings conflict: {', '.join(ambiguous)}")
    return tuple(issues)
