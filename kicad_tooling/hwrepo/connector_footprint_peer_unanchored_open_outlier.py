"""Identify conservative unanchored open-contact clues across connector aliases."""

from __future__ import annotations

from .connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinOpenOutlier,
    ConnectorFootprintPeerPinScan,
)
from .connector_identity import pin_function_is_generic
from .design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintPeerPinCandidate,
)
from .design_lint_types import Candidate


def unanchored_footprint_peer_pin_open_outlier_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Prompt on generic peer opens without treating similarity as a requirement."""
    return tuple(
        ConnectorFootprintPeerPinCandidate.from_scan(
            scan,
            item,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number}",
            message=(
                "Fitted connector instances with distinct native symbols share the same value, "
                "footprint, complete pin inventory, and matching pin-function and electrical-type "
                "metadata. This generic contact is assigned to one exact net on some peers and "
                "unassigned on others, with no common assigned contact to anchor the comparison. "
                "Review whether the open contact is intentional or should follow the approved "
                "pinout; similarity does not establish a connection requirement."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in scan.unanchored_open_outliers
        if pin_function_is_generic(item.pin_function)
        if _is_single_net_partial_open(item)
    )


def _is_single_net_partial_open(item: ConnectorFootprintPeerPinOpenOutlier) -> bool:
    assignments = item.assignments
    if item.common_anchor_pin_numbers or len(assignments) < 2:
        return False
    expected_open_pins = tuple(pin for pin, nets in assignments.items() if not nets)
    assigned_nets = tuple(net for nets in assignments.values() for net in nets)
    return (
        item.open_pins == expected_open_pins
        and bool(expected_open_pins)
        and len(assigned_nets) >= 1
        and all(len(nets) <= 1 for nets in assignments.values())
        and len(set(assigned_nets)) == 1
    )
