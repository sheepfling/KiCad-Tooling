"""Resolve source-bound product populations and compare native fitted BOMs."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from types import MappingProxyType
from typing import TypeAlias

from .contracts import parse_model_text, read_regular_bytes, repo_path
from .evidence import digest_bytes
from .model_primitives import Digest, GitCommit, Identifier, Reference, RepositoryPath
from .product_models import ProductRecord
from .product_occurrences import (
    ProductOccurrenceIndex,
    excluded,
    occurrences,
    occurrences_for,
    product_occurrence_index,
)
from .product_source_inputs import ProductSourceIdentity
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .release_contract_models import EvidenceFile, ReleaseVariant
from .release_report_models import ReleaseExportReport

PartPopulation: TypeAlias = Mapping[Identifier, Reference]
ExpectedPartPopulation: TypeAlias = dict[Identifier, Reference]


@dataclass(frozen=True, slots=True)
class NativeReleaseBomPopulation:
    """Parsed BOM rows bound to one retained native export artifact digest."""

    artifact_path: RepositoryPath
    artifact_sha256: Digest
    export_report_path: RepositoryPath | None
    export_report_sha256: Digest | None
    project_id: Identifier | None
    source_commit: GitCommit | None
    project_configuration_identity: ProjectConfigurationIdentity | None
    assembly_variant: str | None
    part_ids_by_reference: PartPopulation

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "part_ids_by_reference",
            MappingProxyType(dict(self.part_ids_by_reference)),
        )


def capture_release_bom_population(
    root: Path,
    export_reference: EvidenceFile,
    report: ReleaseExportReport,
) -> NativeReleaseBomPopulation:
    """Parse the exact stable BOM bytes named by a validated native export report."""
    report_path = repo_path(root, export_reference.path)
    report_read = read_regular_bytes(report_path)
    if digest_bytes(report_read.content) != export_reference.sha256:
        raise ValueError("Release export report bytes differ from their evidence digest")
    try:
        captured_report = parse_model_text(
            report_read.content.decode("utf-8"),
            ReleaseExportReport,
        )
    except (UnicodeError, ValueError) as exc:
        raise ValueError(f"Release export report is invalid: {export_reference.path}") from exc
    if captured_report != report:
        raise ValueError("Release export report differs from its retained evidence reference")
    if report.status != "PASS" or report.issues or not report.source.clean:
        raise ValueError("Release BOM requires a passing export report from clean source")
    if report.source.commit is None:
        raise ValueError("Release BOM export report has no source commit")
    expected_sha256 = report.artifacts_sha256.get("assembly/bom.csv")
    if expected_sha256 is None:
        raise ValueError("Release export report does not identify assembly/bom.csv")
    artifact_path: RepositoryPath = (
        (report_path.parent / "assembly/bom.csv").relative_to(root.resolve()).as_posix()
    )
    bom_path = repo_path(root, artifact_path)
    content, _ = read_regular_bytes(bom_path)
    observed_sha256 = digest_bytes(content)
    if observed_sha256 != expected_sha256:
        raise ValueError("Release BOM bytes differ from the retained export artifact digest")
    rows = _parse_bom_population(content, bom_path)
    return NativeReleaseBomPopulation(
        artifact_path=artifact_path,
        artifact_sha256=observed_sha256,
        export_report_path=export_reference.path,
        export_report_sha256=export_reference.sha256,
        project_id=report.project_id,
        source_commit=report.source.commit,
        project_configuration_identity=report.project_configuration_identity,
        assembly_variant=report.assembly_variant,
        part_ids_by_reference=rows,
    )


def _parse_bom_population(content: bytes, path: Path) -> PartPopulation:
    try:
        document = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: native BOM is not UTF-8 CSV") from exc
    reader = csv.DictReader(StringIO(document, newline=""))
    if reader.fieldnames != ["Reference", "Value", "Footprint", "PartID", "DNP"]:
        raise ValueError(f"{path}: unexpected native BOM columns")
    actual: dict[Identifier, Reference] = {}
    for row in reader:
        reference, part_id = row["Reference"], row["PartID"]
        if not reference or not part_id or reference in actual:
            raise ValueError(f"{path}: duplicate or incomplete BOM reference {reference!r}")
        actual[reference] = part_id
    return MappingProxyType(actual)


def expected_board_population(
    product: ProductRecord,
    variant_id: str,
    project_id: str,
    *,
    occurrence_index: ProductOccurrenceIndex | None = None,
) -> ExpectedPartPopulation | None:
    """Resolve the fitted reference/part identities for every included board occurrence."""
    variant = next((item for item in product.variants if item.id == variant_id), None)
    if variant is None:
        raise ValueError(f"Unknown product variant {product.id}:{variant_id}")
    board_assemblies = {
        assembly.id: assembly
        for assembly in product.assemblies
        if assembly.project_id == project_id
    }
    populations: list[ExpectedPartPopulation] = []
    instance_index = (
        occurrences(product)
        if occurrence_index is None
        else occurrences_for(product, occurrence_index)
    )
    for path, occurrence in instance_index.items():
        assembly = board_assemblies.get(occurrence.item)
        if assembly is None or excluded(path, variant):
            continue
        population: ExpectedPartPopulation = {}
        for member in assembly.members:
            if not excluded(f"{path}.{member.ref}", variant):
                population[member.ref] = member.item
        populations.append(population)
    if not populations:
        return None
    if any(population != populations[0] for population in populations[1:]):
        raise ValueError(
            f"Product {product.id}:{variant_id} uses different populations of "
            f"board {project_id}; prepare separate board variants"
        )
    return populations[0]


def verify_board_population(
    products: Iterable[ProductRecord],
    selections: tuple[ReleaseVariant, ...],
    project_id: str,
    bom_path: Path,
    *,
    product_sources: Mapping[Identifier, ProductSourceIdentity] | None = None,
) -> None:
    """Require a native fitted BOM to agree with selected product part identities."""
    content, _ = read_regular_bytes(bom_path)
    source = NativeReleaseBomPopulation(
        artifact_path=bom_path.as_posix(),
        artifact_sha256=digest_bytes(content),
        export_report_path=None,
        export_report_sha256=None,
        project_id=None,
        source_commit=None,
        project_configuration_identity=None,
        assembly_variant=None,
        part_ids_by_reference=_parse_bom_population(content, bom_path),
    )
    verify_board_population_from_source(
        products,
        selections,
        project_id,
        source,
        product_sources=product_sources,
    )


def verify_board_population_from_source(
    products: Iterable[ProductRecord],
    selections: tuple[ReleaseVariant, ...],
    project_id: str,
    native_bom: NativeReleaseBomPopulation,
    *,
    product_sources: Mapping[Identifier, ProductSourceIdentity] | None = None,
) -> None:
    """Compare selected product identities with one retained, source-bound BOM."""
    if native_bom.project_id is not None and native_bom.project_id != project_id:
        raise ValueError("Native BOM source belongs to another project")
    selected: dict[Identifier, ProductRecord] = {product.id: product for product in products}
    expectations: list[tuple[str, PartPopulation]] = []
    occurrence_indexes: dict[Identifier, ProductOccurrenceIndex] = {}
    for choice in selections:
        product = selected.get(choice.product)
        if product is None:
            continue
        occurrence_index = None
        if product_sources is not None:
            occurrence_index = occurrence_indexes.get(product.id)
            if occurrence_index is None:
                source = product_sources.get(product.id)
                if source is None:
                    raise ValueError(f"Selected product has no source identity: {product.id}")
                occurrence_index = product_occurrence_index(source)
                occurrence_indexes[product.id] = occurrence_index
        expected = expected_board_population(
            product,
            choice.variant,
            project_id,
            occurrence_index=occurrence_index,
        )
        if expected is not None:
            expectations.append((f"{choice.product}:{choice.variant}", expected))
    if not expectations:
        return
    actual = native_bom.part_ids_by_reference
    for label, expected in expectations:
        if actual != expected:
            missing = sorted(expected.keys() - actual.keys())
            extra = sorted(actual.keys() - expected.keys())
            changed = sorted(
                ref for ref in actual.keys() & expected.keys() if actual[ref] != expected[ref]
            )
            raise ValueError(
                f"{project_id} native KiCad BOM differs from {label} product population: "
                f"missing={missing}, extra={extra}, changed_part_ids={changed}. "
                "Review product exclusions, KiCad DNP/variant overrides and PART_ID fields"
            )
