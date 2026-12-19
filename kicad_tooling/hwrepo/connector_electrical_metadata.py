"""Reconcile project connector reviews with an electrical analysis contract."""

from typing import TYPE_CHECKING

from .connector_coverage_models import ConnectorInterfaceReview
from .connector_electrical_connectivity import validate_connector_electrical_connectivity
from .connector_power_peer_dispositions import validate_power_peer_dispositions
from .connector_power_peer_scope import validate_power_peer_scope
from .electrical_rating_metadata_consistency import validate_rating_metadata_consistency
from .pcb_return_connector_identity import validate_return_connector_identities
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pcb_test_access_models import TestAccessAnalysis
from .power_connectivity_models import PowerConnectivityAnalysis
from .power_connector_identity import validate_power_connector_identities
from .test_access_identity import validate_access_external_identities

if TYPE_CHECKING:
    from .electrical_analysis_contract_models import ElectricalAnalysisContract


def validate_connector_electrical_metadata(
    contract: "ElectricalAnalysisContract", reviews: tuple[ConnectorInterfaceReview, ...]
) -> None:
    """Check shared metadata without requiring unrelated analysis lanes to be active."""
    from .component_rating_models import (
        ComponentPowerRatingAnalysis,
        ComponentVoltageRatingAnalysis,
    )
    from .connector_contact_rating_models import ConnectorContactRatingAnalysis
    from .mosfet_stress_models import MosfetStressAnalysis
    from .pin_connectivity_models import PinConnectivityAnalysis

    if isinstance(contract.pcb_return_paths, PcbReturnPathsAnalysis):
        validate_return_connector_identities(contract.pcb_return_paths, reviews)
    if isinstance(contract.test_access, TestAccessAnalysis):
        validate_access_external_identities(
            contract.test_access.decisions,
            {
                review.reference.casefold(): (review.expected_symbol, review.expected_footprint)
                for review in reviews
            },
            owner="connector review",
        )
    if isinstance(contract.power_connectivity, PowerConnectivityAnalysis):
        validate_power_connector_identities(contract.power_connectivity, reviews)
    validate_power_peer_scope(reviews)
    validate_power_peer_dispositions(reviews)
    validate_connector_electrical_connectivity(contract, reviews)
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
    )
