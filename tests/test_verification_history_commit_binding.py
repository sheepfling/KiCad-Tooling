"""Preserve native commit observations and compare only commit-shaped values."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal, get_args, get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.model_primitives import GitCommit
from kicad_tooling.hwrepo.release_contract_models import (
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseManifest,
    ReleaseStatus,
)
from kicad_tooling.hwrepo.release_model_types import ReleaseClass
from kicad_tooling.hwrepo.release_readiness_view_models import ReleaseReadinessViewReport
from kicad_tooling.hwrepo.release_report_models import ReleaseReadinessReport
from kicad_tooling.hwrepo.review_overview_models import ReviewOverviewReport
from kicad_tooling.hwrepo.source_state_models import SourceState
from kicad_tooling.hwrepo.verification_history_evidence import load_release
from kicad_tooling.hwrepo.verification_history_models import (
    HistoryRelease,
    HistorySnapshot,
    HistorySourceCommitObservation,
    readiness_issue_code_comparison_available,
)
from kicad_tooling.hwrepo.verification_history_readiness import load_readiness
from kicad_tooling.hwrepo.verification_history_snapshot_models import SavedSnapshot


def _saved_snapshot(
    source_commit: str | None,
    source_hashes: dict[str, str] | None = None,
) -> SavedSnapshot:
    inventory = {} if source_hashes is None else source_hashes
    identity = HistorySnapshot(
        overview="build/review/overview.json",
        overview_sha256="a" * 64,
        project_manifest_sha256="b" * 64,
        source_hashes=inventory,
        source_fingerprint="c" * 64,
        source_relation="UNKNOWN",
        source_commit=source_commit,
    )
    overview = ReviewOverviewReport(
        project_id="controller",
        project_manifest="examples/projects/controller/project.json",
        project_manifest_sha256="b" * 64,
        toolchain_id="kicad-10.0.5",
        kicad_version="10.0.5",
        current_source_hashes=inventory,
        items=(),
        output_directory="build/review/overview",
    )
    return SavedSnapshot(
        identity=identity,
        overview=overview,
        evidence=(),
        native=None,
        findings=None,
        verification=None,
    )


def _release_manifest(root: Path) -> Path:
    path = root / "build/releases/release.json"
    path.parent.mkdir(parents=True)
    write_model(
        path,
        ReleaseManifest(
            release_id="release-1",
            release_class=ReleaseClass.ENGINEERING_REVIEW,
            status=ReleaseStatus.CANDIDATE,
            source_commit="a" * 40,
            toolchain_id="kicad-10.0.5",
            projects=("controller",),
            libraries=(),
            interfaces=(),
            artifacts=(),
        ),
    )
    return path


def test_snapshot_preserves_open_commit_observation_and_projects_git_hash() -> None:
    fields = get_type_hints(HistorySnapshot, include_extras=True)
    assert get_args(fields["source_commit"]) == (
        HistorySourceCommitObservation,
        type(None),
    )

    future_observation = "SOURCE_CAPTURE_FUTURE_STATE"
    snapshot = HistorySnapshot(
        overview="build/review/overview.json",
        overview_sha256="a" * 64,
        project_manifest_sha256="b" * 64,
        source_hashes={},
        source_fingerprint="c" * 64,
        source_relation="UNKNOWN",
        source_commit=future_observation,
    )
    restored = HistorySnapshot.model_validate_json(snapshot.model_dump_json())
    assert restored.source_commit == future_observation
    assert restored.git_commit_value is None

    commit = HistorySnapshot.model_validate({**snapshot.model_dump(), "source_commit": "d" * 40})
    assert commit.git_commit_value == "d" * 40
    with pytest.raises(ValidationError):
        HistorySnapshot.model_validate({**snapshot.model_dump(), "source_commit": ""})


def test_release_binding_keeps_unbound_commit_unknown(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    manifest_path = _release_manifest(root)

    unbound = load_release(
        root,
        manifest_path,
        _saved_snapshot("LOCAL_UNBOUND"),
        "controller",
    )
    assert unbound.source_commit == "a" * 40
    assert unbound.source_relation == "UNKNOWN"
    assert any("no Git commit hash" in issue for issue in unbound.issues)
    assert not any("differs" in issue for issue in unbound.issues)

    matched = load_release(root, manifest_path, _saved_snapshot("a" * 40), "controller")
    assert matched.source_relation == "MATCHED"
    mismatch = load_release(root, manifest_path, _saved_snapshot("b" * 40), "controller")
    assert mismatch.source_relation == "MISMATCH"


def test_unreadable_release_manifest_is_retained_as_unavailable(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    manifest_path = _release_manifest(root)
    manifest_path.write_text("{ malformed", encoding="utf-8")

    result = load_release(root, manifest_path, _saved_snapshot("a" * 40), "controller")

    assert result.manifest == manifest_path.relative_to(root).as_posix()
    assert result.manifest_sha256 is None
    assert result.status == "UNAVAILABLE"
    assert result.source_relation == "UNKNOWN"
    assert any("manifest is unavailable" in issue for issue in result.issues)


def test_nonfile_release_manifest_is_retained_as_unavailable(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    manifest_path = root / "build/releases/release.json"
    manifest_path.mkdir(parents=True)

    result = load_release(root, manifest_path, _saved_snapshot("a" * 40), "controller")

    assert result.status == "UNAVAILABLE"
    assert result.manifest_sha256 is None
    assert any("not a regular file" in issue for issue in result.issues)


def test_unresolvable_release_artifact_is_retained_as_unavailable(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    manifest_path = _release_manifest(root)
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"retained artifact")
    linked = root / "build/releases/artifact.bin"
    linked.symlink_to(outside)
    manifest = read_model(manifest_path, ReleaseManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "artifacts": (
                    ReleaseArtifact(
                        id="artifact",
                        kind=ReleaseArtifactKind.SCHEMATIC_EXPORT,
                        path=linked.relative_to(root).as_posix(),
                        sha256=digest(outside),
                        intended_use="Synthetic source-bound history test",
                    ),
                )
            }
        ),
    )

    result = load_release(root, manifest_path, _saved_snapshot("a" * 40), "controller")

    assert result.status == "candidate"
    assert result.manifest_sha256 is not None
    assert result.artifacts[0].integrity == "UNAVAILABLE"


def _readiness_receipt(root: Path) -> tuple[Path, Path, HistoryRelease]:
    directory = root / "build/readiness/run-1"
    directory.mkdir(parents=True)
    page = directory / "index.html"
    page.write_text("<html>readiness</html>\n", encoding="utf-8")
    path = directory / "readiness.json"
    manifest = "build/releases/release.json"
    write_model(
        path,
        ReleaseReadinessViewReport(
            manifest=manifest,
            manifest_release_id="release-1",
            manifest_sha256="a" * 64,
            manifest_status=ReleaseStatus.CANDIDATE,
            source_commit="b" * 40,
            source_stable=True,
            dependency_inventory_complete=True,
            evidence_references_match=True,
            report_artifact_digests_match=True,
            checked_on=date(2026, 12, 4),
            source_hashes={},
            declared_files_sha256={},
            readiness=ReleaseReadinessReport(
                release_id="release-1",
                release_class=ReleaseClass.ENGINEERING_REVIEW,
                source=SourceState(commit="b" * 40, clean=True),
                status="PASS",
                issues=(),
            ),
            output_directory=directory.relative_to(root).as_posix(),
            artifacts_sha256={"index.html": digest(page)},
        ),
    )
    release = HistoryRelease(
        manifest=manifest,
        manifest_sha256="a" * 64,
        release_id="release-1",
        source_commit="b" * 40,
        source_relation="UNKNOWN",
        status="candidate",
    )
    return path, page, release


def test_readiness_binding_is_unavailable_without_snapshot_commit(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    path, page, release = _readiness_receipt(root)
    snapshot = _saved_snapshot("LOCAL_UNBOUND")

    result = load_readiness(root, path, snapshot, release)
    assert result.status == "PASS"
    assert result.integrity == "UNAVAILABLE"
    assert any("no Git commit hash" in issue for issue in result.issues)

    page.write_text("<html>changed</html>\n", encoding="utf-8")
    stale = load_readiness(root, path, snapshot, release)
    assert stale.integrity == "STALE"
    assert any("page is missing or changed" in issue for issue in stale.issues)


def test_readiness_without_recorded_page_digest_is_not_current(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    path, page, release = _readiness_receipt(root)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["schema_version"] = "1"
    payload["artifacts_sha256"] = {}
    path.write_text(json.dumps(payload), encoding="utf-8")

    unbound = load_readiness(root, path, _saved_snapshot("b" * 40), release)
    assert unbound.integrity == "UNAVAILABLE"
    assert any("page digest was not recorded" in issue for issue in unbound.issues)

    page.unlink()
    missing = load_readiness(root, path, _saved_snapshot("b" * 40), release)
    assert missing.integrity == "STALE"
    assert any("page is missing or changed" in issue for issue in missing.issues)


@pytest.mark.parametrize(
    ("manifest_status", "selected_manifest"),
    (("MISSING", True), ("UNAVAILABLE", True), ("NOT_SELECTED", False)),
)
def test_readiness_manifest_binding_preserves_unverifiable_manifest_state(
    tmp_path: Path,
    manifest_status: Literal["MISSING", "UNAVAILABLE", "NOT_SELECTED"],
    selected_manifest: bool,
) -> None:
    root = tmp_path / "checkout"
    path, _, selected_release = _readiness_receipt(root)
    unavailable_release = HistoryRelease(
        manifest=selected_release.manifest if selected_manifest else None,
        status=manifest_status,
        source_relation="UNKNOWN" if selected_manifest else "NOT_SELECTED",
    )

    result = load_readiness(root, path, _saved_snapshot("b" * 40), unavailable_release)

    assert result.status == "PASS"
    assert result.integrity == "UNAVAILABLE"
    assert result.source_stable is True
    assert result.artifact_enumeration_complete is True
    assert not readiness_issue_code_comparison_available(result, result)
    assert any("release manifest" in issue.casefold() for issue in result.issues)
    assert not any("manifest differs" in issue for issue in result.issues)


def test_readiness_manifest_digest_mismatch_remains_stale(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    path, _, selected_release = _readiness_receipt(root)
    changed_release = selected_release.model_copy(update={"manifest_sha256": "c" * 64})

    result = load_readiness(root, path, _saved_snapshot("b" * 40), changed_release)

    assert result.integrity == "STALE"
    assert any("manifest bytes differ" in issue for issue in result.issues)


def test_readiness_matches_project_sources_within_checkout_inventory(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    path, _, release = _readiness_receipt(root)
    project_sources = {"examples/projects/controller/project.json": "d" * 64}
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["source_hashes"] = {**project_sources, "README.md": "e" * 64}
    path.write_text(json.dumps(payload), encoding="utf-8")

    matched = load_readiness(
        root,
        path,
        _saved_snapshot("b" * 40, project_sources),
        release,
    )

    assert matched.integrity == "CURRENT"
    assert not any("source inventory differs" in issue for issue in matched.issues)

    payload["source_hashes"] = {"README.md": "e" * 64}
    path.write_text(json.dumps(payload), encoding="utf-8")
    missing_project_source = load_readiness(
        root,
        path,
        _saved_snapshot("b" * 40, project_sources),
        release,
    )

    assert missing_project_source.integrity == "STALE"
    assert any("source inventory differs" in issue for issue in missing_project_source.issues)


def test_release_source_commit_field_keeps_manifest_commit_type() -> None:
    fields = get_type_hints(HistoryRelease, include_extras=True)
    assert get_args(fields["source_commit"]) == (GitCommit, type(None))

    with pytest.raises(ValidationError):
        HistoryRelease(source_commit="LOCAL_UNBOUND")
