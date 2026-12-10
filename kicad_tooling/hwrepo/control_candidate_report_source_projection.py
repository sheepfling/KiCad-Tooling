"""Capture and replay compact source observations for control findings."""

from __future__ import annotations

from collections.abc import Iterable
from typing import cast

from .control_candidate_report_source_models import (
    ConnectedControlBiasGapReportSource,
    ControlCandidateReportSource,
    ControlCandidateReportSourceScan,
    OpenOutputBiasGapReportSource,
    UnconnectedControlInputReportSource,
)
from .control_input_inventory import ControlInputBiasGap, UnconnectedControlInput
from .control_input_models import ControlInputBiasHeuristicCoverage
from .design_lint_control_candidate_evidence import (
    ConnectedControlInputCandidateSource,
    ControlCandidate,
    ControlCandidateEvidence,
    ControlInputBiasGapCandidateSource,
    ControlInputFamily,
    UnconnectedControlInputCandidateSource,
    control_candidate_from_source_evidence,
)
from .design_lint_open_output_candidate_evidence import (
    OpenOutputBiasGapCandidateSource,
    open_output_bias_candidate_from_source_evidence,
)
from .design_lint_types import Candidate
from .model_primitives import Digest

CONTROL_CANDIDATE_RULE_IDS = frozenset(
    {
        "control.connected_control_input_without_visible_bias",
        "control.unconnected_control_input",
        "signal.open_collector_input_without_visible_bias",
        "signal.open_emitter_input_without_visible_bias",
    }
)
CONTROL_INPUT_CANDIDATE_RULE_IDS = frozenset(
    {
        "control.connected_control_input_without_visible_bias",
        "control.unconnected_control_input",
    }
)


def capture_control_candidate_report_source_scan(
    candidates: Iterable[Candidate],
    coverage: ControlInputBiasHeuristicCoverage,
    netlist_sha256: Digest | None,
) -> ControlCandidateReportSourceScan:
    """Capture report-safe source facts and bind them to the scan identities."""
    rows: list[ControlCandidateReportSource] = []
    for candidate in candidates:
        if candidate.rule_id not in CONTROL_INPUT_CANDIDATE_RULE_IDS:
            continue
        match candidate:
            case ControlCandidate(source_evidence=source_evidence):
                rows.append(_report_source_for_evidence(source_evidence))
            case _:
                raise TypeError("Control findings require typed candidate source evidence")
    return ControlCandidateReportSourceScan(
        netlist_sha256=netlist_sha256,
        contract_source_path=coverage.source_path,
        contract_source_sha256=coverage.source_sha256,
        candidates=tuple(rows),
    )


def control_candidates_from_report_source_scan(
    source_scan: ControlCandidateReportSourceScan,
) -> tuple[Candidate, ...]:
    """Rebuild current and legacy control-source rows through their live projectors."""
    return tuple(
        _candidate_from_report_source_evidence(_evidence_from_report_source(row))
        for row in source_scan.candidates
    )


def _report_source_for_evidence(
    source: ControlCandidateEvidence,
) -> ControlCandidateReportSource:
    match source:
        case UnconnectedControlInput() as control:
            evidence = UnconnectedControlInputCandidateSource(
                pin=control.pin,
                function=control.function,
                family=cast(ControlInputFamily, control.family),
                electrical_type=control.electrical_type,
            )
            return UnconnectedControlInputReportSource(
                kind="unconnected_control_input",
                evidence=evidence,
            )
        case UnconnectedControlInputCandidateSource() as evidence:
            return UnconnectedControlInputReportSource(
                kind="unconnected_control_input",
                evidence=evidence,
            )
        case ControlInputBiasGap() as gap:
            evidence = ControlInputBiasGapCandidateSource(
                net=gap.net,
                controls=tuple(
                    ConnectedControlInputCandidateSource(
                        pin=control.pin,
                        function=control.function,
                        family=cast(ControlInputFamily, control.family),
                        electrical_type=control.electrical_type,
                        net=control.net,
                    )
                    for control in gap.controls
                ),
                output_capable_peers=gap.output_capable_peers,
            )
            return ConnectedControlBiasGapReportSource(
                kind="connected_control_bias_gap",
                evidence=evidence,
            )
        case ControlInputBiasGapCandidateSource() as evidence:
            return ConnectedControlBiasGapReportSource(
                kind="connected_control_bias_gap",
                evidence=evidence,
            )
        case _:
            raise TypeError("Unsupported control candidate source evidence")


def _evidence_from_report_source(
    source: ControlCandidateReportSource,
) -> ControlCandidateEvidence | OpenOutputBiasGapCandidateSource:
    match source:
        case UnconnectedControlInputReportSource(evidence=evidence):
            return evidence
        case ConnectedControlBiasGapReportSource(evidence=evidence):
            return evidence
        case OpenOutputBiasGapReportSource(evidence=evidence):
            return evidence
        case _:
            raise TypeError("Unsupported control candidate report source row")


def _candidate_from_report_source_evidence(
    source: ControlCandidateEvidence | OpenOutputBiasGapCandidateSource,
) -> Candidate:
    if isinstance(source, OpenOutputBiasGapCandidateSource):
        return open_output_bias_candidate_from_source_evidence(source)
    return control_candidate_from_source_evidence(source)
