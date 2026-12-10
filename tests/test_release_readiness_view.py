"""Saved release checks remain linked to captured source and declared files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from kicad_tooling.git import git_output
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    EvidenceFile,
    ReleaseEvidence,
    ReleaseManifest,
    ValidationSummary,
)
from kicad_tooling.hwrepo.release_readiness_view import capture_release_readiness
from kicad_tooling.hwrepo.release_readiness_view_models import ReleaseReadinessViewReport
from kicad_tooling.hwrepo.verification_history import compare_verification_history
from kicad_tooling.hwrepo.verification_history_html import render_verification_history
from kicad_tooling.hwrepo.verification_history_models import (
    HistoryReadinessChange,
    readiness_issue_code_comparison_blockers,
)
from tests.mcp_parity_support import parity_workspace
from tests.release_readiness_view_support import _matching_overview, _release

pytestmark = pytest.mark.template_checkout


def _nested_native_manifest(
    root: Path,
    *,
    report_artifact_digest_matches: bool,
    portable_reference_matches: bool,
) -> tuple[Path, Path]:
    manifest_path = _release(root)
    native_dir = root / "build/native/readiness"
    native_dir.mkdir(parents=True)
    artifact = native_dir / "erc.json"
    artifact.write_text("captured", encoding="utf-8")
    portable = root / "build/portable/summary.json"
    portable.parent.mkdir(parents=True)
    portable.write_text("{}", encoding="utf-8")
    summary = native_dir / "summary.json"
    write_model(
        summary,
        ValidationSummary(
            timestamp_utc="2026-10-30T00:00:00Z",
            checked_commit=git_output(root, "rev-parse", "HEAD"),
            checks={},
            status="FAIL",
            artifacts_sha256={
                "erc.json": digest(artifact) if report_artifact_digest_matches else "0" * 64
            },
        ),
    )
    manifest = read_model(manifest_path, ReleaseManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "evidence": ReleaseEvidence(
                    portable=EvidenceFile(
                        path=portable.relative_to(root).as_posix(),
                        sha256=digest(portable) if portable_reference_matches else "1" * 64,
                    ),
                    native={
                        "controller": EvidenceFile(
                            path=summary.relative_to(root).as_posix(), sha256=digest(summary)
                        )
                    },
                )
            }
        ),
    )
    return manifest_path, artifact


def test_capture_links_computed_result_to_source_and_declared_artifact(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest = _release(root)
    receipt = capture_release_readiness(root, manifest, Path("build/release-readiness-view/test"))
    assert receipt.source_stable
    assert receipt.schema_version == "4"
    assert receipt.manifest_release_id == "readiness"
    assert receipt.dependency_inventory_complete
    assert receipt.evidence_references_match is True
    assert receipt.report_artifact_digests_match is True
    assert receipt.manifest_sha256 == digest(manifest)
    assert receipt.readiness.status == "FAIL"  # No retained native or portable release evidence.
    assert receipt.declared_files_sha256["build/release-artifacts/drawing.txt"]
    assert (
        digest(Path(receipt.output_directory) / "index.html")
        == receipt.artifacts_sha256["index.html"]
    )
    assert "RELEASE_EVIDENCE" in (issue.code for issue in receipt.readiness.issues)


def test_schema4_rejects_readiness_for_a_different_manifest_release_id(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest_path = _release(root)
    receipt = capture_release_readiness(root, manifest_path)
    payload = receipt.model_dump(mode="python")
    payload["schema_version"] = "4"
    payload["manifest_release_id"] = "readiness"
    payload["readiness"]["release_id"] = "forged-release"

    with pytest.raises(ValueError, match="Readiness release ID must match manifest release ID"):
        ReleaseReadinessViewReport.model_validate(payload)


def test_missing_declared_file_stays_explicit_in_complete_inventory(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest = _release(root)
    artifact = root / "build/release-artifacts/drawing.txt"
    artifact.unlink()

    receipt = capture_release_readiness(root, manifest)

    assert receipt.source_stable
    assert receipt.dependency_inventory_complete
    assert receipt.report_artifact_digests_match is True
    assert receipt.declared_files_sha256[artifact.relative_to(root).as_posix()] is None


def test_unreadable_nested_report_marks_artifact_enumeration_incomplete(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest_path = _release(root)
    native_report = root / "build/native/readiness/summary.json"
    native_report.parent.mkdir(parents=True)
    native_report.write_text("not-json", encoding="utf-8")
    manifest = read_model(manifest_path, ReleaseManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "evidence": ReleaseEvidence(
                    portable=EvidenceFile(path="build/portable/missing.json", sha256="0" * 64),
                    native={
                        "controller": EvidenceFile(
                            path=native_report.relative_to(root).as_posix(),
                            sha256=digest(native_report),
                        )
                    },
                )
            }
        ),
    )

    receipt = capture_release_readiness(root, manifest_path)

    assert not receipt.dependency_inventory_complete
    assert receipt.evidence_references_match is False
    assert receipt.report_artifact_digests_match is None
    assert receipt.declared_files_sha256[native_report.relative_to(root).as_posix()]
    assert receipt.declared_files_sha256["build/portable/missing.json"] is None


def test_readiness_report_hash_indexes_are_immutable_and_serialize_as_mappings(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest = _release(root)
    receipt = capture_release_readiness(root, manifest)
    source_hashes = cast(dict[str, str], receipt.source_hashes)
    declared_hashes = cast(dict[str, str | None], receipt.declared_files_sha256)
    artifact_hashes = cast(dict[str, str], receipt.artifacts_sha256)

    with pytest.raises(TypeError):
        source_hashes["new-source"] = "0" * 64
    with pytest.raises(TypeError):
        declared_hashes["new-dependency"] = "0" * 64
    with pytest.raises(TypeError):
        artifact_hashes["new-artifact"] = "0" * 64

    serialized = receipt.model_dump(mode="json")
    assert isinstance(serialized["source_hashes"], dict)
    assert isinstance(serialized["declared_files_sha256"], dict)
    assert isinstance(serialized["artifacts_sha256"], dict)
    legacy = {
        key: value
        for key, value in serialized.items()
        if key
        not in {
            "evidence_references_match",
            "report_artifact_digests_match",
            "manifest_status",
            "approval",
            "approval_identity_authentication",
        }
    }
    legacy["schema_version"] = "1"
    restored_legacy = ReleaseReadinessViewReport.model_validate_json(json.dumps(legacy))
    assert restored_legacy.evidence_references_match is None
    assert restored_legacy.report_artifact_digests_match is None
    schema3 = receipt.model_dump(mode="python")
    schema3.pop("manifest_release_id")
    schema3["schema_version"] = "3"
    restored_schema3 = ReleaseReadinessViewReport.model_validate(schema3)
    assert restored_schema3.manifest_status is receipt.manifest_status


def test_capture_includes_nested_native_artifact_hashes(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest_path = _release(root)
    native_dir = root / "build/native/readiness"
    native_dir.mkdir(parents=True)
    artifact = native_dir / "erc.json"
    artifact.write_text("{}", encoding="utf-8")
    summary = native_dir / "summary.json"
    write_model(
        summary,
        ValidationSummary(
            timestamp_utc="2026-10-30T00:00:00Z",
            checked_commit=git_output(root, "rev-parse", "HEAD"),
            checks={},
            status="FAIL",
            artifacts_sha256={"erc.json": digest(artifact)},
        ),
    )
    manifest = read_model(manifest_path, ReleaseManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "evidence": ReleaseEvidence(
                    portable=EvidenceFile(path="build/portable/missing.json", sha256="0" * 64),
                    native={
                        "controller": EvidenceFile(
                            path=summary.relative_to(root).as_posix(), sha256=digest(summary)
                        )
                    },
                )
            }
        ),
    )
    receipt = capture_release_readiness(root, manifest_path)
    assert receipt.dependency_inventory_complete
    assert receipt.evidence_references_match is False  # Portable reference is missing.
    assert receipt.report_artifact_digests_match is True
    assert receipt.declared_files_sha256[artifact.relative_to(root).as_posix()] == digest(artifact)
    overview = _matching_overview(root, "nested-artifact")
    selected = Path(receipt.output_directory) / "readiness.json"
    artifact.write_text("changed", encoding="utf-8")
    changed = compare_verification_history(
        root,
        "controller",
        overview,
        overview,
        baseline_release=manifest_path,
        candidate_release=manifest_path,
        baseline_readiness=selected,
        candidate_readiness=selected,
    )
    assert changed.readiness_change.before.integrity == "STALE"
    assert not changed.readiness_change.comparison_available


def test_readiness_records_stable_report_artifact_digest_mismatch(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest_path, artifact = _nested_native_manifest(
        root,
        report_artifact_digest_matches=False,
        portable_reference_matches=True,
    )

    receipt = capture_release_readiness(root, manifest_path)

    assert receipt.source_stable
    assert receipt.dependency_inventory_complete
    assert receipt.evidence_references_match is True
    assert receipt.report_artifact_digests_match is False
    assert receipt.declared_files_sha256[artifact.relative_to(root).as_posix()] == digest(artifact)
    html = (Path(receipt.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "source stable: true" in html
    assert "evidence references match: true" in html
    assert "report artifact digests match: false" in html


def test_readiness_records_stable_evidence_reference_mismatch(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest_path, artifact = _nested_native_manifest(
        root,
        report_artifact_digest_matches=True,
        portable_reference_matches=False,
    )

    receipt = capture_release_readiness(root, manifest_path)

    assert receipt.source_stable
    assert receipt.dependency_inventory_complete
    assert receipt.evidence_references_match is False
    assert receipt.report_artifact_digests_match is True
    assert receipt.declared_files_sha256[artifact.relative_to(root).as_posix()] == digest(artifact)


def test_history_compares_saved_readiness_and_marks_changed_input_stale(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest = _release(root)
    baseline = _matching_overview(root, "readiness-before")
    candidate = _matching_overview(root, "readiness-after")
    saved = capture_release_readiness(root, manifest, Path("build/release-readiness-view/saved"))
    selected = Path(saved.output_directory) / "readiness.json"
    comparison = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=manifest,
        candidate_release=manifest,
        baseline_readiness=selected,
        candidate_readiness=selected,
    )
    assert comparison.readiness_change.before.integrity == "CURRENT"
    assert comparison.readiness_change.before.source_stable is True
    assert comparison.readiness_change.before.artifact_enumeration_complete is True
    assert comparison.readiness_change.before.evidence_references_match is True
    assert comparison.readiness_change.before.report_artifact_digests_match is True
    assert comparison.readiness_change.after.status == "FAIL"
    assert comparison.readiness_change.comparison_available
    history_html = (Path(comparison.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "evidence references match: passed" in history_html
    assert "report artifact digests match: passed" in history_html
    artifact = root / "build/release-artifacts/drawing.txt"
    artifact.write_text("changed drawing", encoding="utf-8")
    changed = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=manifest,
        candidate_release=manifest,
        baseline_readiness=selected,
        candidate_readiness=selected,
    )
    assert changed.readiness_change.before.integrity == "STALE"
    assert changed.readiness_change.before.report_artifact_digests_match is True
    assert not changed.readiness_change.comparison_available
    assert changed.readiness_change.removed_issue_codes == ()
    assert any(
        "Declared release input changed" in issue
        for issue in changed.readiness_change.before.issues
    )
    missing = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=manifest,
        baseline_readiness=Path("build/release-readiness-view/missing/readiness.json"),
        candidate_release=manifest,
        candidate_readiness=selected,
    )
    assert missing.readiness_change.before.integrity == "MISSING"
    assert not missing.readiness_change.comparison_available


def test_legacy_readiness_checks_do_not_enable_issue_code_comparison(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest = _release(root)
    overview = _matching_overview(root, "legacy-readiness")
    saved = capture_release_readiness(root, manifest, Path("build/release-readiness-view/legacy"))
    selected = Path(saved.output_directory) / "readiness.json"
    payload = json.loads(selected.read_text(encoding="utf-8"))
    payload["schema_version"] = "1"
    for field in ("evidence_references_match", "report_artifact_digests_match"):
        payload.pop(field, None)
    for field in ("manifest_status", "approval", "approval_identity_authentication"):
        payload.pop(field, None)
    selected.write_text(json.dumps(payload), encoding="utf-8")

    comparison = compare_verification_history(
        root,
        "controller",
        overview,
        overview,
        baseline_release=manifest,
        candidate_release=manifest,
        baseline_readiness=selected,
        candidate_readiness=selected,
    )

    readiness = comparison.readiness_change.before
    assert readiness.integrity == "CURRENT"
    checks = readiness.evidence_references_match, readiness.report_artifact_digests_match
    assert checks == (None, None)
    assert not comparison.readiness_change.comparison_available

    html = render_verification_history(root, comparison)
    assert "evidence references match: not recorded" in html
    assert "report artifact digests match: not recorded" in html
    assert "one or more evidence checks were not recorded" in html

    failed = readiness.model_copy(
        update={
            "source_stable": False,
            "artifact_enumeration_complete": True,
            "evidence_references_match": False,
            "report_artifact_digests_match": True,
        }
    )
    assert readiness_issue_code_comparison_blockers(failed, failed) == ("CHECKS_NOT_SUCCESSFUL",)
    failed_report = comparison.model_copy(
        update={
            "readiness_change": HistoryReadinessChange(
                change="UNCHANGED",
                before=failed,
                after=failed,
            )
        }
    )
    failed_html = render_verification_history(root, failed_report)
    assert "source stability: failed" in failed_html
    assert "evidence references match: failed" in failed_html
    assert "one or more evidence checks were unsuccessful" in failed_html
