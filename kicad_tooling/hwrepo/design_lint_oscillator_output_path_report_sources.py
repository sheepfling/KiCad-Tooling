"""Capture and restore mapped oscillator-path report candidates."""

from __future__ import annotations

from collections.abc import Iterable

from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .oscillator_output_path_candidate_evidence import (
    OscillatorOutputPathCandidate,
    OscillatorOutputPathCandidateSource,
)
from .oscillator_output_path_models import (
    OscillatorOutputPathMap,
    oscillator_output_path_map_sha256,
)
from .oscillator_output_path_report_source_models import (
    OscillatorOutputPathCandidateReportSourceScan,
    OscillatorOutputPathMismatchReportSource,
)
from .oscillator_output_paths import OscillatorOutputPathMismatch

RULE_ID: DesignLintRuleId = "oscillator.output_load_path_mismatch"


def capture_oscillator_output_path_report_source_scan(
    candidates: Iterable[Candidate | OscillatorOutputPathCandidate],
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...],
    report_netlist_sha256: Digest | None,
    path_map: OscillatorOutputPathMap | None,
) -> OscillatorOutputPathCandidateReportSourceScan | None:
    """Retain each live mismatch beside its exact authored map and run identity."""
    rule_runs = tuple(item for item in mapped_check_runs if item.rule_id == RULE_ID)
    if len(rule_runs) != 1:
        raise ValueError("Mapped oscillator reports require exactly one rule run")
    run = rule_runs[0]
    matching: list[OscillatorOutputPathMismatchReportSource] = []
    for candidate in candidates:
        if candidate.rule_id != RULE_ID:
            continue
        if not isinstance(candidate, OscillatorOutputPathCandidate):
            raise TypeError("Mapped oscillator findings require typed candidate evidence")
        source = candidate.source_evidence
        if path_map is None or source.path_map != path_map:
            raise ValueError("Oscillator candidates must use the selected source map")
        if source.map_sha256 != run.map_sha256:
            raise ValueError("Oscillator candidates must use the mapped run's source map")
        matching.append(_report_source_from_mismatch(source.mismatch))

    if run.status == "NOT_CONFIGURED":
        if path_map is not None or matching:
            raise ValueError("Unconfigured oscillator rules cannot retain source rows")
        return None
    if path_map is None or run.map_sha256 is None:
        raise ValueError("Configured oscillator runs require their authored source map")
    if oscillator_output_path_map_sha256(path_map) != run.map_sha256:
        raise ValueError("Oscillator report source must match the mapped run digest")
    if run.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Mapped oscillator run must match the report netlist identity")
    if len(matching) != run.finding_count:
        raise ValueError("Oscillator source rows must match the run finding count")
    return OscillatorOutputPathCandidateReportSourceScan(
        path_map=path_map,
        map_sha256=run.map_sha256,
        netlist_sha256=run.netlist_sha256,
        requirement_count=run.requirement_count,
        candidates=tuple(matching),
    )


def oscillator_output_path_candidates_from_report_source_scan(
    source_scan: OscillatorOutputPathCandidateReportSourceScan,
) -> tuple[Candidate, ...]:
    """Restore each candidate through the canonical live evidence projection."""
    return tuple(
        OscillatorOutputPathCandidate.from_source_evidence(
            OscillatorOutputPathCandidateSource(
                path_map=source_scan.path_map,
                mismatch=_mismatch_from_report_source(source),
                netlist_sha256=source_scan.netlist_sha256,
            )
        )
        for source in source_scan.candidates
    )


def _report_source_from_mismatch(
    mismatch: OscillatorOutputPathMismatch,
) -> OscillatorOutputPathMismatchReportSource:
    return OscillatorOutputPathMismatchReportSource(
        path_id=mismatch.path_id,
        basis=mismatch.basis,
        oscillator_output_pin=mismatch.oscillator_output_pin,
        topology=mismatch.topology,
        load_pins=mismatch.load_pins,
        series_resistor=mismatch.series_resistor,
        issues=mismatch.issues,
    )


def _mismatch_from_report_source(
    source: OscillatorOutputPathMismatchReportSource,
) -> OscillatorOutputPathMismatch:
    return OscillatorOutputPathMismatch(
        path_id=source.path_id,
        basis=source.basis,
        oscillator_output_pin=source.oscillator_output_pin,
        topology=source.topology,
        load_pins=source.load_pins,
        series_resistor=source.series_resistor,
        issues=source.issues,
    )
