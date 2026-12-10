"""Synthetic source-bound package fixture for selected product variants."""

from __future__ import annotations

import json
import shutil
import subprocess
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from pydantic import JsonValue

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.native_project_validation_models import CheckEvidence, ValidationSummary
from kicad_tooling.hwrepo.packaging import package
from kicad_tooling.hwrepo.part_catalog_models import PartRecord
from kicad_tooling.hwrepo.product import load_repository
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_selection,
)
from kicad_tooling.hwrepo.project_models import PcbValidationContract
from kicad_tooling.hwrepo.project_static_pipeline_models import (
    GenerationReport,
    ProjectStaticPipelineReport,
    ProjectTestsReport,
)
from kicad_tooling.hwrepo.release import load_release_repository_capture
from kicad_tooling.hwrepo.release_contract_models import (
    EvidenceFile,
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseEvidence,
    ReleaseInterface,
    ReleaseLibrary,
    ReleaseManifest,
    ReleaseStatus,
    ReleaseVariant,
)
from kicad_tooling.hwrepo.release_model_types import ReleaseClass
from kicad_tooling.hwrepo.release_package_models import ReleasePackageIndex
from kicad_tooling.hwrepo.release_report_models import ScopedReleasePortableReport
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport
from kicad_tooling.hwrepo.source_state_models import (
    SourceState,
    SourceStateCaptureComparison,
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
)
from tests.support import captured_source_state, initialize_git, reference_root


@dataclass(frozen=True)
class VariantPackage:
    root: Path
    manifest: ReleaseManifest
    archive: Path
    selected_ids: tuple[str, ...]
    package_index: ReleasePackageIndex


def build_variant_package(tmp_path: Path) -> VariantPackage:
    root = tmp_path / "repository"
    shutil.copytree(reference_root(), root, ignore=shutil.ignore_patterns(".git"))
    initial_repository = load_repository(root)
    product = initial_repository.products[0]
    product_source = initial_repository.product_sources[product.id]
    write_model(
        root / product_source.path,
        product.model_copy(update={"maturity": "engineering_review"}),
    )
    initialize_git(root)
    subprocess.run(
        (
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Synthetic product variant source",
        ),
        check=True,
        capture_output=True,
        text=True,
    )
    source = captured_source_state(root)
    assert source.clean and source.commit is not None

    initial_repository = load_repository(root)
    product = initial_repository.products[0]
    variant = product.variants[0]
    selected_ids = tuple(sorted(initial_repository.product_project_ids[product.id]))
    initial_sources = capture_project_configuration_selection(root, selected_ids)
    toolchain_ids = {item.config.toolchain_id for item in initial_sources.projects}
    assert len(toolchain_ids) == 1
    toolchain_id = next(iter(toolchain_ids))
    selection = ReleaseVariant(
        product=product.id,
        product_revision=product.revision,
        variant=variant.id,
        variant_revision=variant.revision,
    )
    candidate = ReleaseManifest(
        release_id="variant-replay",
        release_class=ReleaseClass.ENGINEERING_REVIEW,
        status=ReleaseStatus.CANDIDATE,
        source_commit=source.commit,
        toolchain_id=toolchain_id,
        variants=(selection,),
        libraries=(),
        interfaces=(),
        artifacts=(),
    )
    release_capture = load_release_repository_capture(root, candidate)
    project_sources = release_capture.project_configuration_selection
    assert project_sources is not None
    assert project_sources.project_ids == selected_ids
    repository = release_capture.repository
    selected_projects = tuple(repository.projects[project_id] for project_id in selected_ids)
    native = {
        project_id: _write_synthetic_native_summary(
            root,
            source,
            project_sources.project(project_id),
            repository.parts,
        )
        for project_id in selected_ids
    }
    portable = _write_scoped_portable_report(
        root,
        source,
        selected_ids,
        tuple(item.id for item in repository.products),
    )
    review = root / "build/releases/variant-replay/review.md"
    review.parent.mkdir(parents=True, exist_ok=True)
    review.write_text("Synthetic release review record.\n", encoding="utf-8")
    catalogs = release_capture.require_catalog_inputs()
    library_ids = sorted({name for project in selected_projects for name in project.library_ids})
    interface_ids = sorted({name for project in selected_projects for name in project.interfaces})
    libraries = {item.id: item for item in catalogs.libraries.libraries}
    interfaces = {item.id: item for item in catalogs.interfaces.interfaces}
    manifest = candidate.model_copy(
        update={
            "libraries": tuple(
                ReleaseLibrary(
                    id=item.id,
                    version=item.version,
                    provenance_sha256=item.provenance_sha256,
                    licensing_sha256=item.licensing_sha256,
                )
                for item in (libraries[identifier] for identifier in library_ids)
            ),
            "interfaces": tuple(
                ReleaseInterface(id=item.id, revision=item.revision)
                for item in (interfaces[identifier] for identifier in interface_ids)
            ),
            "evidence": ReleaseEvidence(portable=portable, native=native),
            "artifacts": (
                ReleaseArtifact(
                    id="review-record",
                    kind=ReleaseArtifactKind.REVIEW_RECORD,
                    path=review.relative_to(root).as_posix(),
                    sha256=digest(review),
                    intended_use="Synthetic source-bound test record",
                ),
            ),
        }
    )
    manifest_path = root / "build/releases/variant-replay/manifest.json"
    write_model(manifest_path, manifest)

    archive = root / "build/packages/variant-replay.zip"
    packaged = package(root, manifest_path.relative_to(root).as_posix(), archive)
    assert packaged.status == "PASS"
    with zipfile.ZipFile(archive) as package_archive:
        package_index = ReleasePackageIndex.model_validate_json(
            package_archive.read("package.json")
        )
    assert tuple(item.project_id for item in package_index.project_configuration_identities) == (
        *selected_ids,
    )
    assert package_index.project_configuration_identities == project_sources.identities

    return VariantPackage(
        root=root,
        manifest=manifest,
        archive=archive,
        selected_ids=selected_ids,
        package_index=package_index,
    )


