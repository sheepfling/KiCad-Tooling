"""Build review candidates from project-mapped oscillator output paths."""

from __future__ import annotations

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .oscillator_output_path_candidate_evidence import (
    OscillatorOutputPathCandidate,
    OscillatorOutputPathCandidateSource,
)
from .oscillator_output_path_models import OscillatorOutputPathMap
from .oscillator_output_paths import oscillator_output_path_mismatches


def oscillator_output_path_candidates(
    observed: NetlistContract,
    path_map: OscillatorOutputPathMap | None,
    *,
    netlist_sha256: str | None = None,
) -> tuple[Candidate, ...]:
    """Report only deviations from an explicitly authored oscillator topology."""
    if path_map is None:
        return ()
    return tuple(
        OscillatorOutputPathCandidate.from_source_evidence(
            OscillatorOutputPathCandidateSource(
                path_map=path_map,
                mismatch=mismatch,
                netlist_sha256=netlist_sha256,
            )
        )
        for mismatch in oscillator_output_path_mismatches(path_map, observed)
    )
