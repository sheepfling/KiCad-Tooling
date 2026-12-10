"""Saved revision anchors keep check, finding, source, and artifact states distinct."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import verification_history_verification
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import ReleaseManifest
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.project_verification_report_models import ProjectVerificationReport
from kicad_tooling.hwrepo.repository import checkout_input_hashes
from kicad_tooling.hwrepo.review_overview_models import (
    OverviewItem,
    OverviewLink,
    ReviewOverviewReport,
)
from kicad_tooling.hwrepo.verification_history import compare_verification_history
from kicad_tooling.hwrepo.verification_history_models import (
    HistoryEvidence,
    HistoryReadiness,
    HistoryReadinessChange,
    VerificationHistoryReport,
)
from kicad_tooling.hwrepo.verification_history_verification import recheck_verification
from kicad_tooling.hwrepo.verification_receipts import (
    VerificationOutputManifestRead,
    VerificationOutputManifestReadState,
    save_verification_output_manifest,
)
from tests.mcp_parity_support import parity_workspace
from tests.verification_history_support import (
    MANIFEST,
    add_verification,
    verification_history_fixtures,
)

pytestmark = pytest.mark.template_checkout


def _bind_verification(root: Path, overview_path: Path, receipt: Path) -> None:
    directory = receipt.parent
    (directory / "verification.txt").write_text("Recorded outcome\n", encoding="utf-8")
    (directory / "run.json").write_text("{}\n", encoding="utf-8")
    (directory / "events.log").write_text("verification complete\n", encoding="utf-8")
    manifest = save_verification_output_manifest(root, directory, checkout_input_hashes(root))
    manifest_path = directory / "verification-artifacts.json"
    overview = read_model(overview_path, ReviewOverviewReport)
    items = tuple(
        item.model_copy(
            update={
                "freshness": "CURRENT",
                "source_hashes": dict(manifest.source_hashes),
                "links": (
                    OverviewLink(
                        label="Verification hash manifest",
                        path=manifest_path.relative_to(root).as_posix(),
                        sha256=digest(manifest_path),
                        receipt_bound=False,
                    ),
                ),
            }
        )
        if item.kind == "verification"
        else item
        for item in overview.items
    )
    write_model(overview_path, overview.model_copy(update={"items": items}))


def test_cross_revision_checks_findings_and_release_artifacts(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, old_release, new_release = verification_history_fixtures(root)
    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=old_release,
        candidate_release=new_release,
        output=Path("build/verification-history/compare"),
    )
    assert report.baseline.source_relation == "HISTORICAL"
    assert report.candidate.source_relation == "CURRENT"
    assert report.baseline.toolchains_catalog_relation == "CURRENT"
    assert report.candidate.toolchains_catalog_relation == "CURRENT"
    assert report.toolchains_catalog_change.change == "UNCHANGED"
    assert (
        report.toolchains_catalog_change.before_source == report.baseline.toolchains_catalog_source
    )
    assert report.baseline.source_fingerprint != report.candidate.source_fingerprint
    assert len([item for item in report.source_changes if item.change == "CHANGED"]) == 1
    checks = {item.name: (item.before, item.after) for item in report.check_changes}
    assert checks["erc"] == ("FAIL", "PASS")
    assert checks["drc"] == ("PASS", "NOT_RUN")
    assert report.finding_changes[0].change == "CHANGED_FINGERPRINT"
    assert "net" in report.finding_changes[0].explanation
    assert report.baseline_release.source_relation == "MATCHED"
    assert report.candidate_release.source_relation == "MATCHED"
    assert report.artifact_changes[0].before is not None
    assert report.artifact_changes[0].after is not None
    assert report.artifact_changes[0].before.integrity == "STALE"
    assert report.artifact_changes[0].after.integrity == "CURRENT"
    assert not report.build_authorized
    output = Path(report.output_directory)
    assert read_model(output / "history.json", VerificationHistoryReport) == report
    assert digest(output / "index.html") == report.artifacts_sha256["index.html"]
    with pytest.raises(TypeError):
        report.artifacts_sha256["other.html"] = "0" * 64  # type: ignore[index]
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "HISTORICAL does not apply to the live source" in html
    assert "CHANGED_FINGERPRINT" in html and "STALE" in html


def test_history_keeps_toolchain_catalog_provenance_separate_from_project_sources(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)

    captured_catalog = capture_project_configuration_by_id(
        root,
        "controller",
    ).toolchains_catalog_source
    catalog_path = root / captured_catalog.path
    catalog_path.write_bytes(catalog_path.read_bytes() + b"\n")

    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        output=Path("build/verification-history/catalog-historical"),
    )

    assert report.baseline.source_relation == "HISTORICAL"
    assert report.candidate.source_relation == "CURRENT"
    assert report.baseline.toolchains_catalog_relation == "HISTORICAL"
    assert report.candidate.toolchains_catalog_relation == "HISTORICAL"
    assert report.baseline.toolchains_catalog_source == captured_catalog
    assert report.toolchains_catalog_change.change == "UNCHANGED"
    native = next(change for change in report.evidence_changes if change.kind == "native")
    assert native.before.integrity == "CURRENT"
    assert native.after.integrity == "CURRENT"


def test_history_marks_legacy_overview_without_catalog_identity_unknown(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    saved = read_model(baseline, ReviewOverviewReport)
    write_model(baseline, saved.model_copy(update={"toolchains_catalog_source": None}))

    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        output=Path("build/verification-history/legacy-catalog-unknown"),
    )

    assert report.baseline.toolchains_catalog_relation == "UNKNOWN"
    assert report.baseline.toolchains_catalog_source is None
    assert report.toolchains_catalog_change.change == "ADDED"
    native = next(change for change in report.evidence_changes if change.kind == "native")
    assert native.before.integrity == "STALE"
    assert report.baseline.source_relation == "HISTORICAL"
    assert report.candidate.source_relation == "CURRENT"


def test_missing_findings_do_not_look_resolved(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    old = read_model(baseline, ReviewOverviewReport)
    selected = next(item for item in old.items if item.kind == "findings")
    assert selected.selected_path is not None
    (root / selected.selected_path).unlink()
    report = compare_verification_history(root, "controller", baseline, candidate)
    evidence = next(item for item in report.evidence_changes if item.kind == "findings")
    assert evidence.before.integrity == "MISSING"
    assert evidence.after.integrity == "CURRENT"
    assert not report.finding_changes


def test_changed_native_receipt_is_stale_instead_of_passed(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    old = read_model(baseline, ReviewOverviewReport)
    selected = next(item for item in old.items if item.kind == "native")
    assert selected.selected_path is not None
    path = root / selected.selected_path
    path.write_text(path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    report = compare_verification_history(root, "controller", baseline, candidate)
    check = next(item for item in report.check_changes if item.name == "erc")
    assert check.before == "STALE" and check.after == "PASS"


def test_verification_stage_history_keeps_not_run_missing_and_stale_distinct(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    old_receipt = add_verification(root, baseline, status="FAIL", with_native=True)
    new_receipt = add_verification(root, candidate, status="PASS", with_native=False)
    report = compare_verification_history(root, "controller", baseline, candidate)
    stages = {item.name: item for item in report.stage_changes}
    assert (stages["verification"].before, stages["verification"].after) == ("FAIL", "PASS")
    assert (stages["native"].before, stages["native"].after) == ("FAIL", "NOT_RUN")
    assert stages["electrical"].change == "UNCHANGED"
    assert "Verification stages" in (Path(report.output_directory) / "index.html").read_text()

    old_receipt.write_text(old_receipt.read_text() + " ", encoding="utf-8")
    new_receipt.unlink()
    changed = compare_verification_history(root, "controller", baseline, candidate)
    stages = {item.name: item for item in changed.stage_changes}
    assert (stages["verification"].before, stages["verification"].after) == (
        "STALE",
        "MISSING",
    )
    assert (stages["native"].before, stages["native"].after) == ("STALE", "MISSING")


def test_verification_history_rejects_another_project_even_with_matching_hash(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    receipt = add_verification(root, baseline, status="PASS", with_native=False)
    saved = read_model(receipt, ProjectVerificationReport)
    write_model(receipt, saved.model_copy(update={"project_id": "another-project"}))
    overview = read_model(baseline, ReviewOverviewReport)
    items = tuple(
        item.model_copy(update={"report_sha256": digest(receipt)})
        if item.kind == "verification"
        else item
        for item in overview.items
    )
    write_model(baseline, overview.model_copy(update={"items": items}))
    report = compare_verification_history(root, "controller", baseline, candidate)
    stage = next(item for item in report.stage_changes if item.name == "verification")
    assert (stage.before, stage.after) == ("STALE", "NOT_RUN")


def test_history_rechecks_bound_verification_manifest_and_stage_outputs(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    receipt = add_verification(root, baseline, status="FAIL", with_native=True)
    nested_native = receipt.parent / "native/controller/summary.json"
    nested_native.parent.mkdir(parents=True)
    nested_native.write_text('{"stage":"native"}\n', encoding="utf-8")
    _bind_verification(root, baseline, receipt)
    first = compare_verification_history(root, "controller", baseline, candidate)
    item = next(entry for entry in first.evidence_changes if entry.kind == "verification")
    assert item.before.integrity == "CURRENT"
    assert first.baseline.source_relation == "HISTORICAL"
    assert first.stage_changes[0].before == "FAIL"

    source = root / MANIFEST
    original_source = source.read_text(encoding="utf-8")
    source.write_text(original_source + "\n", encoding="utf-8")
    historical = compare_verification_history(root, "controller", baseline, candidate)
    evidence = next(entry for entry in historical.evidence_changes if entry.kind == "verification")
    assert evidence.before.integrity == "CURRENT"
    assert historical.candidate.source_relation == "HISTORICAL"
    source.write_text(original_source, encoding="utf-8")

    stage = receipt.parent / "verification.txt"
    original = stage.read_text(encoding="utf-8")
    stage.write_text(original + "changed\n", encoding="utf-8")
    changed = compare_verification_history(root, "controller", baseline, candidate)
    assert changed.stage_changes[0].before == "STALE"
    evidence = next(entry for entry in changed.evidence_changes if entry.kind == "verification")
    assert any("verification.txt" in issue for issue in evidence.before.issues)
    stage.write_text(original, encoding="utf-8")

    native_original = nested_native.read_text(encoding="utf-8")
    nested_native.write_text(native_original + "changed\n", encoding="utf-8")
    changed_nested = compare_verification_history(root, "controller", baseline, candidate)
    nested_evidence = next(
        entry for entry in changed_nested.evidence_changes if entry.kind == "verification"
    )
    assert nested_evidence.before.integrity == "STALE"
    assert any("native/controller/summary.json" in issue for issue in nested_evidence.before.issues)
    nested_native.write_text(native_original, encoding="utf-8")

    runtime_receipt = receipt.parent / "runtime-environment.json"
    runtime_original = runtime_receipt.read_text(encoding="utf-8")
    runtime_receipt.write_text(runtime_original + " ", encoding="utf-8")
    changed_runtime = compare_verification_history(root, "controller", baseline, candidate)
    runtime_evidence = next(
        entry for entry in changed_runtime.evidence_changes if entry.kind == "verification"
    )
    assert runtime_evidence.before.integrity == "STALE"
    assert any("runtime-environment.json" in issue for issue in runtime_evidence.before.issues)
    runtime_receipt.write_text(runtime_original, encoding="utf-8")

    manifest_path = receipt.parent / "verification-artifacts.json"
    manifest_text = manifest_path.read_text(encoding="utf-8")
    manifest_path.write_text(manifest_text + " ", encoding="utf-8")
    changed = compare_verification_history(root, "controller", baseline, candidate)
    assert changed.stage_changes[0].before == "STALE"
    manifest_path.write_text(manifest_text, encoding="utf-8")

    saved_overview = read_model(baseline, ReviewOverviewReport)
    items = tuple(
        entry.model_copy(update={"source_hashes": {MANIFEST: "0" * 64}})
        if entry.kind == "verification"
        else entry
        for entry in saved_overview.items
    )
    write_model(baseline, saved_overview.model_copy(update={"items": items}))
    mismatched = compare_verification_history(root, "controller", baseline, candidate)
    assert mismatched.stage_changes[0].before == "STALE"
    write_model(baseline, saved_overview)

    manifest_path.unlink()
    missing = compare_verification_history(root, "controller", baseline, candidate)
    assert missing.stage_changes[0].before == "STALE"


def test_unavailable_manifest_keeps_history_integrity_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "checkout"
    receipt_directory = root / "build/verify/run-1"
    receipt_directory.mkdir(parents=True)
    receipt = receipt_directory / "verification.json"
    receipt.write_text("{}\n", encoding="utf-8")
    relative_receipt = receipt.relative_to(root).as_posix()
    manifest_path = (receipt_directory / "verification-artifacts.json").relative_to(root).as_posix()
    item = OverviewItem(
        kind="verification",
        selected_path=relative_receipt,
        status="PASS",
        freshness="CURRENT",
        report_sha256="a" * 64,
        source_hashes={"projects/demo/project.json": "b" * 64},
        links=(
            OverviewLink(
                label="Verification hash manifest",
                path=manifest_path,
                sha256="c" * 64,
                receipt_bound=False,
            ),
        ),
    )
    record = HistoryEvidence(
        kind="verification",
        selected_path=relative_receipt,
        status="PASS",
        captured_freshness="CURRENT",
        integrity="CURRENT",
        report_sha256="a" * 64,
    )
    with monkeypatch.context() as scoped_patch:

        def unavailable_manifest_read(*_args: object) -> VerificationOutputManifestRead:
            return VerificationOutputManifestRead(
                status=VerificationOutputManifestReadState.UNAVAILABLE,
                detail="fixture unavailable",
            )

        scoped_patch.setattr(
            verification_history_verification,
            "inspect_verification_output_manifest",
            unavailable_manifest_read,
        )
        evidence = recheck_verification(root, item, record)

    assert evidence.integrity == "UNAVAILABLE"
    assert "could not be read reliably" in evidence.issues[-1]

    missing = recheck_verification(root, item, record)
    assert missing.integrity == "STALE"
    assert "manifest is missing after the overview" in missing.issues[-1]


def test_release_commit_mismatch_is_explicit(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, old_release, _ = verification_history_fixtures(root)
    report = compare_verification_history(
        root, "controller", baseline, candidate, candidate_release=old_release
    )
    assert report.candidate_release.source_relation == "MISMATCH"
    assert report.candidate_release.issues
    assert report.baseline_release.status == "NOT_SELECTED"


def test_missing_or_unscoped_release_manifest_cannot_bind_a_revision(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, selected = verification_history_fixtures(root)
    missing = root / "releases/missing.json"
    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=missing,
        candidate_release=selected,
    )
    assert report.baseline_release.status == "MISSING"
    assert report.baseline_release.source_relation == "UNKNOWN"
    manifest = read_model(selected, ReleaseManifest)
    write_model(selected, manifest.model_copy(update={"projects": ("other-project",)}))
    unscoped = compare_verification_history(
        root, "controller", baseline, candidate, candidate_release=selected
    )
    assert unscoped.candidate_release.source_relation == "UNKNOWN"
    assert any("does not explicitly select" in issue for issue in unscoped.candidate_release.issues)


def test_readiness_issue_code_comparison_requires_current_receipts() -> None:
    with pytest.raises(ValidationError, match="requires two current receipts"):
        HistoryReadinessChange(
            change="UNCHANGED",
            before=HistoryReadiness(integrity="STALE", issue_codes=("R-OLD",)),
            after=HistoryReadiness(integrity="CURRENT", issue_codes=("R-NEW",)),
            comparison_available=True,
            added_issue_codes=("R-NEW",),
            removed_issue_codes=("R-OLD",),
        )


def test_readiness_issue_code_deltas_match_current_receipts() -> None:
    before = HistoryReadiness(
        receipt="build/readiness/before.json",
        integrity="CURRENT",
        source_stable=True,
        artifact_enumeration_complete=True,
        evidence_references_match=True,
        report_artifact_digests_match=True,
        issue_codes=("R-OLD", "R-SAME"),
    )
    after = HistoryReadiness(
        receipt="build/readiness/after.json",
        integrity="CURRENT",
        source_stable=True,
        artifact_enumeration_complete=True,
        evidence_references_match=True,
        report_artifact_digests_match=True,
        issue_codes=("R-NEW", "R-SAME"),
    )
    comparison = HistoryReadinessChange(
        change="CHANGED",
        before=before,
        after=after,
        comparison_available=True,
        added_issue_codes=("R-NEW",),
        removed_issue_codes=("R-OLD",),
    )
    assert comparison.comparison_available

    with pytest.raises(ValidationError, match="must match the retained receipts"):
        HistoryReadinessChange(
            change="CHANGED",
            before=before,
            after=after,
            comparison_available=True,
            added_issue_codes=(),
            removed_issue_codes=("R-OLD",),
        )


def test_legacy_unavailable_readiness_comparison_remains_readable() -> None:
    comparison = HistoryReadinessChange(
        change="UNCHANGED",
        before=HistoryReadiness(integrity="CURRENT", issue_codes=("R-SAME",)),
        after=HistoryReadiness(integrity="CURRENT", issue_codes=("R-SAME",)),
    )
    assert not comparison.comparison_available
    assert comparison.added_issue_codes == ()
    assert comparison.removed_issue_codes == ()
