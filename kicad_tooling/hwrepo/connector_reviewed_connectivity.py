"""Check opt-in assignment coverage for reviewed connector contacts."""

from .connector_coverage_models import ConnectorMappedPinEvidence
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments


def reviewed_contact_assignment_issues(
    pins: tuple[ConnectorMappedPinEvidence, ...],
    observed: NetlistContract,
    reference: str,
) -> tuple[str, ...]:
    """Require one native net unless the project explicitly reviewed an open contact."""
    if reference.casefold() in {ref.casefold() for ref in observed.dnp_components}:
        return (f"{reference} mapped contact assignment requires a fitted connector",)
    issues: list[str] = []
    occurrences = netlist_pin_net_assignments(observed)
    for pin in pins:
        native = occurrences.get(pin.component_pin.casefold(), ())
        if (
            pin.electrical_type is not None
            and pin.electrical_type.casefold() == "no_connect"
            and not pin.unconnected_reason
        ):
            issues.append(
                f"{pin.component_pin} mapped contact has native no-connect electrical type"
            )
            continue
        if len(native) > 1:
            issues.append(f"{pin.component_pin} has multiple native net occurrences")
            continue
        if pin.unconnected_reason:
            if pin.nets:
                issues.append(
                    f"{pin.component_pin} reviewed open contact has native net assignments"
                )
        elif len(pin.nets) != 1:
            issues.append(
                f"{pin.component_pin} mapped {pin.role or 'unclassified'} requires one native net "
                f"or a reviewed open disposition; observed {', '.join(pin.nets) or 'unassigned'}"
            )
    return tuple(issues)
