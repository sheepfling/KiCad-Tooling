"""Recheck saved release readiness captures against selected history anchors."""

from __future__ import annotations

from pathlib import Path

from .artifact_access import capture_artifact_digest
from .contracts import repo_path
from .evidence import digest
from .release_readiness_view_models import ReleaseReadinessViewReport
from .report_receipt_access import (
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from .verification_history_models import HistoryReadiness, HistoryRelease
from .verification_history_snapshot_models import SavedSnapshot


def load_readiness(
    root: Path,
    requested: Path | None,
    snapshot: SavedSnapshot,
    release: HistoryRelease,
) -> HistoryReadiness:
    if requested is None:
        return HistoryReadiness()
    path = selected_report_receipt_path(root, requested, "readiness.json")
    relative = path.relative_to(root).as_posix()
    if not path.is_file():
        return HistoryReadiness(
            receipt=relative,
            status="MISSING",
            integrity="MISSING",
            issues=("Selected release readiness receipt is missing.",),
        )
    try:
        receipt = read_report_receipt(path, ReleaseReadinessViewReport)
        report = receipt.report
        checksum = receipt.sha256
    except (OSError, ValueError, TypeError) as exc:
        return HistoryReadiness(
            receipt=relative,
            status="UNAVAILABLE",
            integrity="UNAVAILABLE",
            issues=(f"Selected release readiness receipt is unavailable: {exc}",),
        )
    issues: list[str] = []
    has_stale_integrity_issue = False
    has_unavailable_integrity_issue = False

    def mark_stale(message: str) -> None:
        nonlocal has_stale_integrity_issue
        has_stale_integrity_issue = True
        issues.append(message)

    def mark_unavailable(message: str) -> None:
        nonlocal has_unavailable_integrity_issue
        has_unavailable_integrity_issue = True
        issues.append(message)

    if not bind_report_receipt_directory(root, report.output_directory, path.parent).matches:
        mark_stale("Receipt output directory differs from its selected location.")
    page = path.parent / "index.html"
    try:
        page_digest = capture_artifact_digest(root, page).sha256
    except (OSError, ValueError):
        page_digest = None
    recorded_page_digest = report.artifacts_sha256.get("index.html")
    page_digest_unavailable = page_digest is not None and recorded_page_digest is None
    if page_digest is None or (
        recorded_page_digest is not None and page_digest != recorded_page_digest
    ):
        mark_stale("Readiness page is missing or changed.")
    elif page_digest_unavailable:
        mark_unavailable("Readiness page digest was not recorded; page freshness is unavailable.")
    if not report.source_stable:
        mark_stale("Checkout inputs changed while the readiness check ran.")
    if not report.dependency_inventory_complete:
        mark_stale("Readiness capture could not enumerate every selected evidence report artifact.")
    if report.evidence_references_match is False:
        mark_stale("Readiness evidence references do not match their captured report bytes.")
    if report.report_artifact_digests_match is False:
        mark_stale("A report-declared artifact digest does not match the captured artifact.")
    snapshot_commit = snapshot.identity.git_commit_value
    source_commit_binding_unavailable = snapshot_commit is None
    if source_commit_binding_unavailable:
        mark_unavailable(
            "Selected native snapshot has no Git commit hash to bind this readiness receipt."
        )
    elif report.source_commit != snapshot_commit:
        mark_stale("Readiness source commit differs from the selected native snapshot.")
    if any(
        report.source_hashes.get(name) != sha
        for name, sha in snapshot.identity.source_hashes.items()
    ):
        mark_stale("Readiness source inventory differs from the selected overview.")
    if release.manifest is None:
        mark_unavailable("No release manifest was selected to bind the readiness receipt.")
    elif release.manifest != report.manifest:
        mark_stale("Readiness manifest differs from the selected release manifest.")
    elif release.status == "MISSING":
        mark_unavailable("Selected release manifest is missing; readiness binding is unavailable.")
    elif release.status in {"NOT_SELECTED", "UNAVAILABLE"} or release.manifest_sha256 is None:
        mark_unavailable(
            "Selected release manifest could not be read; readiness binding is unavailable."
        )
    else:
        if release.manifest_sha256 != report.manifest_sha256:
            mark_stale("Selected release manifest bytes differ from the readiness check.")
        if report.schema_version in {"3", "4"}:
            if report.manifest_status is None or release.status != report.manifest_status:
                mark_stale("Saved manifest status differs from the selected release manifest.")
            if release.approval != report.approval:
                mark_stale("Saved named approval differs from the selected release manifest.")
        if report.schema_version == "4" and release.release_id != report.manifest_release_id:
            mark_stale("Saved manifest release ID differs from the selected release manifest.")
        if release.release_id != report.readiness.release_id:
            mark_stale("Readiness release ID differs from the selected release manifest.")
    for name, recorded in sorted(report.declared_files_sha256.items()):
        try:
            selected = repo_path(root, name)
            current = digest(selected) if selected.is_file() else None
        except (OSError, ValueError):
            current = None
        if current != recorded:
            mark_stale(f"Declared release input changed or is missing: {name}")
    integrity = (
        "STALE"
        if has_stale_integrity_issue
        else "UNAVAILABLE"
        if has_unavailable_integrity_issue
        else "CURRENT"
    )
    return HistoryReadiness(
        receipt=relative,
        receipt_sha256=checksum,
        release_id=report.readiness.release_id,
        checked_on=report.checked_on.isoformat(),
        source_stable=report.source_stable,
        artifact_enumeration_complete=report.dependency_inventory_complete,
        evidence_references_match=report.evidence_references_match,
        report_artifact_digests_match=report.report_artifact_digests_match,
        status=report.readiness.status,
        integrity=integrity,
        issue_codes=tuple(sorted({issue.code for issue in report.readiness.issues})),
        issues=tuple(issues),
    )
