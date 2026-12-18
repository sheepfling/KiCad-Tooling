"""Reconcile power paths and connector policies without an electrical sidecar."""

from .authored_pin_net_assignment import AuthoredPinNetAssignment
from .connector_coverage_models import ConnectorInterfaceReview
from .connector_electrical_connectivity import connector_contact_relationships
from .connector_power_peer_relationships import alternative_power_peer_relationships
from .electrical_combined_pin_closure import validate_combined_pin_closure
from .power_connector_signatures import validate_power_path_connector_signatures
from .power_path_models import PowerPathMap


def power_path_assignments(mapping: PowerPathMap) -> tuple[AuthoredPinNetAssignment, ...]:
    """Collect exact source, load and element assignments from the path map."""
    assignments: list[AuthoredPinNetAssignment] = []
    for path in mapping.paths:
        for pin, net in (
            (path.start.pin, path.start.net),
            (path.end.pin, path.end.net),
            *((element.side_a_pin, element.side_a_net) for element in path.elements),
            *((element.side_b_pin, element.side_b_net) for element in path.elements),
        ):
            assignments.append(AuthoredPinNetAssignment(pin, net, f"power path {path.id!r}"))
    return tuple(assignments)


def validate_power_path_connector_consistency(
    mapping: PowerPathMap | None, reviews: tuple[ConnectorInterfaceReview, ...]
) -> None:
    """Reject path assignments that cannot satisfy reviewed connector policies."""
    if mapping is None or not reviews:
        return
    validate_power_path_connector_signatures(mapping, reviews)
    assignments = {item.pin: item.net for item in power_path_assignments(mapping)}
    validate_combined_pin_closure(
        None,
        (assignments,),
        extra_rules=connector_contact_relationships(reviews),
        alternative_rules=alternative_power_peer_relationships(reviews),
    )
