"""Coordinate the I3C peer-reference lint candidates."""

from __future__ import annotations

from .design_lint_bus_inputs import BusCandidateInputs
from .design_lint_i3c_generic_connector_candidates import (
    generic_i3c_connector_pair_review_candidates,
)
from .design_lint_i3c_peer_candidates import i3c_peer_reference_candidates
from .design_lint_types import Candidate


def i3c_protocol_bus_candidates(inputs: BusCandidateInputs) -> tuple[Candidate, ...]:
    """Return I3C-specific candidates in the protocol bus section."""
    return (
        *i3c_peer_reference_candidates(
            inputs.observed,
            inputs.i3c_peer_reference_scan,
            inputs.component_peer_findings,
        ),
        *generic_i3c_connector_pair_review_candidates(
            inputs.observed,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
        ),
    )
