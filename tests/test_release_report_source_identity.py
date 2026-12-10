"""Keep release evidence indexes immutable and JSON object-shaped."""

from __future__ import annotations

import json
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence, CommandEvidenceInventory
from kicad_tooling.hwrepo.project_configuration_identity_models import (
    ProjectConfigurationFileIdentity,
    ProjectConfigurationIdentity,
)
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from kicad_tooling.hwrepo.release_export_contract import (
    required_release_export_artifacts,
    required_release_export_command_names,
    required_release_export_command_receipts,
)
from kicad_tooling.hwrepo.release_package_models import ReleasePackageIndex
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory, SourceState

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]


def _passing_export_records(
    settings: ReleaseExportSettings,
) -> tuple[dict[str, CommandEvidence], dict[str, str]]:
    command = CommandEvidence(
        argv=("kicad-cli", "export"), started_utc="2026-01-01T00:00:00Z", returncode=0
    )
    commands = {name: command for name in required_release_export_command_names(settings)}
    artifacts = {name: "a" * 64 for name in required_release_export_artifacts(settings)}
    artifacts.update(
        {
            **{name: "d" * 64 for name in required_release_export_command_receipts(commands)},
            "fabrication/board.gbr": "b" * 64,
            "fabrication/board.drl": "c" * 64,
        }
    )
    return commands, artifacts


def _project_configuration_identity() -> ProjectConfigurationIdentity:
    return ProjectConfigurationIdentity(
        project_id="board",
        toolchain_id="kicad-10",
        project_manifest=ProjectConfigurationFileIdentity(
            path="projects/board/project.json", sha256="1" * 64
        ),
        checks_contract=ProjectConfigurationFileIdentity(
            path="projects/board/tests/contract.json", sha256="2" * 64
        ),
        toolchains_catalog=ProjectConfigurationFileIdentity(
            path="config/toolchains.json", sha256="3" * 64
        ),
    )


def test_release_export_copies_and_freezes_command_and_artifact_indexes() -> None:
    command = CommandEvidence(
        argv=("kicad-cli", "erc"), started_utc="2026-01-01T00:00:00Z", returncode=0
    )
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    commands, artifacts = _passing_export_records(settings)
    commands["bom"] = command
    artifacts["build/releases/candidate/erc.json"] = "a" * 64
    expected_artifacts = dict(artifacts)
    report = ReleaseExportReport(
        project_id="board",
        source=SourceState(commit="b" * 40, clean=True),
        project_configuration_identity=_project_configuration_identity(),
        toolchain_id="kicad-10",
        settings=settings,
        commands=commands,
        artifacts_sha256=artifacts,
        status="PASS",
    )

    commands["bom"] = CommandEvidence(
        argv=("changed",), started_utc="2026-01-01T00:00:00Z", returncode=1
    )
    artifacts["build/releases/candidate/erc.json"] = "c" * 64

    assert report.commands["bom"] == command
    assert report.artifacts_sha256 == expected_artifacts
    assert report.schema_version == "2"
    with pytest.raises(TypeError):
        report.commands["other"] = command  # type: ignore[index]
    with pytest.raises(TypeError):
        report.artifacts_sha256["build/releases/candidate/erc.json"] = "d" * 64  # type: ignore[index]
    assert get_type_hints(ReleaseExportReport, include_extras=True)["artifacts_sha256"] == (
        SerializedPathDigestInventory
    )
    assert get_type_hints(ReleaseExportReport, include_extras=True)["commands"] == (
        CommandEvidenceInventory
    )

    encoded = report.model_dump_json()
    assert json.loads(encoded)["artifacts_sha256"] == expected_artifacts
    restored = ReleaseExportReport.model_validate_json(encoded)
    with pytest.raises(TypeError):
        restored.commands["other"] = command  # type: ignore[index]
    with pytest.raises(TypeError):
        restored.artifacts_sha256["other.json"] = "e" * 64  # type: ignore[index]


def test_release_export_schema_two_retains_project_configuration_identity() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    commands, artifacts = _passing_export_records(settings)
    identity = _project_configuration_identity()
    report = ReleaseExportReport(
        schema_version="2",
        project_id="board",
        source=SourceState(commit="b" * 40, clean=True),
        project_configuration_identity=identity,
        toolchain_id="kicad-10",
        settings=settings,
        commands=commands,
        artifacts_sha256=artifacts,
        status="PASS",
    )

    encoded = report.model_dump_json()
    payload = json.loads(encoded)
    assert payload["project_configuration_identity"]["project_manifest"] == {
        "path": "projects/board/project.json",
        "sha256": "1" * 64,
    }
    assert ReleaseExportReport.model_validate_json(encoded) == report
    with pytest.raises(ValueError, match="schema 2 requires project configuration identity"):
        ReleaseExportReport(
            schema_version="2",
            project_id="board",
            source=SourceState(commit="b" * 40, clean=True),
            toolchain_id="kicad-10",
            settings=settings,
            commands=commands,
            artifacts_sha256=artifacts,
            status="PASS",
        )


def test_release_export_schema_one_remains_readable_without_configuration_identity() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    commands, artifacts = _passing_export_records(settings)
    report = ReleaseExportReport(
        schema_version="1",
        project_id="board",
        source=SourceState(commit="b" * 40, clean=True),
        toolchain_id="kicad-10",
        settings=settings,
        commands=commands,
        artifacts_sha256=artifacts,
        status="PASS",
    )

    restored = ReleaseExportReport.model_validate_json(report.model_dump_json())

    assert restored.schema_version == "1"
    assert restored.project_configuration_identity is None


