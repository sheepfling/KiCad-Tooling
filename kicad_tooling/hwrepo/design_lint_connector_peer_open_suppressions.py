"""Suppress duplicate single-pin prompts already covered by connector-peer evidence."""

from __future__ import annotations

from collections.abc import Sequence

from .connector_unconnected_named_power_input import UnconnectedNamedPowerInputCandidate
from .design_lint_connector_footprint_all_open_candidate_evidence import (
    ConnectorFootprintAllOpenCandidate,
)
from .design_lint_connector_footprint_named_open_evidence import ConnectorNamedOpenCandidate
from .design_lint_types import Candidate


def suppress_peer_named_power_input_duplicates(
    pin_candidates: Sequence[Candidate],
    footprint_candidates: Sequence[Candidate],
) -> tuple[Candidate, ...]:
    """Keep the peer-context prompt when it covers the same named open input pin."""
    peer_open_pins: set[str] = set()
    for candidate in footprint_candidates:
        if (
            isinstance(candidate, ConnectorNamedOpenCandidate)
            and candidate.rule_id == "connector.footprint_named_power_input_open_outlier"
        ):
            peer_open_pins.update(
                pin.casefold() for pin in candidate.source_evidence.item.open_pins
            )
        elif (
            isinstance(candidate, ConnectorFootprintAllOpenCandidate)
            and candidate.rule_id == "connector.footprint_named_power_input_all_open"
        ):
            peer_open_pins.update(
                pin.casefold() for pin in candidate.source_evidence.item.assignments
            )
    return tuple(
        candidate
        for candidate in pin_candidates
        if not (
            isinstance(candidate, UnconnectedNamedPowerInputCandidate)
            and candidate.source_evidence.pin.pin.casefold() in peer_open_pins
        )
    )


__all__ = ["suppress_peer_named_power_input_duplicates"]
