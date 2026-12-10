"""Scan the typed open-output bias capability from one retained netlist input."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_open_output_candidate_evidence import (
    OpenOutputBiasCandidate,
    open_output_bias_candidate_from_source_evidence,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .open_drain_heuristics import open_output_bias_gaps


@dataclass(frozen=True, slots=True)
class OpenOutputBiasCandidateInputs:
    """Normalized netlist and its captured native-source digest."""

    observed: NetlistContract
    netlist_sha256: Digest | None


def scan_open_output_bias_candidates(
    inputs: OpenOutputBiasCandidateInputs,
) -> tuple[OpenOutputBiasCandidate, ...]:
    """Replay the canonical open-output predicate and preserve its typed sources."""
    return tuple(
        open_output_bias_candidate_from_source_evidence(gap)
        for gap in open_output_bias_gaps(
            inputs.observed,
            netlist_sha256=inputs.netlist_sha256,
        )
    )
