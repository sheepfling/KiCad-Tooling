"""Review named signal contacts open across unanchored connector aliases."""

from __future__ import annotations

from .connector_footprint_named_signal_all_open import named_signal_all_open_peer_records
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .design_lint_connector_footprint_all_open_candidate_evidence import (
    ConnectorFootprintAllOpenCandidate,
    ConnectorFootprintAllOpenEvidence,
)
from .design_lint_types import Candidate

RULE_ID = "connector.footprint_named_signal_all_open_unanchored"


def unanchored_named_signal_all_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Review supported named signal pins open on every peer with no shared anchor."""
    return tuple(
        ConnectorFootprintAllOpenCandidate.from_source_evidence(
            ConnectorFootprintAllOpenEvidence(scan=scan, item=item, kind="signal_unanchored"),
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number} ({item.pin_function})",
            message=(
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This explicitly named "
                "signal contact is unassigned on every compared peer, and no other pin has one "
                "common assigned net. Review the approved pinout and intended port use; the "
                "signal may be intentionally unused or isolated, and similarity does not prove "
                "that it must connect."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in named_signal_all_open_peer_records(scan)
        if not item.common_anchor_pin_numbers
    )
