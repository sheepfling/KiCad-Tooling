"""Review explicitly named passive returns open on every connector peer."""

from __future__ import annotations

from .connector_footprint_peer_open_outliers import is_named_passive_return
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import (
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_connector_footprint_all_open_candidate_evidence import (
    ConnectorFootprintAllOpenCandidate,
    ConnectorFootprintAllOpenEvidence,
)
from .design_lint_types import Candidate

RULE_ID = "connector.footprint_named_return_all_open"


def named_return_all_open_candidates(scan: ConnectorFootprintPeerPinScan) -> tuple[Candidate, ...]:
    """Review complete peer records without assuming returns must be bonded."""
    return tuple(
        ConnectorFootprintAllOpenCandidate.from_source_evidence(
            ConnectorFootprintAllOpenEvidence(
                scan=scan,
                item=item,
                kind="return" if item.common_anchor_pin_numbers else "return_unanchored",
            ),
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=(
                "An explicitly named passive return is unassigned on every comparable connector "
                "peer. Review the approved pinout and isolation boundaries. The contacts may "
                "be intentionally unused or isolated, and similarity does not establish a bond."
            ),
        )
        for item in scan.named_all_open
        if item.common_anchor_pin_numbers
        and item.pin_electrical_type.strip().casefold() == "passive"
        and not pin_function_is_generic(item.pin_function)
        and is_return_function(item.pin_function)
        and not is_named_supply_function(item.pin_function)
    )


def unanchored_named_return_all_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Review all-open returns when no separate common anchor exists."""
    return tuple(
        ConnectorFootprintAllOpenCandidate.from_source_evidence(
            ConnectorFootprintAllOpenEvidence(scan=scan, item=item, kind="return_unanchored"),
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=(
                "An explicitly named passive return is open on every comparable connector peer "
                "without a separate common-net anchor. Review the approved pinout and isolation "
                "boundaries. Similarity does not establish a required bond."
            ),
        )
        for item in scan.named_all_open
        if not item.common_anchor_pin_numbers
        and is_named_passive_return(item.pin_function, item.pin_electrical_type.strip().casefold())
    )
