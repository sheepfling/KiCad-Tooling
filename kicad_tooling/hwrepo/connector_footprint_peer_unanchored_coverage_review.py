"""Review unanchored connector-alias assignments without complete coverage."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from .connector_coverage_models import ConnectorCoverageReport
from .connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinDivergence,
    ConnectorFootprintPeerPinOpenOutlier,
    ConnectorFootprintPeerPinScan,
)
from .connector_identity import pin_function_is_generic
from .design_lint_connector_unanchored_coverage_evidence import (
    INCOMPLETE_COVERAGE_STATUSES,
    ConnectorUnanchoredCoverageCandidate,
    ConnectorUnanchoredCoverageEvidence,
    connector_coverage_entries_by_reference,
    unanchored_coverage_needs_review,
)
from .design_lint_connector_unanchored_source_evidence import (
    connector_footprint_peer_unanchored_cohort_key,
    connector_footprint_peer_unanchored_references,
)
from .design_lint_types import Candidate


@dataclass(slots=True)
class _UnanchoredAliasCohort:
    """Generic pin evidence grouped by the bounded footprint-alias cohort."""

    divergences: list[ConnectorFootprintPeerPinDivergence]
    partial_opens: list[ConnectorFootprintPeerPinOpenOutlier]


_UnanchoredAliasCohortKey: TypeAlias = tuple[str, str, tuple[str, ...], tuple[str, ...]]
_UnanchoredAliasItem: TypeAlias = (
    ConnectorFootprintPeerPinDivergence | ConnectorFootprintPeerPinOpenOutlier
)


class _UnanchoredAliasCohortBuilder:
    """Own the mutable grouping state for one unanchored coverage scan."""

    __slots__ = ("_by_key",)

    def __init__(self) -> None:
        self._by_key: dict[_UnanchoredAliasCohortKey, _UnanchoredAliasCohort] = {}

    def add_divergence(self, item: ConnectorFootprintPeerPinDivergence) -> None:
        self._cohort_for(item).divergences.append(item)

    def add_partial_open(self, item: ConnectorFootprintPeerPinOpenOutlier) -> None:
        self._cohort_for(item).partial_opens.append(item)

    def ordered(self) -> tuple[_UnanchoredAliasCohort, ...]:
        return tuple(self._by_key[key] for key in sorted(self._by_key))

    def _cohort_for(self, item: _UnanchoredAliasItem) -> _UnanchoredAliasCohort:
        key = connector_footprint_peer_unanchored_cohort_key(item)
        cohort = self._by_key.get(key)
        if cohort is None:
            cohort = _UnanchoredAliasCohort(divergences=[], partial_opens=[])
            self._by_key[key] = cohort
        return cohort


def uncovered_unanchored_connector_alias_scope(
    scan: ConnectorFootprintPeerPinScan,
    coverage: ConnectorCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Prompt on unanchored alias splits or partial opens without complete coverage."""
    if coverage is not None and coverage.status not in INCOMPLETE_COVERAGE_STATUSES:
        return ()

    entries_by_reference = connector_coverage_entries_by_reference(coverage)

    cohorts = _UnanchoredAliasCohortBuilder()
    for divergence in scan.unanchored_divergences:
        if (
            divergence.peer_assignment_group is not None
            or divergence.common_anchor_pin_numbers
            or not pin_function_is_generic(divergence.pin_function)
            or len(divergence.assignments) < 2
            or any(len(nets) != 1 for nets in divergence.assignments.values())
            or len({nets[0] for nets in divergence.assignments.values()}) < 2
        ):
            continue
        cohorts.add_divergence(divergence)

    for partial_open in scan.unanchored_open_outliers:
        assignments = partial_open.assignments
        assigned_nets = {nets[0] for nets in assignments.values() if len(nets) == 1}
        if (
            partial_open.peer_assignment_group is not None
            or partial_open.common_anchor_pin_numbers
            or not pin_function_is_generic(partial_open.pin_function)
            or len(assignments) < 2
            or any(len(nets) > 1 for nets in assignments.values())
            or not any(not nets for nets in assignments.values())
            or not assigned_nets
        ):
            continue
        cohorts.add_partial_open(partial_open)

    candidates: list[Candidate] = []
    for cohort in cohorts.ordered():
        evidence_items = (*cohort.divergences, *cohort.partial_opens)
        references = connector_footprint_peer_unanchored_references(evidence_items[0])
        if not unanchored_coverage_needs_review(references, coverage, entries_by_reference):
            continue
        candidates.append(_candidate(scan, cohort, coverage))
    return tuple(candidates)


def _candidate(
    scan: ConnectorFootprintPeerPinScan,
    cohort: _UnanchoredAliasCohort,
    coverage: ConnectorCoverageReport | None,
) -> Candidate:
    source_evidence = ConnectorUnanchoredCoverageEvidence.from_scan(
        scan=scan,
        coverage=coverage,
        divergences=tuple(cohort.divergences),
        partial_opens=tuple(cohort.partial_opens),
    )
    return ConnectorUnanchoredCoverageCandidate.from_source_evidence(source_evidence)
