"""Reconcile mapped power paths with independently authored electrical contracts."""

from typing import TYPE_CHECKING

from .authored_pin_net_assignment import AuthoredPinNetAssignment
from .connector_coverage_models import ConnectorInterfaceReview
from .connector_electrical_connectivity import connector_contact_relationships
from .connector_power_peer_relationships import alternative_power_peer_relationships
from .electrical_contract_consistency import validate_exact_assignment_consistency
from .power_path_models import PowerPathMap

if TYPE_CHECKING:
    from .electrical_analysis_contract_models import ElectricalAnalysisContract


def validate_power_path_electrical_consistency(
    mapping: PowerPathMap | None,
    contract: "ElectricalAnalysisContract",
    reviews: tuple[ConnectorInterfaceReview, ...] = (),
) -> None:
    """Check path assignments against all authored electrical relationships."""
    if mapping is None:
        return
    assignments: list[AuthoredPinNetAssignment] = []
    for path in mapping.paths:
        for pin, net in (
            (path.start.pin, path.start.net),
            (path.end.pin, path.end.net),
            *((element.side_a_pin, element.side_a_net) for element in path.elements),
            *((element.side_b_pin, element.side_b_net) for element in path.elements),
        ):
            assignments.append(AuthoredPinNetAssignment(pin, net, f"power path {path.id!r}"))
    validate_exact_assignment_consistency(
        contract.grounding,
        contract.power_connectivity,
        contract.component_voltage_ratings,
        contract.component_power_ratings,
        contract.connector_contact_ratings,
        contract.mosfet_stress,
        contract.i2c_pullups,
        contract.control_inputs,
        contract.additional_pin_assignments() + tuple(assignments),
        contract.pin_connectivity,
        connector_contact_relationships(reviews),
        alternative_power_peer_relationships(reviews),
    )
