"""Capture and restore mapped power-sequence report findings."""

from __future__ import annotations

from collections.abc import Iterable

from kicad_tooling.hwrepo.design_lint_power_sequence_candidate_evidence import (
    PowerSequenceCandidate,
    PowerSequenceCycleFindingEvidence,
    PowerSequenceFindingEvidence,
    PowerSequenceMismatchFindingEvidence,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate

from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_power_sequence_candidates import power_sequence_candidate_from_source_evidence
from .design_lint_rule_types import DesignLintRuleId
from .model_primitives import Digest
from .power_sequence_models import PowerSequenceMap, power_sequence_map_sha256
from .power_sequence_report_source_models import (
    PowerSequenceCandidateReportSource,
    PowerSequenceCandidateReportSourceScan,
    PowerSequenceCycleReportSource,
    PowerSequenceMismatchReportSource,
    PowerSequenceObservedCycleReportSource,
)
from .power_sequences import PowerSequenceMismatch, PowerSequenceObservedCycle

RULE_ID: DesignLintRuleId = "power.mapped_sequence_dependency_mismatch"


def capture_power_sequence_candidate_report_source_scan(
    candidates: Iterable[Candidate | PowerSequenceCandidate],
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...],
    report_netlist_sha256: Digest | None,
    sequence_map: PowerSequenceMap | None,
) -> PowerSequenceCandidateReportSourceScan | None:
    """Retain exact candidate facts alongside the authored map and run identity."""
    rule_runs = tuple(item for item in mapped_check_runs if item.rule_id == RULE_ID)
    if len(rule_runs) != 1:
        raise ValueError("Mapped power-sequence reports require exactly one rule run")
    run = rule_runs[0]
    matching: list[PowerSequenceCandidateReportSource] = []
    for candidate in candidates:
        if candidate.rule_id != RULE_ID:
            continue
        if not isinstance(candidate, PowerSequenceCandidate):
            raise TypeError("Mapped power-sequence findings require typed candidate evidence")
        source: PowerSequenceMismatchFindingEvidence | PowerSequenceCycleFindingEvidence = (
            candidate.source_evidence
        )
        if sequence_map is None or source.sequence_map != sequence_map:
            raise ValueError("Power-sequence candidates must use the selected source map")
        if source.map_sha256 != run.map_sha256:
            raise ValueError("Power-sequence candidates must use the mapped run's source map")
        matching.append(_report_source_from_candidate(source))

    if run.status == "NOT_CONFIGURED":
        if sequence_map is not None or matching:
            raise ValueError("Unconfigured power-sequence rules cannot retain source rows")
        return None
    if sequence_map is None or run.map_sha256 is None:
        raise ValueError("Configured power-sequence runs require their authored source map")
    if power_sequence_map_sha256(sequence_map) != run.map_sha256:
        raise ValueError("Power-sequence report source must match the mapped run digest")
    if run.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Mapped power-sequence run must match the report netlist identity")
    if len(matching) != run.finding_count:
        raise ValueError("Power-sequence source rows must match the run finding count")
    return PowerSequenceCandidateReportSourceScan(
        sequence_map=sequence_map,
        map_sha256=run.map_sha256,
        netlist_sha256=run.netlist_sha256,
        requirement_count=run.requirement_count,
        candidates=tuple(matching),
    )


def power_sequence_candidates_from_report_source_scan(
    source_scan: PowerSequenceCandidateReportSourceScan,
) -> tuple[Candidate, ...]:
    """Restore every candidate through the canonical live source projector."""
    return tuple(
        power_sequence_candidate_from_source_evidence(
            _finding_evidence_from_source_scan(source_scan, source)
        )
        for source in source_scan.candidates
    )


def _report_source_from_candidate(
    source: PowerSequenceFindingEvidence,
) -> PowerSequenceCandidateReportSource:
    match source:
        case PowerSequenceMismatchFindingEvidence(mismatch=mismatch):
            return PowerSequenceMismatchReportSource(
                kind="mismatch",
                stage_id=mismatch.stage_id,
                stage_basis=mismatch.stage_basis,
                enable_control=mismatch.enable_control,
                expected_endpoints=mismatch.expected_endpoints,
                output_pin=mismatch.output_pin,
                output_net=mismatch.output_net,
                issues=mismatch.issues,
            )
        case PowerSequenceCycleFindingEvidence(
            declared_dependency_cycle=declared,
            observed_cycles=cycles,
        ):
            return PowerSequenceCycleReportSource(
                kind="cycle",
                declared_dependency_cycle=declared,
                observed_cycles=tuple(
                    PowerSequenceObservedCycleReportSource(
                        stage_ids=cycle.stage_ids,
                        edges=cycle.edges,
                    )
                    for cycle in cycles
                ),
            )


def _finding_evidence_from_source_scan(
    source_scan: PowerSequenceCandidateReportSourceScan,
    source: PowerSequenceCandidateReportSource,
) -> PowerSequenceFindingEvidence:
    match source:
        case PowerSequenceMismatchReportSource(
            stage_id=stage_id,
            stage_basis=stage_basis,
            enable_control=enable_control,
            expected_endpoints=expected_endpoints,
            output_pin=output_pin,
            output_net=output_net,
            issues=issues,
        ):
            return PowerSequenceMismatchFindingEvidence(
                sequence_map=source_scan.sequence_map,
                mismatch=PowerSequenceMismatch(
                    stage_id=stage_id,
                    stage_basis=stage_basis,
                    enable_control=enable_control,
                    expected_endpoints=expected_endpoints,
                    output_pin=output_pin,
                    output_net=output_net,
                    issues=issues,
                ),
            )
        case PowerSequenceCycleReportSource(
            declared_dependency_cycle=declared,
            observed_cycles=cycles,
        ):
            return PowerSequenceCycleFindingEvidence(
                sequence_map=source_scan.sequence_map,
                declared_dependency_cycle=declared,
                observed_cycles=tuple(
                    PowerSequenceObservedCycle(stage_ids=cycle.stage_ids, edges=cycle.edges)
                    for cycle in cycles
                ),
            )
