"""Review generic connector-alias contacts open without a shared anchor."""

from __future__ import annotations

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import pin_function_is_generic
from .design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintPeerPinCandidate,
)
from .design_lint_types import Candidate


def unanchored_footprint_peer_pin_all_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Create opt-in prompts for generic pins open on every metadata peer."""
    return tuple(
        ConnectorFootprintPeerPinCandidate.from_scan(
            scan,
            item,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number}",
            message=(
                "Fitted connector instances with distinct native symbols share the same value, "
                "footprint, complete pin inventory, and matching pin-function and electrical-type "
                "metadata. This generic contact is unassigned on every compared peer, and the "
                "comparison has no common assigned pin anchor. Review the approved pinout for an "
                "intentionally unused contact or a missing connection; these similarity clues do "
                "not establish that the contact must connect or that the peers share an electrical "
                "role."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in scan.unanchored_all_open
        if (
            not item.common_anchor_pin_numbers
            and len(item.assignments) >= 2
            and not any(item.assignments.values())
            and pin_function_is_generic(item.pin_function)
        )
    )
