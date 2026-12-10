"""Coordinate source-bound PCB candidate services for the shared scanner."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_pcb_inputs import PcbCandidateInputs
from .design_lint_pcb_inventory_candidates import scan_pcb_inventory_candidates
from .design_lint_pcb_measurement_candidates import scan_pcb_measurement_candidates
from .design_lint_pcb_requirement_candidates import scan_pcb_requirement_candidates
from .design_lint_pcb_thermal_pad_scope import explicit_thermal_pad_scope_candidates
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .peer_reference_candidate_keys import (
    PeerReferenceCandidate,
    PeerReferenceCandidateKeys,
    validate_peer_reference_candidate_partition,
)


@dataclass(frozen=True, slots=True)
class PcbCandidateGroupResult:
    """PCB findings and peer identities derived from the same candidate group."""

    candidates: tuple[Candidate, ...]
    peer_reference_candidates: tuple[PeerReferenceCandidate, ...]
    peer_reference_keys: PeerReferenceCandidateKeys

    def __post_init__(self) -> None:
        validate_peer_reference_candidate_partition(
            self.candidates,
            self.peer_reference_candidates,
        )
        expected = PeerReferenceCandidateKeys.from_candidates(self.peer_reference_candidates)
        if self.peer_reference_keys != expected:
            raise ValueError("PCB peer keys must match the group's typed candidate identities")


def scan_pcb_candidate_inputs(
    observed: NetlistContract,
    inputs: PcbCandidateInputs,
) -> PcbCandidateGroupResult:
    """Dispatch a complete PCB input group and retain its derived peer keys."""
    found = (
        *scan_pcb_measurement_candidates(inputs.measurements),
        *scan_pcb_requirement_candidates(inputs.requirements),
        *scan_pcb_inventory_candidates(inputs.component_inventory),
    )
    if inputs.is_pcb_project:
        found += explicit_thermal_pad_scope_candidates(
            observed,
            inputs.measurements.thermal_via.authored_map,
        )
    found += inputs.dru_rule_candidates
    found += inputs.native_drc_candidates
    return PcbCandidateGroupResult(
        candidates=found,
        peer_reference_candidates=(),
        peer_reference_keys=PeerReferenceCandidateKeys.from_candidates(()),
    )
