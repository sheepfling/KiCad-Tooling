"""Capture and recheck the selected evidence used by verification history."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .project_source_identity import current_project_source_identity
from .source_state_models import CurrentProjectSourceIdentity
from .verification_history_evidence import (
    load_release,
    load_snapshot,
)
from .verification_history_models import HistoryReadiness, HistoryRelease
from .verification_history_readiness import load_readiness
from .verification_history_snapshot_models import SavedSnapshot


@dataclass(frozen=True, slots=True)
class VerificationHistoryFreshnessEvidence:
    """Inputs that must remain stable before a history receipt is published."""

    root: Path
    project_id: str
    baseline_path: Path
    candidate_path: Path
    baseline_release_path: Path | None
    candidate_release_path: Path | None
    baseline_readiness_path: Path | None
    candidate_readiness_path: Path | None
    source_identity: CurrentProjectSourceIdentity
    baseline_snapshot: SavedSnapshot
    candidate_snapshot: SavedSnapshot
    baseline_release: HistoryRelease
    candidate_release: HistoryRelease
    baseline_readiness: HistoryReadiness
    candidate_readiness: HistoryReadiness

    def verify(self) -> None:
        """Reject changes to project sources or selected historical evidence."""
        if current_project_source_identity(self.root, self.project_id) != self.source_identity:
            raise ValueError("Current project source changed during history export")
        for requested, saved in (
            (self.baseline_path, self.baseline_snapshot),
            (self.candidate_path, self.candidate_snapshot),
        ):
            if (
                load_snapshot(
                    self.root,
                    self.project_id,
                    requested,
                    self.source_identity,
                )
                != saved
            ):
                raise ValueError("Selected overview or receipt changed during history export")
        if (
            load_release(
                self.root,
                self.baseline_release_path,
                self.baseline_snapshot,
                self.project_id,
            )
            != self.baseline_release
            or load_release(
                self.root,
                self.candidate_release_path,
                self.candidate_snapshot,
                self.project_id,
            )
            != self.candidate_release
        ):
            raise ValueError("Selected release manifest or artifact changed during history export")
        if (
            load_readiness(
                self.root,
                self.baseline_readiness_path,
                self.baseline_snapshot,
                self.baseline_release,
            )
            != self.baseline_readiness
            or load_readiness(
                self.root,
                self.candidate_readiness_path,
                self.candidate_snapshot,
                self.candidate_release,
            )
            != self.candidate_readiness
        ):
            raise ValueError(
                "Selected release readiness receipt or input changed during history export"
            )
