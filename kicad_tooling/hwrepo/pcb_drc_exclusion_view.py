"""Source-bound possible saved-exclusion identities for the native findings view."""

from __future__ import annotations

from pathlib import Path

from .native_drc_findings import NativeDrcFinding, NativeDrcReport
from .pcb_drc_exclusion_identity import possible_drc_exclusion_findings
from .pcb_drc_project_settings import (
    pcb_drc_exclusions,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

# Ordinary marker serialization and native item identities were calibrated on these versions.
_SUPPORTED_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def possible_saved_exclusion_markers(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory, report: NativeDrcReport
) -> dict[NativeDrcFinding, tuple[str, ...]]:
    """Return possible matches only. Native JSON does not expose the marker position."""
    if (
        config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}
        or config.kicad_version not in _SUPPORTED_VERSIONS
        or report.version != config.kicad_version
    ):
        return {}
    settings = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if settings is None:
        return {}
    matches: dict[NativeDrcFinding, list[str]] = {}
    for exclusion in pcb_drc_exclusions(settings.document):
        for finding in possible_drc_exclusion_findings(exclusion, report.findings):
            matches.setdefault(finding, []).append(exclusion.marker)
    return {finding: tuple(sorted(markers)) for finding, markers in matches.items()}
