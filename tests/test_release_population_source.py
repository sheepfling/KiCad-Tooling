"""Source identity checks for native release BOM population evidence."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.evidence import digest, digest_bytes
from kicad_tooling.hwrepo.product_models import (
    Assembly,
    AssemblyKind,
    AssemblyMember,
    ProductRecord,
    Variant,
)
from kicad_tooling.hwrepo.project_configuration_identity_models import (
    ProjectConfigurationFileIdentity,
    ProjectConfigurationIdentity,
)
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from kicad_tooling.hwrepo.release_contract_models import EvidenceFile
from kicad_tooling.hwrepo.release_export_contract import (
    required_release_export_artifacts,
    required_release_export_command_names,
    required_release_export_command_receipts,
)
from kicad_tooling.hwrepo.release_population import (
    capture_release_bom_population,
    expected_board_population,
)
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport
from kicad_tooling.hwrepo.source_state_models import SourceState


def _export_evidence(root: Path, bom_bytes: bytes) -> tuple[EvidenceFile, ReleaseExportReport]:
    output = root / "build/exports/controller"
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "exports.json"
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",))
    command = CommandEvidence(
        argv=("kicad-cli", "export"), started_utc="2026-01-01T00:00:00Z", returncode=0
    )
    commands = {name: command for name in required_release_export_command_names(settings)}
    artifacts = {name: "a" * 64 for name in required_release_export_artifacts(settings)}
    artifacts.update(
        {
            **{name: "d" * 64 for name in required_release_export_command_receipts(commands)},
            "assembly/bom.csv": digest_bytes(bom_bytes),
            "fabrication/board.gbr": "b" * 64,
            "fabrication/board.drl": "c" * 64,
        }
    )
    report = ReleaseExportReport(
        project_id="controller",
        source=SourceState(commit="a" * 40, clean=True),
        project_configuration_identity=ProjectConfigurationIdentity(
            project_id="controller",
            toolchain_id="kicad-10",
            project_manifest=ProjectConfigurationFileIdentity(
                path="projects/controller/project.json",
                sha256="1" * 64,
            ),
            checks_contract=ProjectConfigurationFileIdentity(
                path="projects/controller/tests/contract.json",
                sha256="2" * 64,
            ),
            toolchains_catalog=ProjectConfigurationFileIdentity(
                path="config/toolchains.json",
                sha256="3" * 64,
            ),
        ),
        toolchain_id="kicad-10",
        settings=settings,
        assembly_variant="Pilot A",
        commands=commands,
        artifacts_sha256=artifacts,
        status="PASS",
    )
    write_model(report_path, report)
    reference = EvidenceFile(
        path=report_path.relative_to(root).as_posix(),
        sha256=digest(report_path),
    )
    return reference, report


def test_expected_product_population_is_named_and_remains_mutable() -> None:
    product = ProductRecord(
        schema_version="1",
        id="controller",
        revision="A",
        maturity="training",
        root_assembly="root",
        assemblies=(
            Assembly(
                id="root",
                revision="A",
                kind=AssemblyKind.BUILT,
                members=(AssemblyMember(ref="J1", item="header", quantity=1),),
                project_id="controller-board",
            ),
        ),
        terminals=(),
        connections=(),
        variants=(Variant(id="standard", revision="A", exclude=()),),
        evidence=(),
        harnesses=(),
        mechanical=(),
        blocking_issues=(),
    )

    expected = expected_board_population(product, "standard", "controller-board")

    assert expected == {"J1": "header"}
    assert isinstance(expected, dict)
    expected["J2"] = "terminal-block"
    assert expected["J2"] == "terminal-block"


def test_release_bom_population_keeps_report_and_artifact_identity(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    output = root / "build/exports/controller"
    (output / "assembly").mkdir(parents=True)
    bom_bytes = b"Reference,Value,Footprint,PartID,DNP\nJ1,Header,Connector,part-1,\n"
    (output / "assembly/bom.csv").write_bytes(bom_bytes)
    reference, report = _export_evidence(root, bom_bytes)

    native_bom = capture_release_bom_population(root, reference, report)

    assert native_bom.artifact_path == "build/exports/controller/assembly/bom.csv"
    assert native_bom.artifact_sha256 == digest_bytes(bom_bytes)
    assert native_bom.export_report_path == reference.path
    assert native_bom.export_report_sha256 == reference.sha256
    assert native_bom.project_id == report.project_id
    assert native_bom.source_commit == report.source.commit
    assert native_bom.project_configuration_identity == report.project_configuration_identity
    assert native_bom.assembly_variant == report.assembly_variant
    assert native_bom.part_ids_by_reference == {"J1": "part-1"}
    with pytest.raises(TypeError):
        native_bom.part_ids_by_reference["R1"] = "part-2"  # type: ignore[index]


def test_release_bom_population_binds_typed_report_to_retained_report_bytes(
    tmp_path: Path,
) -> None:
    root = tmp_path.resolve()
    output = root / "build/exports/controller"
    (output / "assembly").mkdir(parents=True)
    bom_bytes = b"Reference,Value,Footprint,PartID,DNP\nJ1,Header,Connector,part-1,\n"
    (output / "assembly/bom.csv").write_bytes(bom_bytes)
    reference, report = _export_evidence(root, bom_bytes)
    different_report = report.model_copy(update={"assembly_variant": "Pilot B"})

    with pytest.raises(ValueError, match="differs from its retained evidence reference"):
        capture_release_bom_population(root, reference, different_report)


def test_release_bom_population_rejects_report_bytes_outside_reference_digest(
    tmp_path: Path,
) -> None:
    root = tmp_path.resolve()
    output = root / "build/exports/controller"
    (output / "assembly").mkdir(parents=True)
    bom_bytes = b"Reference,Value,Footprint,PartID,DNP\nJ1,Header,Connector,part-1,\n"
    (output / "assembly/bom.csv").write_bytes(bom_bytes)
    reference, report = _export_evidence(root, bom_bytes)
    write_model(
        output / "exports.json",
        report.model_copy(update={"assembly_variant": "Pilot B"}),
    )

    with pytest.raises(ValueError, match="report bytes differ from their evidence digest"):
        capture_release_bom_population(root, reference, report)


def test_release_bom_population_rejects_bytes_outside_the_export_digest(
    tmp_path: Path,
) -> None:
    root = tmp_path.resolve()
    output = root / "build/exports/controller"
    (output / "assembly").mkdir(parents=True)
    expected_bytes = b"Reference,Value,Footprint,PartID,DNP\nJ1,Header,Connector,part-1,\n"
    (output / "assembly/bom.csv").write_bytes(expected_bytes)
    reference, report = _export_evidence(root, expected_bytes)
    (output / "assembly/bom.csv").write_text(
        "Reference,Value,Footprint,PartID,DNP\nJ1,Header,Connector,changed-part,\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="retained export artifact digest"):
        capture_release_bom_population(root, reference, report)
