"""Review unanchored split assignments for named passive connector contacts."""

from __future__ import annotations

from typing import Literal

from .connector_footprint_named_passive_divergence import named_passive_divergence_records
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .design_lint_connector_footprint_named_divergence_evidence import (
    connector_footprint_named_divergence_candidate,
)
from .design_lint_types import Candidate

RULE_ID: Literal["connector.footprint_named_passive_assignment_divergence_unanchored"] = (
    "connector.footprint_named_passive_assignment_divergence_unanchored"
)


def evaluate_unanchored_named_passive_assignment_divergence(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Return review prompts for exact passive splits without a common peer pin."""
    return tuple(
        connector_footprint_named_divergence_candidate(
            item,
            RULE_ID,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=(
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This explicitly named "
                "passive contact has different exact net assignments across the peer group, and "
                "no assigned pin provides a common-net anchor. Review the approved connector "
                "pinout and intended domain separation; similarity does not prove the assignments "
                "are wrong or that the nets should be joined."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in named_passive_divergence_records(scan)
        if not item.common_anchor_pin_numbers
    )
