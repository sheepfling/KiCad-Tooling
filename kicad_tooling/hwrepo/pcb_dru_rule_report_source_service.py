"""Capture and route the retained custom PCB DRC rule review input."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .design_lint_pcb_dru_rule_candidate_evidence import (
    PcbDruConflictingSeveritiesCandidate,
    PcbDruRuleCandidate,
    PcbDruRuleWithoutConstraintCandidate,
    PcbDruTextVariableCandidate,
)
from .design_lint_pcb_dru_rule_name_evidence import (
    PcbDruCasefoldRuleNameCandidate,
    PcbDruDuplicateRuleNameCandidate,
)
from .pcb_dru_rule_report_source_capture import capture_pcb_dru_rule_report_source_scan
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan
from .pcb_dru_rule_review import (
    custom_drc_casefold_rule_name_collision_candidates,
    custom_drc_conflicting_severity_candidates,
    custom_drc_duplicate_rule_name_candidates,
    custom_drc_rule_without_constraint_candidates,
    excluded_custom_drc_rule_candidates,
    ignored_custom_drc_rule_candidates,
    text_variable_custom_drc_rule_candidates,
)
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory

PcbDruRuleReportCandidate = (
    PcbDruRuleCandidate
    | PcbDruTextVariableCandidate
    | PcbDruRuleWithoutConstraintCandidate
    | PcbDruDuplicateRuleNameCandidate
    | PcbDruCasefoldRuleNameCandidate
    | PcbDruConflictingSeveritiesCandidate
)

PCB_DRU_RULE_REPORT_SOURCE_RULE_IDS = frozenset(
    {
        "pcb.custom_drc_rule_ignored",
        "pcb.custom_drc_rule_excluded",
        "pcb.custom_drc_text_variable_review",
        "pcb.custom_drc_rule_without_constraint",
        "pcb.custom_drc_duplicate_rule_name",
        "pcb.custom_drc_casefold_rule_name_collision",
        "pcb.custom_drc_conflicting_severities",
    }
)


@dataclass(frozen=True, slots=True)
class PcbDruRuleReportSourceReview:
    """One retained source scan and its catalog-owned candidate projections."""

    source_scan: PcbDruRuleReportSourceScan
    candidates: tuple[PcbDruRuleReportCandidate, ...]
    issue: str | None = None


def capture_pcb_dru_rule_report_source_review(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> PcbDruRuleReportSourceReview:
    """Capture custom DRC inputs once, then evaluate each direct rule owner."""
    source_scan = capture_pcb_dru_rule_report_source_scan(root, config, source_hashes)
    try:
        candidates = pcb_dru_rule_candidates_from_report_source(source_scan)
    except ValueError as exc:
        return PcbDruRuleReportSourceReview(source_scan, (), str(exc))
    return PcbDruRuleReportSourceReview(source_scan, candidates)


def pcb_dru_rule_candidates_from_report_source(
    source_scan: PcbDruRuleReportSourceScan,
) -> tuple[PcbDruRuleReportCandidate, ...]:
    """Replay the seven catalog-owned custom-rule predicates from retained facts."""
    return (
        *ignored_custom_drc_rule_candidates(source_scan=source_scan),
        *excluded_custom_drc_rule_candidates(source_scan=source_scan),
        *text_variable_custom_drc_rule_candidates(source_scan=source_scan),
        *custom_drc_rule_without_constraint_candidates(source_scan=source_scan),
        *custom_drc_duplicate_rule_name_candidates(source_scan=source_scan),
        *custom_drc_casefold_rule_name_collision_candidates(source_scan=source_scan),
        *custom_drc_conflicting_severity_candidates(source_scan=source_scan),
    )
