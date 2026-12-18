"""Check opt-in connector supply and return assignments against native evidence."""

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage_models import ConnectorMappedPinEvidence
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import ambiguous_native_pin_spellings, connected_pin_net_index


def connector_power_role_issues(pins: tuple[ConnectorMappedPinEvidence, ...]) -> tuple[str, ...]:
    """Require one assigned net for each reviewed supply or return contact."""
    return tuple(
        f"{pin.component_pin} mapped {pin.role} requires one native net assignment; "
        f"observed {', '.join(pin.nets) or 'unassigned'}"
        for pin in pins
        if pin.role in {"supply", "return"} and len(pin.nets) != 1
    )


def connector_external_power_peer_issues(
    pins: tuple[ConnectorMappedPinEvidence, ...], observed: NetlistContract
) -> tuple[str, ...]:
    """Require a fitted non-connector-component peer on each mapped power net."""
    assignments = connected_pin_net_index(observed)
    ambiguous = ambiguous_native_pin_spellings(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    components = casefolded_unique_index(observed.components)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    fitted_peers: dict[str, set[str]] = {}
    for other, nets in assignments.items():
        reference, _, number = other.rpartition(".")
        inventory = inventories.get(reference, ())
        numbers = {pin.casefold() for pin in inventory}
        if (
            len(nets) == 1
            and other not in ambiguous
            and reference in components
            and len(numbers) == len(inventory)
            and number in numbers
            and reference not in dnp
            and not reference.startswith("#")
        ):
            fitted_peers.setdefault(next(iter(nets)), set()).add(reference)
    issues: list[str] = []
    for pin in pins:
        if pin.role not in {"supply", "return"}:
            continue
        reference = pin.component_pin.rpartition(".")[0].casefold()
        nets = assignments.get(pin.component_pin.casefold(), frozenset())
        peers: set[str] = (
            fitted_peers.get(next(iter(nets)), set())
            if len(nets) == 1 and pin.component_pin.casefold() not in ambiguous
            else set()
        )
        if not peers - {reference}:
            issues.append(
                f"{pin.component_pin} mapped {pin.role} has no unique fitted external "
                "component peer on its native net"
            )
    return tuple(issues)
