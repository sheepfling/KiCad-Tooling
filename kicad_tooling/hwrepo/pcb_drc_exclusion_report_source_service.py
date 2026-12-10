"""Coordinate one retained PCB DRC exclusion scan and its rule projection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .design_lint_types import Candidate
from .pcb_drc_exclusion_report_source_capture import (
    capture_pcb_drc_exclusion_report_source_scan,
)
from .pcb_drc_exclusion_report_source_models import PcbDrcExclusionReportSourceScan
from .pcb_drc_exclusion_review import pcb_drc_exclusion_candidates_from_report_source
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory

PCB_DRC_EXCLUSION_REPORT_SOURCE_RULE_IDS = frozenset({"pcb.drc_exclusion_present"})
_FAILED_CAPTURE_STATES = frozenset(
    {
        "MISSING_FROM_SOURCE_INVENTORY",
        "SOURCE_CHANGED",
        "INVALID_PATH",
        "MALFORMED",
    }
)


@dataclass(frozen=True, slots=True)
class PcbDrcExclusionReportSourceReview:
    """One retained scan, its exact candidates, and any blocking capture issue."""

    source_scan: PcbDrcExclusionReportSourceScan
    candidates: tuple[Candidate, ...]
    issue: str | None


def capture_pcb_drc_exclusion_report_source_review(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> PcbDrcExclusionReportSourceReview:
    """Capture project settings once and project exclusions from retained rows."""
    scan = capture_pcb_drc_exclusion_report_source_scan(root, config, source_hashes)
    issue = scan.detail if scan.state in _FAILED_CAPTURE_STATES else None
    candidates = pcb_drc_exclusion_candidates_from_report_source(scan)
    return PcbDrcExclusionReportSourceReview(
        source_scan=scan,
        candidates=candidates,
        issue=issue,
    )
