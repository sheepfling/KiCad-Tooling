"""Build a source-bound timeline from explicitly ordered saved review snapshots."""

from __future__ import annotations

import hashlib
import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from uuid import uuid4

from ..git import run_git_text
from .artifact_access import read_regular_bytes
from .comparison_change import change_state
from .contracts import parse_model_text, write_model
from .project_source_identity import current_project_source_identity
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import CurrentProjectSourceIdentity, freeze_path_digest_inventory
from .verification_history_changes import (
    artifact_changes,
    check_changes,
    evidence_changes,
    evidence_inventory,
    finding_changes,
    source_changes,
)
from .verification_history_evidence import (
    load_release,
    load_snapshot,
)
from .verification_history_models import (
    HistoryReadiness,
    HistoryReadinessChange,
    HistoryRelease,
    readiness_issue_code_comparison_available,
    release_artifact_comparison_available,
)
from .verification_history_readiness import load_readiness
from .verification_history_snapshot_models import SavedSnapshot
from .verification_history_stages import stage_changes, stage_states
from .verification_timeline_html import render_verification_timeline
from .verification_timeline_models import (
    MAX_TIMELINE_POINTS,
    SourceAncestry,
    TimelinePoint,
    TimelinePointSelection,
    TimelineStageState,
    TimelineTransition,
    VerificationTimelineReport,
)


@dataclass(frozen=True, slots=True)
class _LoadedPoint:
    selection: TimelinePointSelection
    snapshot: SavedSnapshot
    release: HistoryRelease
    readiness: HistoryReadiness


@dataclass(frozen=True, slots=True)
class VerificationTimelineFreshnessEvidence:
    """Captured project and saved-point evidence held through timeline publication."""

    root: Path
    project_id: str
    source_identity: CurrentProjectSourceIdentity
    points: tuple[_LoadedPoint, ...]
    output_directory: Path
    staging_directory: Path

    def verify(self) -> None:
        """Recheck selected inputs and the exact staged report and rendered page."""
        if current_project_source_identity(self.root, self.project_id) != self.source_identity:
            raise ValueError("Current project source changed during timeline export")
        for item in self.points:
            selection = item.selection
            refreshed_snapshot = load_snapshot(
                self.root,
                self.project_id,
                Path(selection.overview),
                self.source_identity,
            )
            if refreshed_snapshot != item.snapshot:
                raise ValueError("Selected overview or evidence changed during timeline export")
            refreshed_release = load_release(
                self.root,
                None if selection.release is None else Path(selection.release),
                refreshed_snapshot,
                self.project_id,
            )
            if refreshed_release != item.release:
                raise ValueError(
                    "Selected release manifest or artifact changed during timeline export"
                )
            refreshed_readiness = load_readiness(
                self.root,
                None if selection.readiness is None else Path(selection.readiness),
                refreshed_snapshot,
                refreshed_release,
            )
            if refreshed_readiness != item.readiness:
                raise ValueError("Selected readiness receipt changed during timeline export")

        expected_report = _timeline_report(
            self.root, self.project_id, self.points, self.output_directory
        )
        expected_html = render_verification_timeline(self.root, expected_report).encode("utf-8")
        expected_report = expected_report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory(
                    {"index.html": hashlib.sha256(expected_html).hexdigest()}
                )
            }
        )
        staged_names = {path.name for path in self.staging_directory.iterdir()}
        if staged_names != {"index.html", "timeline.json"}:
            raise ValueError("Staged timeline contains missing or unreported files")
        page = read_regular_bytes(self.staging_directory / "index.html").content
        if page != expected_html:
            raise ValueError("Staged timeline page changed before publication")
        report_bytes = read_regular_bytes(self.staging_directory / "timeline.json").content
        report = parse_model_text(report_bytes.decode("utf-8"), VerificationTimelineReport)
        if report != expected_report:
            raise ValueError("Staged timeline report no longer matches its captured points")


