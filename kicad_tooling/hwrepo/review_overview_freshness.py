"""Bind review-overview publication to captured project and receipt evidence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .project_configuration_sources import ProjectConfigurationSources
from .project_source_hashes import hash_project_sources as hashes
from .review_overview_evidence import ReviewContext
from .review_overview_models import OverviewItem, OverviewKind
from .review_overview_receipts import inspect_receipt


@dataclass(frozen=True, slots=True)
class SelectedReviewOverviewReceipt:
    """One selected receipt and the overview assessment made from its captured bytes."""

    kind: OverviewKind
    path: Path
    item: OverviewItem


@dataclass(frozen=True, slots=True)
class ReviewOverviewFreshnessEvidence:
    """Project configuration, source inventory, and selected receipts for one export."""

    configuration_sources: ProjectConfigurationSources
    context: ReviewContext
    selected_receipts: tuple[SelectedReviewOverviewReceipt, ...]

    def __post_init__(self) -> None:
        if self.configuration_sources.project.id != self.context.project_id:
            raise ValueError("Review overview evidence must use one selected project")
        if self.configuration_sources.config != self.context.config:
            raise ValueError("Review overview evidence must use its captured project config")
        if (
            self.configuration_sources.toolchains_catalog_source
            != self.context.toolchains_catalog_source
        ):
            raise ValueError("Review overview evidence must use its captured toolchain catalog")
        object.__setattr__(self, "selected_receipts", tuple(self.selected_receipts))

    @property
    def root(self) -> Path:
        return self.context.root

    def verify(self) -> None:
        """Reject changes to project inputs or selected receipt assessments."""
        self.configuration_sources.require_current(
            self.context.root, label="Review overview project configuration"
        )
        current = hashes(self.context.root, self.context.config.source_roots)
        if current != self.context.source_hashes:
            raise ValueError("Project source or configuration changed during overview export")
        for selected in self.selected_receipts:
            if inspect_receipt(self.context, selected.kind, selected.path) != selected.item:
                raise ValueError(f"Selected {selected.kind} receipt changed during overview export")
