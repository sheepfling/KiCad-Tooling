"""Capture and restore source rows for mapped power-path report findings."""

from __future__ import annotations

from collections.abc import Iterable

from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_power_path_candidate_evidence import (
    PowerPathCandidate,
    PowerPathFindingEvidence,
)
from .design_lint_power_path_candidates import power_path_candidate_from_source_evidence
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .power_path_report_source_models import (
    PowerPathCandidateReportSourceScan,
    PowerPathMismatchReportSource,
)
from .power_paths import PowerPathMismatch

RULE_ID: DesignLintRuleId = "power.mapped_series_path_mismatch"


def capture_power_path_candidate_report_source_scan(
    candidates: Iterable[Candidate],
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...],
    report_netlist_sha256: Digest | None,
) -> PowerPathCandidateReportSourceScan | None:
    """Retain each power-path observation under the run's map and netlist identity."""
    rule_runs = tuple(item for item in mapped_check_runs if item.rule_id == RULE_ID)
    if len(rule_runs) != 1:
        raise ValueError("Mapped power-path reports require exactly one rule run")
    run = rule_runs[0]
    matching: list[PowerPathMismatchReportSource] = []
    for candidate in candidates:
        if candidate.rule_id != RULE_ID:
            continue
        match candidate:
            case PowerPathCandidate(source_evidence=PowerPathFindingEvidence() as source):
                if source.map_sha256 != run.map_sha256:
                    raise ValueError("Power-path candidates must use the mapped run's source map")
                mismatch = source.mismatch
            case _:
                raise ValueError("Mapped power-path findings require typed candidate evidence")
        matching.append(_report_source_from_mismatch(mismatch))

    if run.status == "NOT_CONFIGURED":
        if matching:
            raise ValueError("Unconfigured mapped power-path rules cannot retain findings")
        return None
    if run.map_sha256 is None:
        raise ValueError("Configured mapped power-path runs require a map digest")
    if run.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Mapped power-path run must match the report netlist identity")
    if len(matching) != run.finding_count:
        raise ValueError("Mapped power-path source rows must match the run finding count")
    return PowerPathCandidateReportSourceScan(
        map_sha256=run.map_sha256,
        netlist_sha256=run.netlist_sha256,
        requirement_count=run.requirement_count,
        candidates=tuple(matching),
    )


def power_path_candidates_from_report_source_scan(
    source_scan: PowerPathCandidateReportSourceScan,
) -> tuple[Candidate, ...]:
    """Restore candidates through the canonical live power-path projector."""
    return tuple(
        power_path_candidate_from_source_evidence(
            PowerPathFindingEvidence(
                mismatch=PowerPathMismatch(
                    path_id=source.path_id,
                    basis=source.basis,
                    start_pin=source.start_pin,
                    start_net=source.start_net,
                    end_pin=source.end_pin,
                    end_net=source.end_net,
                    elements=source.elements,
                    issues=source.issues,
                ),
                map_sha256=source_scan.map_sha256,
            )
        )
        for source in source_scan.candidates
    )


def _report_source_from_mismatch(
    mismatch: PowerPathMismatch,
) -> PowerPathMismatchReportSource:
    return PowerPathMismatchReportSource(
        path_id=mismatch.path_id,
        basis=mismatch.basis,
        start_pin=mismatch.start_pin,
        start_net=mismatch.start_net,
        end_pin=mismatch.end_pin,
        end_net=mismatch.end_net,
        elements=mismatch.elements,
        issues=mismatch.issues,
    )
