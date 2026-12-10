"""In-memory source identity contracts for verification-history records."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.catalog_source_models import CatalogSourceIdentity
from kicad_tooling.hwrepo.verification_history_models import (
    HistoryEvidence,
    HistoryEvidenceChange,
    HistoryReadiness,
    HistoryReadinessChange,
    HistoryRelease,
    HistoryReleaseApprovalChange,
    HistorySnapshot,
    HistorySourceChange,
    HistoryStageChange,
    HistoryToolchainCatalogChange,
    VerificationHistoryReport,
)

MANIFEST = "examples/projects/controller/project.json"


def _snapshot(source_hashes: dict[str, str]) -> HistorySnapshot:
    return HistorySnapshot(
        overview="build/review/overview.json",
        overview_sha256="a" * 64,
        project_manifest_sha256="b" * 64,
        source_hashes=source_hashes,
        source_fingerprint="c" * 64,
        source_relation="CURRENT",
        toolchains_catalog_source=CatalogSourceIdentity(
            path="catalog/toolchains.json",
            sha256="d" * 64,
        ),
        toolchains_catalog_relation="CURRENT",
    )


def test_history_snapshot_copies_freezes_and_serializes_source_hashes() -> None:
    source_hashes = {MANIFEST: "1" * 64}
    snapshot = _snapshot(source_hashes)

    source_hashes[MANIFEST] = "2" * 64
    assert snapshot.source_hashes[MANIFEST] == "1" * 64
    with pytest.raises(TypeError):
        snapshot.source_hashes[MANIFEST] = "3" * 64  # type: ignore[index]

    serialized = snapshot.model_dump_json()
    assert json.loads(serialized)["source_hashes"] == {MANIFEST: "1" * 64}
    assert json.loads(serialized)["toolchains_catalog_source"] == {
        "path": "catalog/toolchains.json",
        "sha256": "d" * 64,
    }
    assert HistorySnapshot.model_validate_json(serialized) == snapshot


def test_history_report_copies_freezes_and_serializes_artifact_hashes() -> None:
    source = _snapshot({MANIFEST: "1" * 64})
    artifacts = {"index.html": "4" * 64}
    before_evidence = HistoryEvidence(
        kind="native",
        status="PASS",
        captured_freshness="CURRENT",
        integrity="CURRENT",
    )
    after_evidence = before_evidence.model_copy(update={"status": "FAIL"})
    report = VerificationHistoryReport(
        project_id="controller",
        baseline=source,
        candidate=source,
        baseline_release=HistoryRelease(),
        candidate_release=HistoryRelease(),
        release_approval_change=HistoryReleaseApprovalChange(
            before_status="NOT_SELECTED",
            after_status="NOT_SELECTED",
            comparison_available=False,
        ),
        source_changes=(
            HistorySourceChange(
                path=MANIFEST,
                change="UNCHANGED",
                before_sha256="1" * 64,
                after_sha256="1" * 64,
            ),
        ),
        toolchains_catalog_change=HistoryToolchainCatalogChange(
            change="UNCHANGED",
            before_source=source.toolchains_catalog_source,
            after_source=source.toolchains_catalog_source,
            before_relation="CURRENT",
            after_relation="CURRENT",
        ),
        evidence_changes=(
            HistoryEvidenceChange(
                kind="native",
                change="CHANGED",
                before=before_evidence,
                after=after_evidence,
            ),
        ),
        check_changes=(),
        stage_changes=(
            HistoryStageChange(
                name="verification",
                change="CHANGED",
                before="FAIL",
                after="PASS",
            ),
        ),
        finding_changes=(),
        artifact_changes=(),
        artifact_comparison_available=False,
        readiness_change=HistoryReadinessChange(
            change="UNCHANGED",
            before=HistoryReadiness(),
            after=HistoryReadiness(),
        ),
        output_directory="build/verification-history/controller",
        artifacts_sha256=artifacts,
    )

    artifacts["index.html"] = "5" * 64
    assert report.artifacts_sha256["index.html"] == "4" * 64
    with pytest.raises(TypeError):
        report.artifacts_sha256["other.html"] = "6" * 64  # type: ignore[index]

    serialized = report.model_dump_json()
    assert json.loads(serialized)["artifacts_sha256"] == {"index.html": "4" * 64}
    assert VerificationHistoryReport.model_validate_json(serialized) == report

    forged_evidence = json.loads(serialized)
    forged_evidence["evidence_changes"][0]["change"] = "UNCHANGED"
    with pytest.raises(ValidationError, match="Evidence change labels must match"):
        VerificationHistoryReport.model_validate_json(json.dumps(forged_evidence))

    forged_evidence = json.loads(serialized)
    forged_evidence["evidence_changes"][0]["after"]["kind"] = "findings"
    with pytest.raises(ValidationError, match="Evidence change kind must match"):
        VerificationHistoryReport.model_validate_json(json.dumps(forged_evidence))

    forged_stage = json.loads(serialized)
    forged_stage["stage_changes"][0]["change"] = "UNCHANGED"
    with pytest.raises(ValidationError, match="Stage change labels must match"):
        VerificationHistoryReport.model_validate_json(json.dumps(forged_stage))

    legacy = json.loads(serialized)
    legacy["schema_version"] = "4"
    legacy["stage_changes"][0]["change"] = "UNCHANGED"
    assert VerificationHistoryReport.model_validate_json(json.dumps(legacy)).schema_version == "4"

    forged = json.loads(serialized)
    forged["readiness_change"]["change"] = "CHANGED"
    with pytest.raises(ValidationError, match="must match the retained before/after readiness"):
        VerificationHistoryReport.model_validate_json(json.dumps(forged))

    forged_source = json.loads(serialized)
    forged_source["source_changes"] = []
    with pytest.raises(ValidationError, match="must cover both retained source inventories"):
        VerificationHistoryReport.model_validate_json(json.dumps(forged_source))

    forged_source = json.loads(serialized)
    forged_source["source_changes"][0]["change"] = "CHANGED"
    with pytest.raises(ValidationError, match="Source change labels must match"):
        VerificationHistoryReport.model_validate_json(json.dumps(forged_source))

    legacy = dict(forged_source)
    legacy["schema_version"] = "4"
    assert VerificationHistoryReport.model_validate_json(json.dumps(legacy)).schema_version == "4"
