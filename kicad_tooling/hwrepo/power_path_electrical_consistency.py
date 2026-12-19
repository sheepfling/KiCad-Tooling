"""Reconcile mapped power paths with independently authored electrical contracts."""

from typing import TYPE_CHECKING

from .connector_coverage_models import ConnectorInterfaceReview
from .connector_electrical_connectivity import connector_contact_relationships
from .connector_power_peer_relationships import alternative_power_peer_relationships
from .electrical_contract_consistency import validate_exact_assignment_consistency
from .electrical_rating_metadata_consistency import validate_rating_metadata_consistency
from .pcb_test_access_models import TestAccessAnalysis
from .power_connectivity_models import PowerConnectivityAnalysis
from .power_path_connector_consistency import power_path_assignments
from .power_path_models import PowerPathMap
from .power_path_rail_identity import validate_power_path_rail_identities
from .test_access_identity import validate_access_external_identities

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
    if isinstance(contract.test_access, TestAccessAnalysis):
        identities = {
            component.reference.casefold(): (component.symbol, component.footprint)
            for path in mapping.paths
            for component in (path.start, *path.elements, path.end)
        }
        validate_access_external_identities(
            contract.test_access.decisions, identities, owner="power path"
        )
    from .component_rating_models import (
        ComponentPowerRatingAnalysis,
        ComponentVoltageRatingAnalysis,
    )
    from .connector_contact_rating_models import ConnectorContactRatingAnalysis
    from .mosfet_stress_models import MosfetStressAnalysis
    from .pin_connectivity_models import PinConnectivityAnalysis

    validate_rating_metadata_consistency(
        contract.component_voltage_ratings
        if isinstance(contract.component_voltage_ratings, ComponentVoltageRatingAnalysis)
        else None,
        contract.component_power_ratings
        if isinstance(contract.component_power_ratings, ComponentPowerRatingAnalysis)
        else None,
        contract.pin_connectivity
        if isinstance(contract.pin_connectivity, PinConnectivityAnalysis)
        else None,
        contract.mosfet_stress
        if isinstance(contract.mosfet_stress, MosfetStressAnalysis)
        else None,
        contract.connector_contact_ratings
        if isinstance(contract.connector_contact_ratings, ConnectorContactRatingAnalysis)
        else None,
        reviews,
        contract.power_connectivity
        if isinstance(contract.power_connectivity, PowerConnectivityAnalysis)
        else None,
        mapping,
    )
    if isinstance(contract.power_connectivity, PowerConnectivityAnalysis):
        validate_power_path_rail_identities(mapping, contract.power_connectivity)
    validate_exact_assignment_consistency(
        contract.grounding,
        contract.power_connectivity,
        contract.component_voltage_ratings,
        contract.component_power_ratings,
        contract.connector_contact_ratings,
        contract.mosfet_stress,
        contract.i2c_pullups,
        contract.control_inputs,
        contract.additional_pin_assignments() + power_path_assignments(mapping),
        contract.pin_connectivity,
        connector_contact_relationships(reviews),
        alternative_power_peer_relationships(reviews),
    )
