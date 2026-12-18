"""Reconcile reviewed connector contact dispositions with electrical requirements."""

from typing import TYPE_CHECKING

from .connector_coverage_models import ConnectorInterfaceReview
from .connector_power_peer_relationships import (
    alternative_power_peer_relationships,
    mandatory_power_peer_relationships,
)
from .electrical_contract_consistency import validate_exact_assignment_consistency
from .pin_connectivity_models import PinRelationshipRule

if TYPE_CHECKING:
    from .electrical_analysis_contract_models import ElectricalAnalysisContract


def connector_contact_relationships(
    reviews: tuple[ConnectorInterfaceReview, ...],
) -> tuple[PinRelationshipRule, ...]:
    """Translate explicit connector contact policies into pin constraints."""
    rules: list[PinRelationshipRule] = []
    for review in reviews:
        if review.disposition != "interface":
            continue
        open_pins = {pin.casefold() for pin in review.unconnected_pin_reasons}
        if open_pins:
            rules.append(
                PinRelationshipRule(
                    id=f"connector-{review.reference}-open",
                    basis=review.basis,
                    topology="unconnected",
                    pins=tuple(
                        f"{review.reference}.{pin}"
                        for pin in sorted(review.unconnected_pin_reasons)
                    ),
                )
            )
        connected = tuple(
            f"{review.reference}.{pin}"
            for pin in sorted(review.pin_map.values())
            if pin.casefold() not in open_pins
        )
        if review.require_connected_mapped_contacts and connected:
            rules.append(
                PinRelationshipRule(
                    id=f"connector-{review.reference}-connected",
                    basis=review.basis,
                    topology="assigned",
                    pins=connected,
                )
            )
    return tuple(rules) + mandatory_power_peer_relationships(reviews)


def validate_connector_electrical_connectivity(
    contract: "ElectricalAnalysisContract", reviews: tuple[ConnectorInterfaceReview, ...]
) -> None:
    """Reject contradictions before executing checks against native source."""
    rules = connector_contact_relationships(reviews)
    alternatives = alternative_power_peer_relationships(reviews)
    if not rules and not alternatives:
        return
    validate_exact_assignment_consistency(
        contract.grounding,
        contract.power_connectivity,
        contract.component_voltage_ratings,
        contract.component_power_ratings,
        contract.connector_contact_ratings,
        contract.mosfet_stress,
        contract.i2c_pullups,
        contract.control_inputs,
        contract.additional_pin_assignments(),
        contract.pin_connectivity,
        rules,
        alternatives,
    )