def _write_synthetic_native_summary(
    root: Path,
    source: SourceState,
    project_sources: ProjectConfigurationSources | None,
    parts: Mapping[str, PartRecord],
) -> EvidenceFile:
    assert project_sources is not None
    captured_source = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=source,
    )
    source_capture = SourceStateCaptureComparison.from_results(
        captured_source,
        captured_source,
    )
    config = project_sources.config
    output = root / "build/native" / project_sources.project.id
    (output / "schematic").mkdir(parents=True)
    svg = '<svg xmlns="http://www.w3.org/2000/svg"/>'
    (output / "schematic/sheet.svg").write_text(svg, encoding="utf-8")
    (output / "pcb.svg").write_text(svg, encoding="utf-8")
    validation = config.validation
    ignored = validation.expected_ignored_checks
    for report_name, checks in (("erc", ignored.erc), ("drc", ignored.drc)):
        report: dict[str, JsonValue] = {
            "$schema": f"https://schemas.kicad.org/{report_name}.v1.json",
            "kicad_version": config.kicad_version,
            "included_severities": ["error", "warning", "exclusion"],
            "ignored_checks": [{"key": name} for name in checks],
        }
        if report_name == "erc":
            report["sheets"] = [{"violations": []}]
        else:
            report["violations"] = []
            report["unconnected_items"] = []
            report["schematic_parity"] = []
        (output / f"{report_name}.json").write_text(json.dumps(report), encoding="utf-8")
    if isinstance(validation, PcbValidationContract):
        _write_synthetic_netlist(output / "netlist.xml", validation, parts)

    command_names = ["version", "erc", "schematic_svg"]
    if isinstance(validation, PcbValidationContract):
        command_names.extend(("drc", "netlist", "pcb_svg"))
    for name in command_names:
        write_model(
            output / f"{name}.command.json",
            CommandEvidence(
                argv=("synthetic-kicad-cli", name),
                started_utc="synthetic fixture",
                returncode=0,
            ),
        )
    hashes = {name: source.files_sha256[name] for name in config.required_inputs}
    checks = {
        name: CheckEvidence(status="PASS")
        for name in (
            "governance",
            "repository",
            "product_policy",
            "erc",
            "schematic_svg",
            "drc",
            "netlist",
            "pcb_svg",
            "system_contract",
            "harness_contract",
        )
    }
    checks.update(
        {
            "source_scope": CheckEvidence(status="PASS", source_hashes=hashes),
            "source_unchanged": CheckEvidence(status="PASS", source_hashes=hashes),
            "repository_source_capture": CheckEvidence(status="PASS"),
            "project_configuration_sources": CheckEvidence(
                status="PASS",
                files=tuple(project_sources.source_hashes),
                source_hashes=project_sources.source_hashes,
            ),
            "toolchain": CheckEvidence(
                status="PASS", observed_version=config.kicad_version, image=config.image
            ),
        }
    )
    if config.component_identity.required:
        checks["netlist"] = CheckEvidence(status="PASS", identity_status="PASS")
    artifacts = {
        path.relative_to(output).as_posix(): digest(path)
        for path in output.rglob("*")
        if path.is_file()
    }
    summary_path = output / "summary.json"
    write_model(
        summary_path,
        ValidationSummary(
            schema_version="2",
            timestamp_utc="synthetic fixture",
            source=source,
            source_capture=source_capture,
            checked_commit=source.commit or "",
            project_id=project_sources.project.id,
            project_kind=config.kind,
            assurance_profile=config.assurance_profile,
            not_for_manufacture=config.not_for_manufacture,
            toolchains_catalog_source=project_sources.toolchains_catalog_source,
            project_configuration_identity=project_sources.identity,
            checks=checks,
            status="PASS",
            artifacts_sha256=artifacts,
        ),
    )
    return EvidenceFile(
        path=summary_path.relative_to(root).as_posix(),
        sha256=digest(summary_path),
    )


