"""Check native evidence against a rated connector's declared inventory."""

from .connector_footprint_peer_groups import observed_connector_pin_numbers
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import ambiguous_native_pin_spellings


def rating_inventory_issues(
    observed: NetlistContract, reference: str, numbers: set[str]
) -> tuple[str, ...]:
    """Reject extra native states or metadata and conflicting pin spellings."""
    ref = reference.casefold()
    found = observed_connector_pin_numbers(observed).get(ref, set())
    extra = sorted(found - {number.casefold() for number in numbers})
    ambiguous = sorted(
        pin for pin in ambiguous_native_pin_spellings(observed) if pin.rpartition(".")[0] == ref
    )
    issues: list[str] = []
    if extra:
        issues.append(f"native pin evidence exceeds the inventory: {', '.join(extra)}")
    if ambiguous:
        issues.append(f"native pin spellings conflict: {', '.join(ambiguous)}")
    return tuple(issues)
