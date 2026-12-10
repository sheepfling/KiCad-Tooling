"""Typed results returned by staged design-lint candidate scanning."""

from __future__ import annotations

from dataclasses import dataclass

from .component_peer_pin_candidate_types import ComponentPeerPinFindingCounts
from .connector_peer_pin_candidate_results import ConnectorPeerPinFindingCounts
from .design_lint_mapped_topology_results import MappedTopologyFindingCounts
from .design_lint_types import Candidate
from .peer_reference_candidate_keys import (
    PeerReferenceCandidate,
    PeerReferenceCandidateKeys,
    validate_peer_reference_candidate_partition,
)


@dataclass(frozen=True, slots=True)
class DesignLintCandidateScanResult:
    """Findings plus the theme-derived identities required by later coverage."""

    candidates: tuple[Candidate, ...]
    peer_reference_candidates: tuple[PeerReferenceCandidate, ...]
    peer_reference_keys: PeerReferenceCandidateKeys
    connector_peer_pin_finding_counts: ConnectorPeerPinFindingCounts
    component_peer_pin_finding_counts: ComponentPeerPinFindingCounts
    mapped_topology_finding_counts: MappedTopologyFindingCounts

    def __post_init__(self) -> None:
        validate_peer_reference_candidate_partition(
            self.candidates,
            self.peer_reference_candidates,
        )
        expected = PeerReferenceCandidateKeys.from_candidates(self.peer_reference_candidates)
        if self.peer_reference_keys != expected:
            raise ValueError("Candidate scan peer keys must match typed candidate identities")
        connector_counts = ConnectorPeerPinFindingCounts.from_candidates(self.candidates)
        if self.connector_peer_pin_finding_counts != connector_counts:
            raise ValueError("Candidate scan connector counts must match typed candidates")
        component_peer_counts = ComponentPeerPinFindingCounts.from_candidates(self.candidates)
        if self.component_peer_pin_finding_counts != component_peer_counts:
            raise ValueError("Candidate scan component-peer counts must match typed candidates")
        mapped_counts = MappedTopologyFindingCounts.from_candidates(self.candidates)
        if self.mapped_topology_finding_counts != mapped_counts:
            raise ValueError("Candidate scan mapped-topology counts must match typed candidates")
