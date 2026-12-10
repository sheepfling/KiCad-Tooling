"""Bind findings-view publication to its captured project evidence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .evidence import digest
from .findings_view_native import NativeArtifacts
from .model_primitives import Digest
from .project_configuration_sources import ProjectConfigurationSources
from .project_source_hashes import hash_project_sources as hashes
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory


@dataclass(frozen=True, slots=True)
class FindingsViewFreshnessEvidence:
    """Captured project, native, policy, and optional lint inputs for one export."""

    root: Path
    configuration_sources: ProjectConfigurationSources
    native: NativeArtifacts
    native_summary_path: Path
    native_summary_sha256: Digest
    source_hashes: SourceHashInventory
    manifest_path: Path
    manifest_sha256: Digest
    policy_path: Path
    policy_sha256: Digest
    lint_report_path: Path | None
    lint_report_sha256: Digest | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        if self.root != self.root.resolve():
            raise ValueError("Findings-view freshness evidence requires a resolved project root")
        if (self.lint_report_path is None) != (self.lint_report_sha256 is None):
            raise ValueError("Findings-view lint evidence must include both path and digest")
        if self.configuration_sources.project.id != self.native.summary.project_id:
            raise ValueError("Findings-view freshness evidence must use one selected project")

    def verify(self) -> None:
        """Reject changes to any captured source used to build the view."""
        self.configuration_sources.require_current(self.root, label="Findings view export")
        self.native.verify()
        if (
            digest(self.native_summary_path) != self.native_summary_sha256
            or hashes(self.root, self.configuration_sources.config.source_roots)
            != self.source_hashes
        ):
            raise ValueError("Native summary or project source changed during review export")
        if (
            digest(self.manifest_path) != self.manifest_sha256
            or digest(self.policy_path) != self.policy_sha256
        ):
            raise ValueError("Project manifest or policy changed during review export")
        if (
            self.lint_report_path is not None
            and digest(self.lint_report_path) != self.lint_report_sha256
        ):
            raise ValueError("Design-lint snapshot changed during review export")
