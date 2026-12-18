"""Check opt-in connector supply and return assignments against native evidence."""

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage_models import ConnectorMappedPinEvidence
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import connected_pin_net_index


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
    dnp = {reference.casefold() for reference in observed.dnp_components}
    components = casefolded_unique_index(observed.components)
    issues: list[str] = []
    for pin in pins:
        if pin.role not in {"supply", "return"}:
            continue
        reference = pin.component_pin.rpartition(".")[0].casefold()
        nets = assignments.get(pin.component_pin.casefold(), frozenset())
        peers = (
            other
            for other, other_nets in assignments.items()
            if len(nets) == 1
            and other_nets == nets
            and other.rpartition(".")[0] != reference
            and other.rpartition(".")[0] in components
            and other.rpartition(".")[0] not in dnp
            and not other.startswith("#")
        )
        if not any(peers):
            issues.append(
                f"{pin.component_pin} mapped {pin.role} has no unique fitted external "
                "component peer on its native net"
            )
    return tuple(issues)
