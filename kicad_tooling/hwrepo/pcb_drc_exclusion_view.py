"""Source-bound possible saved-exclusion identities for the native findings view."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from .native_drc_findings import NativeDrcFinding, NativeDrcReport
from .pcb_drc_exclusion_identity import (
    possible_drc_exclusion_findings,
    supported_drc_exclusion_identity,
)
from .pcb_drc_project_settings import (
    pcb_drc_exclusions,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

# Ordinary marker serialization and native item identities were calibrated on these versions.
_SUPPORTED_VERSIONS = frozenset({"10.0.0", "10.0.5"})


@dataclass(frozen=True, slots=True)
class SavedExclusionReview:
    """Possible matches and unresolved saved markers from one bound project."""

    matches: dict[NativeDrcFinding, tuple[str, ...]]
    issues: tuple[str, ...] = ()


def _marker_digest(marker: str) -> str:
    return hashlib.sha256(marker.encode("utf-8")).hexdigest()


def saved_exclusion_review(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory, report: NativeDrcReport
) -> SavedExclusionReview:
    """Separate unsupported and unmatched saved markers from possible native matches."""
    if (
        config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}
        or config.kicad_version not in _SUPPORTED_VERSIONS
        or report.version != config.kicad_version
    ):
        return SavedExclusionReview({})
    settings = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if settings is None:
        return SavedExclusionReview({})
    matches: dict[NativeDrcFinding, list[str]] = {}
    issues: list[str] = []
    comments: dict[str, str] = {}
    for exclusion in pcb_drc_exclusions(settings.document):
        comments[exclusion.marker] = exclusion.comment
        marker_id = _marker_digest(exclusion.marker)
        if supported_drc_exclusion_identity(exclusion) is None:
            issues.append(f"Saved DRC exclusion {marker_id} uses an unsupported marker format.")
            continue
        findings = possible_drc_exclusion_findings(exclusion, report.findings)
        if not findings:
            issues.append(
                f"Saved DRC exclusion {marker_id} has no matching excluded native finding; "
                "review whether it is still needed."
            )
        for finding in findings:
            matches.setdefault(finding, []).append(exclusion.marker)
    for index, finding in enumerate(report.findings, 1):
        if not finding.excluded:
            continue
        candidates = matches.get(finding, [])
        if not candidates:
            issues.append(
                f"Native DRC excluded finding {index} ({finding.rule}) has no supported "
                "saved marker match; its exclusion source remains unresolved."
            )
        elif len(candidates) > 1:
            issues.append(
                f"Native DRC excluded finding {index} ({finding.rule}) matches multiple "
                "saved markers; marker position remains unverified."
            )
        if (
            candidates
            and finding.exclusion_comment is not None
            and all(comments[marker] != finding.exclusion_comment for marker in candidates)
        ):
            issues.append(
                f"Native DRC excluded finding {index} ({finding.rule}) has a comment "
                "different from all possible saved markers; review the evidence."
            )
    return SavedExclusionReview(
        {finding: tuple(sorted(markers)) for finding, markers in matches.items()}, tuple(issues)
    )
