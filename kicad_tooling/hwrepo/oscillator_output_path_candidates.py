"""Build review candidates from project-mapped oscillator output paths."""

from __future__ import annotations

from .design_lint_component_oscillator_output_path_candidate_evidence import (
    OscillatorOutputPathCandidate,
    OscillatorOutputPathCandidateEvidence,
    OscillatorOutputPathScanEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .oscillator_output_path_models import OscillatorOutputPathMap


def oscillator_output_path_candidates(
    observed: NetlistContract,
    path_map: OscillatorOutputPathMap | None,
) -> tuple[Candidate, ...]:
    """Report only deviations from an explicitly authored oscillator topology."""
    if path_map is None:
        return ()
    scan = OscillatorOutputPathScanEvidence(observed=observed, path_map=path_map)
    return tuple(
        OscillatorOutputPathCandidate.from_source_evidence(
            OscillatorOutputPathCandidateEvidence(scan=scan, mismatch=mismatch),
            subject=f"{mismatch.path_id}: mapped oscillator output path differs",
            message=(
                "The source-bound native netlist differs from the project-authored oscillator "
                "output path. Review the mapped module pin, fitted load pins, and any required "
                "series resistor and value range. This check does not assert that every clock "
                "output needs a resistor or establish signal integrity."
            ),
        )
        for mismatch in scan.mismatches
    )