def test_release_export_rejects_passing_status_with_failed_command_after_restore() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    commands, artifacts = _passing_export_records(settings)
    payload = ReleaseExportReport(
        project_id="board",
        source=SourceState(commit="b" * 40, clean=True),
        project_configuration_identity=_project_configuration_identity(),
        toolchain_id="kicad-10",
        settings=settings,
        commands=commands,
        artifacts_sha256=artifacts,
        status="PASS",
    ).model_dump(mode="json")
    payload["commands"]["bom"]["returncode"] = 1

    with pytest.raises(ValueError, match="cannot contain failed commands"):
        ReleaseExportReport.model_validate_json(json.dumps(payload))


def test_release_export_rejects_passing_status_with_incomplete_inventory() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    commands, artifacts = _passing_export_records(settings)
    del commands["drill"]
    del artifacts["assembly/bom.csv"]

    with pytest.raises(ValueError, match="complete command and artifact inventories"):
        ReleaseExportReport(
            project_id="board",
            source=SourceState(commit="b" * 40, clean=True),
            project_configuration_identity=_project_configuration_identity(),
            toolchain_id="kicad-10",
            settings=settings,
            commands=commands,
            artifacts_sha256=artifacts,
            status="PASS",
        )


def test_release_export_rejects_passing_status_with_unbound_source() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    commands, artifacts = _passing_export_records(settings)

    with pytest.raises(ValueError, match="clean committed source"):
        ReleaseExportReport(
            project_id="board",
            source=SourceState(clean=False),
            project_configuration_identity=_project_configuration_identity(),
            toolchain_id="kicad-10",
            settings=settings,
            commands=commands,
            artifacts_sha256=artifacts,
            status="PASS",
        )


def test_release_export_rejects_passing_status_with_issues() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    commands, artifacts = _passing_export_records(settings)

    with pytest.raises(ValueError, match="cannot contain issues"):
        ReleaseExportReport(
            project_id="board",
            source=SourceState(commit="b" * 40, clean=True),
            project_configuration_identity=_project_configuration_identity(),
            toolchain_id="kicad-10",
            settings=settings,
            commands=commands,
            artifacts_sha256=artifacts,
            status="PASS",
            issues=("A prior export warning remains",),
        )


def test_failed_release_export_may_lack_policy_issues() -> None:
    failed_command = CommandEvidence(
        argv=("kicad-cli", "pcb", "export"),
        started_utc="2026-01-01T00:00:00Z",
        returncode=1,
    )

    report = ReleaseExportReport(
        project_id="board",
        source=SourceState(commit="b" * 40, clean=True),
        project_configuration_identity=_project_configuration_identity(),
        toolchain_id="kicad-10",
        settings=ReleaseExportSettings(gerber_layers=("F.Cu",)),
        commands={"gerbers": failed_command},
        artifacts_sha256={},
        status="FAIL",
    )

    assert report.status == "FAIL"
    assert report.issues == ()


def test_release_package_index_copies_and_freezes_payload_hashes() -> None:
    files = {"source.bundle": "a" * 64, "payload/build/review.txt": "b" * 64}
    index = ReleasePackageIndex(
        source_commit="c" * 40,
        manifest="build/releases/candidate/manifest.json",
        files_sha256=files,
    )

    files["source.bundle"] = "d" * 64
    files["payload/new.txt"] = "e" * 64

    assert index.files_sha256 == {
        "source.bundle": "a" * 64,
        "payload/build/review.txt": "b" * 64,
    }
    with pytest.raises(TypeError):
        index.files_sha256["source.bundle"] = "f" * 64  # type: ignore[index]
    assert get_type_hints(ReleasePackageIndex, include_extras=True)["files_sha256"] == (
        SerializedPathDigestInventory
    )

    encoded = index.model_dump_json()
    assert json.loads(encoded)["files_sha256"] == {
        "source.bundle": "a" * 64,
        "payload/build/review.txt": "b" * 64,
    }
    restored = ReleasePackageIndex.model_validate_json(encoded)
    with pytest.raises(TypeError):
        restored.files_sha256["other"] = "1" * 64  # type: ignore[index]


def test_release_package_index_schema_two_carries_configuration_identities() -> None:
    identity = _project_configuration_identity()
    index = ReleasePackageIndex(
        schema_version="2",
        source_commit="c" * 40,
        manifest="build/releases/candidate/manifest.json",
        files_sha256={"source.bundle": "a" * 64},
        project_configuration_identities=(identity,),
    )

    assert ReleasePackageIndex.model_validate_json(index.model_dump_json()) == index
    with pytest.raises(ValueError, match="cannot repeat project configuration identities"):
        ReleasePackageIndex(
            schema_version="2",
            source_commit="c" * 40,
            manifest="build/releases/candidate/manifest.json",
            files_sha256={"source.bundle": "a" * 64},
            project_configuration_identities=(identity, identity),
        )


def test_release_package_index_schema_three_records_inventory_integrity() -> None:
    identity = _project_configuration_identity()
    index = ReleasePackageIndex(
        schema_version="3",
        source_commit="c" * 40,
        manifest="build/releases/candidate/manifest.json",
        files_sha256={"source.bundle": "a" * 64},
        project_configuration_identities=(identity,),
        source_stable=True,
        artifact_enumeration_complete=True,
        evidence_references_match=True,
        report_artifact_digests_match=True,
    )

    assert ReleasePackageIndex.model_validate_json(index.model_dump_json()) == index
    with pytest.raises(ValueError, match="requires verified artifact inventory flags"):
        ReleasePackageIndex(
            schema_version="3",
            source_commit="c" * 40,
            manifest="build/releases/candidate/manifest.json",
            files_sha256={"source.bundle": "a" * 64},
            project_configuration_identities=(identity,),
            source_stable=True,
            artifact_enumeration_complete=True,
            evidence_references_match=True,
            report_artifact_digests_match=None,
        )
