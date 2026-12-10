"""Recheck a saved verification summary's captured manifest for history."""

from __future__ import annotations

from pathlib import Path

from .artifact_access import capture_artifact_digest
from .contracts import repo_path
from .report_receipt_access import selected_report_receipt_path
from .review_overview_models import OverviewItem
from .verification_history_models import HistoryEvidence
from .verification_receipts import (
    VerificationOutputManifestReadState,
    inspect_verification_output_manifest,
)


def recheck_verification(
    root: Path, item: OverviewItem, record: HistoryEvidence
) -> HistoryEvidence:
    """Keep historical source differences separate from changed saved files."""
    if record.integrity != "CURRENT" or item.selected_path is None:
        return record

    def stale(reason: str) -> HistoryEvidence:
        return record.model_copy(update={"integrity": "STALE", "issues": (*record.issues, reason)})

    def unavailable(reason: str) -> HistoryEvidence:
        return record.model_copy(
            update={"integrity": "UNAVAILABLE", "issues": (*record.issues, reason)}
        )

    report_path = selected_report_receipt_path(root, Path(item.selected_path), "verification.json")
    manifest_path = repo_path(report_path.parent, "verification-artifacts.json")
    relative = manifest_path.relative_to(root).as_posix()
    recorded = tuple(link for link in item.links if link.path == relative)
    if not recorded and not item.source_hashes:
        return record  # Legacy overview: the selected summary hash is all it recorded.
    if len(recorded) != 1 or not item.source_hashes:
        return stale("Verification manifest binding is absent or ambiguous in the overview.")
    manifest_read = inspect_verification_output_manifest(
        report_path.parent, item.report_sha256 or ""
    )
    if manifest_read.status is VerificationOutputManifestReadState.UNAVAILABLE:
        return unavailable("Verification manifest could not be read reliably after the overview.")
    if manifest_read.status is VerificationOutputManifestReadState.INVALID:
        return stale("Verification manifest no longer validates against its summary.")
    if manifest_read.status is VerificationOutputManifestReadState.MISSING:
        return stale("Verification manifest is missing after the overview.")
    loaded = manifest_read.require_capture()
    if loaded.path != manifest_path:
        return stale("Verification manifest path differs from the selected overview.")
    if loaded.sha256 != recorded[0].sha256:
        return stale("Verification manifest changed after the overview.")
    manifest = loaded.manifest
    if not manifest.source_stable or dict(manifest.source_hashes) != dict(item.source_hashes):
        return stale("Verification input inventory differs from the captured overview.")
    if len(manifest.artifact_entries) > 2000:
        return stale("Verification output inventory exceeds the review limit.")
    for artifact in manifest.artifact_entries:
        path = repo_path(report_path.parent, artifact.path)
        try:
            actual = capture_artifact_digest(root, path).sha256
        except (OSError, ValueError):
            actual = None
        if actual != artifact.sha256:
            return stale(f"Verification output changed or is missing: {artifact.path}")
    for link in item.links:
        if link.path in {item.selected_path, relative}:
            continue
        path = Path(link.path)
        receipt_directory = Path(item.selected_path).parent
        if path.is_relative_to(receipt_directory):
            receipt_path = path.relative_to(receipt_directory).as_posix()
            if manifest.artifact_digest(receipt_path) != link.sha256:
                return stale(f"Verification output link differs from its manifest: {receipt_path}")
    return record
