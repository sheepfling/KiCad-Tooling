"""Saved release reports distinguish computed checks from authored approvals."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.release_contract_models import (
    ReleaseApproval,
    ReleaseManifest,
    ReleaseStatus,
)
from kicad_tooling.hwrepo.release_readiness_view import capture_release_readiness
from kicad_tooling.hwrepo.verification_history import compare_verification_history
from kicad_tooling.hwrepo.verification_history_html import render_verification_history
from kicad_tooling.hwrepo.verification_history_models import (
    HistoryReadiness,
    HistoryReadinessChange,
)
from tests.mcp_parity_support import parity_workspace
from tests.verification_history_support import (
    commit_synthetic_source,
    verification_history_fixtures,
)


def _approved_manifest(path: Path) -> tuple[ReleaseManifest, ReleaseApproval]:
    manifest = read_model(path, ReleaseManifest)
    approval = ReleaseApproval(
        electrical_reviewer="Ada Reviewer",
        integrator="Casey Integrator",
        approved_at=date(2026, 11, 16),
        evidence=("drawing",),
    )
    approved = manifest.model_copy(update={"status": ReleaseStatus.APPROVED, "approval": approval})
    write_model(path, approved)
    return approved, approval


def test_saved_readiness_view_captures_manifest_authored_approval(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    commit_synthetic_source(root)
    _, _, _, manifest_path = verification_history_fixtures(root)
    manifest, approval = _approved_manifest(manifest_path)

    receipt = capture_release_readiness(
        root,
        manifest_path,
        Path("build/release-readiness-view/approval"),
        today=date(2026, 11, 16),
    )

    assert receipt.schema_version == "4"
    assert receipt.manifest_release_id == manifest.release_id
    assert receipt.manifest_status is ReleaseStatus.APPROVED
    assert receipt.approval == approval
    assert receipt.readiness.release_id == manifest.release_id
    page = (Path(receipt.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "Computed 2026-11-16:" in page
    assert "Manifest-authored release status: approved" in page
    assert "electrical reviewer Ada Reviewer" in page
    assert "integrator Casey Integrator" in page
    assert "Approval identity authentication: NOT_PROVIDED" in page


def test_history_compares_approval_separately_from_computed_readiness(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, baseline_release, candidate_release = verification_history_fixtures(root)
    _, approval = _approved_manifest(candidate_release)

    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=baseline_release,
        candidate_release=candidate_release,
    )

    approval_change = report.release_approval_change
    assert approval_change is not None
    assert approval_change.comparison_available is True
    assert approval_change.status_change == "CHANGED"
    assert approval_change.approval_change == "ADDED"
    assert approval_change.after_approval == approval
    assert report.readiness_change.after.status == "NOT_SELECTED"
    with_readiness = report.model_copy(
        update={
            "readiness_change": HistoryReadinessChange(
                change="CHANGED",
                before=HistoryReadiness(),
                after=HistoryReadiness(
                    receipt="build/release-readiness-view/approval/readiness.json",
                    release_id="review-candidate",
                    status="PASS",
                    integrity="CURRENT",
                ),
            )
        }
    )
    page = render_verification_history(root, with_readiness)
    assert "computed PASS" in page
    assert "Manifest-authored release status: approved" in page
    assert "CHANGED" in page and "ADDED" in page
    assert "electrical reviewer Ada Reviewer" in page
    assert "Approval identity authentication: NOT_PROVIDED" in page