def _write_synthetic_netlist(
    path: Path,
    validation: PcbValidationContract,
    parts: Mapping[str, PartRecord],
) -> None:
    export = ET.Element("export")
    components = ET.SubElement(export, "components")
    for reference, contract in validation.components.items():
        component = ET.SubElement(components, "comp", {"ref": reference})
        ET.SubElement(component, "value").text = contract.value
        ET.SubElement(component, "footprint").text = contract.footprint
        fields = ET.SubElement(component, "fields")
        if contract.part_id is not None:
            ET.SubElement(fields, "field", {"name": "PART_ID"}).text = contract.part_id
            part = parts.get(contract.part_id)
            if part is not None:
                ET.SubElement(fields, "field", {"name": "Manufacturer"}).text = part.manufacturer
                ET.SubElement(fields, "field", {"name": "MPN"}).text = part.mpn
    nets = ET.SubElement(export, "nets")
    for name, pins in validation.nets.items():
        net = ET.SubElement(nets, "net", {"name": name})
        for pin in sorted(pins):
            reference, pin_number = pin.rsplit(".", 1)
            ET.SubElement(net, "node", {"ref": reference, "pin": pin_number})
    path.write_text(ET.tostring(export, encoding="unicode"), encoding="utf-8")


def _write_scoped_portable_report(
    root: Path,
    source: SourceState,
    project_ids: tuple[str, ...],
    product_ids: tuple[str, ...],
) -> EvidenceFile:
    report_path = root / "build/releases/variant-replay/portable.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    checks = ProjectStaticPipelineReport(
        status="PASS",
        projects=project_ids,
        registry=GovernanceLintReport(projects=project_ids, issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product=ProductPolicyReport(status="PASS", products=product_ids, open_items={}, issues=()),
        generation=GenerationReport(status="PASS", issues=()),
        project_tests=ProjectTestsReport(status="PASS", commands={}),
    )
    write_model(
        report_path,
        ScopedReleasePortableReport(source=source, projects=project_ids, checks=checks),
    )
    return EvidenceFile(
        path=report_path.relative_to(root).as_posix(),
        sha256=digest(report_path),
    )


def rewrite_package(source: Path, destination: Path, replacements: Mapping[str, bytes]) -> None:
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(destination, "w") as changed:
        for member in original.infolist():
            changed.writestr(
                member,
                replacements.get(member.filename, original.read(member.filename)),
            )
