"""Coordinate Ethernet data, management, and generic-connector reviews."""

from __future__ import annotations

from .bus_ethernet_pair_labels import (
    ethernet_data_label_mismatch_candidates,
    ethernet_management_label_mismatch_candidates,
)
from .design_lint_ethernet_generic_connector_candidates import (
    ethernet_generic_connector_pair_review_candidates,
)
from .design_lint_ethernet_inputs import EthernetCandidateInputs
from .design_lint_ethernet_unconnected_candidates import ethernet_unconnected_pin_candidates
from .design_lint_types import Candidate


def ethernet_candidates(inputs: EthernetCandidateInputs) -> tuple[Candidate, ...]:
    """Return Ethernet findings in stable data, management, connector, open-pin order."""
    observed = inputs.observed
    return (
        *ethernet_data_label_mismatch_candidates(observed),
        *ethernet_management_label_mismatch_candidates(observed),
        *ethernet_generic_connector_pair_review_candidates(
            observed,
            inputs.reviewed_connector_references,
            inputs.connector_coverage,
        ),
        *ethernet_unconnected_pin_candidates(observed),
    )
