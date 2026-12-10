"""Compare saved project review snapshots without rerunning engineering checks."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from .comparison_change import change_state
from .contracts import write_model
from .evidence import digest
from .project_source_identity import current_project_source_identity
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import freeze_path_digest_inventory
from .verification_history_changes import (
    artifact_changes,
    check_changes,
    evidence_changes,
    finding_changes,
    source_changes,
)
from .verification_history_evidence import load_release, load_snapshot
from .verification_history_freshness import VerificationHistoryFreshnessEvidence
from .verification_history_html import render_verification_history
from .verification_history_models import (
    HistoryReadinessChange,
    HistoryReleaseApprovalChange,
    HistoryToolchainCatalogChange,
    VerificationHistoryReport,
    readiness_issue_code_comparison_available,
    release_artifact_comparison_available,
    release_manifest_comparison_available,
)
from .verification_history_readiness import load_readiness
from .verification_history_stages import stage_changes


def compare_verification_history(
    root: Path,
    project_id: str,
    baseline: Path,
    candidate: Path,
    *,
    baseline_release: Path | None = None,
    candidate_release: Path | None = None,
    baseline_readiness: Path | None = None,
    candidate_readiness: Path | None = None,
    output: Path | None = None,
) -> VerificationHistoryReport:
    """Retain two explicitly chosen history anchors and their check/finding deltas."""
    root = root.resolve()
    source_identity = current_project_source_identity(root, project_id)
    old = load_snapshot(
        root,
        project_id,
        baseline,
        source_identity,
    )
    new = load_snapshot(
        root,
        project_id,
        candidate,
        source_identity,
    )
    old_release = load_release(root, baseline_release, old, project_id)
    new_release = load_release(root, candidate_release, new, project_id)
    old_readiness = load_readiness(root, baseline_readiness, old, old_release)
    new_readiness = load_readiness(root, candidate_readiness, new, new_release)
    readiness_comparison_available = readiness_issue_code_comparison_available(
        old_readiness, new_readiness
    )
    release_approval_comparison_available = release_manifest_comparison_available(
        old_release, new_release
    )
    freshness = VerificationHistoryFreshnessEvidence(
        root=root,
        project_id=project_id,
        baseline_path=baseline,
        candidate_path=candidate,
        baseline_release_path=baseline_release,
        candidate_release_path=candidate_release,
        baseline_readiness_path=baseline_readiness,
        candidate_readiness_path=candidate_readiness,
        source_identity=source_identity,
        baseline_snapshot=old,
        candidate_snapshot=new,
        baseline_release=old_release,
        candidate_release=new_release,
        baseline_readiness=old_readiness,
        candidate_readiness=new_readiness,
    )
    freshness.verify()
    target = output or Path("build/verification-history") / f"{project_id}-{uuid4().hex[:12]}"
    with staged_source_bound_receipt(freshness, project_id, target) as publication:
        report = VerificationHistoryReport(
            schema_version="6",
            project_id=project_id,
            baseline=old.identity,
            candidate=new.identity,
            baseline_release=old_release,
            candidate_release=new_release,
            release_approval_change=HistoryReleaseApprovalChange(
                status_change=(
                    change_state(old_release.status, new_release.status)
                    if release_approval_comparison_available
                    else None
                ),
                approval_change=(
                    change_state(old_release.approval, new_release.approval)
                    if release_approval_comparison_available
                    else None
                ),
                before_status=old_release.status,
                after_status=new_release.status,
                before_approval=old_release.approval,
                after_approval=new_release.approval,
                comparison_available=release_approval_comparison_available,
            ),
            source_changes=source_changes(old, new),
            toolchains_catalog_change=HistoryToolchainCatalogChange(
                change=change_state(
                    old.identity.toolchains_catalog_source,
                    new.identity.toolchains_catalog_source,
                ),
                before_source=old.identity.toolchains_catalog_source,
                after_source=new.identity.toolchains_catalog_source,
                before_relation=old.identity.toolchains_catalog_relation,
                after_relation=new.identity.toolchains_catalog_relation,
            ),
            evidence_changes=evidence_changes(old, new),
            check_changes=check_changes(old, new),
            stage_changes=stage_changes(old, new),
            finding_changes=finding_changes(old, new),
            artifact_changes=artifact_changes(old_release, new_release),
            artifact_comparison_available=release_artifact_comparison_available(
                old_release, new_release
            ),
            readiness_change=HistoryReadinessChange(
                change=change_state(
                    old_readiness.comparison_key,
                    new_readiness.comparison_key,
                ),
                before=old_readiness,
                after=new_readiness,
                comparison_available=readiness_comparison_available,
                added_issue_codes=(
                    tuple(sorted(set(new_readiness.issue_codes) - set(old_readiness.issue_codes)))
                    if readiness_comparison_available
                    else ()
                ),
                removed_issue_codes=(
                    tuple(sorted(set(old_readiness.issue_codes) - set(new_readiness.issue_codes)))
                    if readiness_comparison_available
                    else ()
                ),
            ),
            output_directory=str(publication.output_directory),
        )
        html_path = publication.staging_directory / "index.html"
        html_path.write_text(render_verification_history(root, report), encoding="utf-8")
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory({"index.html": digest(html_path)})
            }
        )
        write_model(publication.staging_directory / "history.json", report)
    return report
