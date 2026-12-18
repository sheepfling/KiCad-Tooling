"""Preserve reviewed comparison scope when native connector evidence is unavailable."""

from typing import Literal

from .connector_coverage_models import ConnectorCoverageEntry, ConnectorInterfaceReview
from .connector_power_role_connectivity import common_power_policy


def unavailable_connector_entry(
    reference: str,
    review: ConnectorInterfaceReview | None,
    status: Literal["STALE", "INCOMPLETE"],
    issue: str,
) -> ConnectorCoverageEntry:
    """Retain project policy so incomplete members invalidate their groups."""
    if review is None:
        return ConnectorCoverageEntry(reference=reference, status=status, issues=(issue,))
    return ConnectorCoverageEntry(
        reference=reference,
        status=status,
        interface_id=review.interface_id,
        basis=review.basis,
        peer_assignment_group=review.peer_assignment_group,
        peer_assignment_basis=review.peer_assignment_basis,
        return_comparison_group=review.return_comparison_group,
        return_comparison_basis=review.return_comparison_basis,
        supply_comparison_group=review.supply_comparison_group,
        supply_comparison_basis=review.supply_comparison_basis,
        **common_power_policy(review),
        required_power_peer_components=review.required_power_peer_components,
        required_power_peer_pins=review.required_power_peer_pins,
        require_all_power_peer_pins=review.require_all_power_peer_pins,
        issues=(issue,),
    )