def source_ancestry(root: Path, before: str | None, after: str | None) -> SourceAncestry:
    """Report ancestry only when Git proves it for the two retained commit IDs."""
    if not before or not after or before == "LOCAL_UNBOUND" or after == "LOCAL_UNBOUND":
        return "UNKNOWN"
    if not re.fullmatch(r"[a-f0-9]{40}", before) or not re.fullmatch(r"[a-f0-9]{40}", after):
        return "UNKNOWN"
    if before == after:
        return "SAME"
    try:
        result = run_git_text(
            root,
            "merge-base",
            "--is-ancestor",
            before,
            after,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "UNKNOWN"
    if result.returncode == 0:
        return "ANCESTOR"
    if result.returncode == 1:
        return "NOT_ANCESTOR"
    return "UNKNOWN"


def readiness_change(before: HistoryReadiness, after: HistoryReadiness) -> HistoryReadinessChange:
    available = readiness_issue_code_comparison_available(before, after)
    return HistoryReadinessChange(
        change=change_state(before.comparison_key, after.comparison_key),
        before=before,
        after=after,
        comparison_available=available,
        added_issue_codes=tuple(sorted(set(after.issue_codes) - set(before.issue_codes)))
        if available
        else (),
        removed_issue_codes=tuple(sorted(set(before.issue_codes) - set(after.issue_codes)))
        if available
        else (),
    )


def _point(selection: _LoadedPoint) -> TimelinePoint:
    return TimelinePoint(
        label=selection.selection.label,
        snapshot=selection.snapshot.identity,
        evidence=evidence_inventory(selection.snapshot),
        stages=tuple(
            TimelineStageState(name=name, status=status)
            for name, status in stage_states(selection.snapshot)
        ),
        release=selection.release,
        readiness=selection.readiness,
    )


def _transition(root: Path, before: _LoadedPoint, after: _LoadedPoint) -> TimelineTransition:
    return TimelineTransition(
        before=before.selection.label,
        after=after.selection.label,
        source_ancestry=source_ancestry(
            root, before.snapshot.identity.source_commit, after.snapshot.identity.source_commit
        ),
        source_changes=source_changes(before.snapshot, after.snapshot),
        evidence_changes=evidence_changes(before.snapshot, after.snapshot),
        check_changes=check_changes(before.snapshot, after.snapshot),
        stage_changes=stage_changes(before.snapshot, after.snapshot),
        finding_changes=finding_changes(before.snapshot, after.snapshot),
        artifact_changes=artifact_changes(before.release, after.release),
        artifact_comparison_available=release_artifact_comparison_available(
            before.release, after.release
        ),
        readiness_change=readiness_change(before.readiness, after.readiness),
    )


def _timeline_report(
    root: Path,
    project_id: str,
    loaded: tuple[_LoadedPoint, ...],
    output_directory: Path,
) -> VerificationTimelineReport:
    return VerificationTimelineReport(
        project_id=project_id,
        points=tuple(_point(item) for item in loaded),
        transitions=tuple(_transition(root, before, after) for before, after in pairwise(loaded)),
        output_directory=str(output_directory),
    )


def build_verification_timeline(
    root: Path,
    project_id: str,
    points: Sequence[TimelinePointSelection],
    *,
    output: Path | None = None,
) -> VerificationTimelineReport:
    """Create an ordered timeline without rerunning checks or inferring approval."""
    root = root.resolve()
    selections = tuple(points)
    if not 2 <= len(selections) <= MAX_TIMELINE_POINTS:
        raise ValueError(f"Select between 2 and {MAX_TIMELINE_POINTS} timeline points")
    labels = tuple(item.label for item in selections)
    if len(set(labels)) != len(labels):
        raise ValueError("Timeline point labels must be unique")

    source_identity = current_project_source_identity(root, project_id)
    loaded: list[_LoadedPoint] = []
    for selection in selections:
        snapshot = load_snapshot(
            root,
            project_id,
            Path(selection.overview),
            source_identity,
        )
        release = load_release(
            root,
            None if selection.release is None else Path(selection.release),
            snapshot,
            project_id,
        )
        readiness = load_readiness(
            root,
            None if selection.readiness is None else Path(selection.readiness),
            snapshot,
            release,
        )
        loaded.append(_LoadedPoint(selection, snapshot, release, readiness))

    selected_points = tuple(loaded)
    target = output or Path("build/verification-timeline") / f"{project_id}-{uuid4().hex[:12]}"

    def freshness_evidence(
        publication: StagedReceiptDirectory,
    ) -> VerificationTimelineFreshnessEvidence:
        return VerificationTimelineFreshnessEvidence(
            root=root,
            project_id=project_id,
            source_identity=source_identity,
            points=selected_points,
            output_directory=publication.output_directory,
            staging_directory=publication.staging_directory,
        )

    with staged_source_bound_receipt_from_factory(root, project_id, target, freshness_evidence) as (
        publication,
        _evidence,
    ):
        report = _timeline_report(root, project_id, selected_points, publication.output_directory)
        page = render_verification_timeline(root, report).encode("utf-8")
        (publication.staging_directory / "index.html").write_bytes(page)
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory(
                    {"index.html": hashlib.sha256(page).hexdigest()}
                )
            }
        )
        write_model(publication.staging_directory / "timeline.json", report)
    return report
