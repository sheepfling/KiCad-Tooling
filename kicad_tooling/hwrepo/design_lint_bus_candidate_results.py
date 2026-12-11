"""Typed results produced by the bus and signal-pair candidate scan."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate
from .peer_reference_candidate_keys import PeerReferenceCandidateKeys


@dataclass(frozen=True, slots=True)
class BusCandidateResult:
    """Bus findings with source-derived peer identities for coverage assembly."""

    candidates: tuple[Candidate, ...]
    peer_reference_keys: PeerReferenceCandidateKeys

    def __post_init__(self) -> None:
        expected = PeerReferenceCandidateKeys.from_candidates(self.candidates)
        if self.peer_reference_keys != expected:
            raise ValueError("Bus candidate peer keys must match typed candidate identities")
