"""Project one selected product variant into an offline authored-relationship view."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .artifact_access import read_regular_bytes
from .contracts import model_json_bytes, repo_path, write_model
from .discovery import (
    ProjectRegistrySnapshot,
    load_registry_snapshot,
    require_project_registry_snapshot_current,
)
from .evidence import digest
from .generation import harness_schedule, system_view
from .layout import CONFIG_NAME, within_roots
from .model_primitives import Digest, RepositoryPath
from .product import (
    load_repository,
    validate_product,
)
from .product_catalog_inputs import (
    ProductCatalogInputs,
    capture_product_catalog_inputs,
    require_product_catalog_inputs_current,
)
from .product_harness_observations import (
    ProductHarnessObservationCapture,
    build_product_harness_observations,
)
from .product_models import (
    AssemblyKind,
    ProductInstancePath,
    ProductRecord,
    Terminal,
    Variant,
)
from .product_occurrences import (
    ProductOccurrenceIndex,
    excluded,
    occurrences,
    occurrences_for,
    product_occurrence_index,
)
from .product_source_inputs import (
    ProductFileIdentity,
    ProductIndexDocument,
    capture_product_source,
    parse_product_index_document,
    read_product_source,  # noqa: F401  # pyright: ignore[reportUnusedImport]
    require_product_file_current,
    require_product_index_document_current,
)
from .product_validation_inputs import (
    ProductSupportingFileCapture,
    capture_product_supporting_files,
    require_product_supporting_files_current,
)
from .product_visual_html import render_product_visual
from .product_visual_models import (
    ProductProjectIdentity,
    ProductVisualEndpoint,
    ProductVisualInstance,
    ProductVisualRelation,
    ProductVisualReport,
)
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    capture_project_configuration_selection,
)
from .project_models import ProjectKind
from .project_source_hashes import hash_project_sources as hashes
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import freeze_path_digest_inventory


def _endpoint(
    terminal_id: str,
    terminals: Mapping[str, Terminal],
    known_paths: AbstractSet[str],
    variant: Variant,
) -> ProductVisualEndpoint:
    terminal = terminals.get(terminal_id)
    if terminal is None:
        return ProductVisualEndpoint(terminal_id=terminal_id, status="MISSING")
    status = (
        "MISSING"
        if terminal.instance not in known_paths
        else "OMITTED"
        if excluded(terminal.instance, variant)
        else "RESOLVED"
    )
    return ProductVisualEndpoint(
        terminal_id=terminal.id,
        instance=terminal.instance,
        pin=terminal.pin,
        interface_id=terminal.interface_id,
        interface_pin=terminal.interface_pin,
        status=status,
    )


def _relationships(
    product: ProductRecord, variant: Variant, known_paths: AbstractSet[str]
) -> tuple[ProductVisualRelation, ...]:
    terminals = {terminal.id: terminal for terminal in product.terminals}
    harnesses = {harness.id: harness for harness in product.harnesses}
    result: list[ProductVisualRelation] = []
    for connection in sorted(product.connections, key=lambda item: item.id):
        start = _endpoint(connection.from_terminal, terminals, known_paths, variant)
        end = _endpoint(connection.to_terminal, terminals, known_paths, variant)
        harness = harnesses.get(connection.harness) if connection.harness else None
        unresolved = (
            start.status == "MISSING"
            or end.status == "MISSING"
            or (connection.harness is not None and harness is None)
            or (harness is not None and harness.instance not in known_paths)
            or (harness is not None and excluded(harness.instance, variant))
            or (variant.id in connection.variants and "OMITTED" in (start.status, end.status))
        )
        population = (
            "UNRESOLVED"
            if unresolved
            else "INCLUDED"
            if variant.id in connection.variants
            else "OMITTED"
        )
        result.append(
            ProductVisualRelation(
                id=connection.id,
                kind=connection.kind.value,
                from_endpoint=start,
                to_endpoint=end,
                harness=connection.harness,
                assurance=connection.assurance.value,
                evidence=connection.evidence,
                population=population,
            )
        )
    return tuple(result)


def project_instances(
    product: ProductRecord,
    variant: Variant,
    parts: AbstractSet[str],
    *,
    occurrence_index: ProductOccurrenceIndex | None = None,
) -> tuple[ProductVisualInstance, ...]:
    expanded = (
        occurrences(product)
        if occurrence_index is None
        else occurrences_for(product, occurrence_index)
    )
    assemblies = {assembly.id: assembly for assembly in product.assemblies}
    result: list[ProductVisualInstance] = []
    for path, occurrence in expanded.items():
        assembly = assemblies.get(occurrence.item)
        parent_path, separator, _ = path.rpartition(".")
        kind: Literal["BUILT", "PHANTOM", "PURCHASED", "PART", "UNRESOLVED"]
        if assembly is None:
            kind = "PART" if occurrence.item in parts else "UNRESOLVED"
        elif assembly.kind is AssemblyKind.BUILT:
            kind = "BUILT"
        elif assembly.kind is AssemblyKind.PHANTOM:
            kind = "PHANTOM"
        else:
            kind = "PURCHASED"
        result.append(
            ProductVisualInstance(
                path=path,
                parent=ProductInstancePath(parent_path) if separator else None,
                item=occurrence.item,
                quantity=occurrence.quantity,
                kind=kind,
                population="OMITTED" if excluded(path, variant) else "INCLUDED",
                project_id=assembly.project_id if assembly is not None else None,
            )
        )
    return tuple(result)


def _project_identities(
    root: Path,
    ids: AbstractSet[str],
    project_configuration_selection: ProjectConfigurationSelection,
    source_hashes: MutableMapping[RepositoryPath, Digest],
) -> tuple[ProductProjectIdentity, ...]:
    projects = {
        item.id: item for item in project_configuration_selection.registry.registry.projects
    }
    result: list[ProductProjectIdentity] = []
    for project_id in sorted(ids):
        project = projects.get(project_id)
        if project is None:
            result.append(
                ProductProjectIdentity(
                    project_id=project_id,
                    status="MISSING",
                    issue="Project ID is absent from the configured discovery catalog.",
                )
            )
            continue
        captured = project_configuration_selection.project(project_id)
        if captured is None:
            result.append(
                ProductProjectIdentity(
                    project_id=project_id,
                    config_path=project.config,
                    status="UNAVAILABLE",
                    issue="Project configuration was not included in the captured selection.",
                )
            )
            continue
        try:
            current = hashes(root, captured.config.source_roots)
            config_source = captured.config_document.test_contract.source
            source_hashes.update(captured.source_hashes)
            source_hashes.update(current)
            result.append(
                ProductProjectIdentity(
                    project_id=project_id,
                    config_path=config_source.path,
                    config_sha256=config_source.sha256,
                    source_hashes=current,
                    status="CURRENT",
                )
            )
        except (OSError, ValueError) as exc:
            result.append(
                ProductProjectIdentity(
                    project_id=project_id,
                    config_path=project.config,
                    status="UNAVAILABLE",
                    issue=str(exc),
                )
            )
    return tuple(result)


@dataclass(frozen=True, slots=True)
class ProductVisualFreshnessEvidence:
    """Retain every selected source and receipt that authorizes a product view."""

    root: Path
    registry_snapshot: ProjectRegistrySnapshot
    catalog_inputs: ProductCatalogInputs
    index_document: ProductIndexDocument
    product_file: ProductFileIdentity
    supporting_files: ProductSupportingFileCapture
    project_configuration_selection: ProjectConfigurationSelection
    project_ids: frozenset[str]
    projects: tuple[ProductProjectIdentity, ...]
    harness_observations: ProductHarnessObservationCapture

    def verify(self) -> None:
        """Reject changed authored sources, project scopes, or selected receipts."""
        require_project_registry_snapshot_current(self.root, self.registry_snapshot)
        require_product_catalog_inputs_current(
            self.root, self.registry_snapshot, self.catalog_inputs
        )
        require_product_index_document_current(self.root, self.index_document)
        require_product_file_current(self.root, self.product_file)
        require_product_supporting_files_current(self.root, self.supporting_files)
        self.project_configuration_selection.require_current(
            self.root,
            label="Product visual project configuration",
        )
        refreshed_projects = _project_identities(
            self.root,
            self.project_ids,
            self.project_configuration_selection,
            {},
        )
        if refreshed_projects != self.projects:
            raise ValueError("Product or project source changed during visual export")
        self.harness_observations.verify()


def build_product_visual(
    root: Path,
    product_id: str,
    variant_id: str,
    output: Path | None = None,
    *,
    electrical_receipts: Mapping[str, Path] | None = None,
) -> ProductVisualReport:
    """Render authored product links and optional, source-bound board endpoint observations."""
    root = root.resolve()
    registry_snapshot = load_registry_snapshot(root)
    configuration = registry_snapshot.discovery.repository_configuration.value.layout
    index_path = repo_path(root, configuration.products)
    index_bytes, _ = read_regular_bytes(index_path, maximum=2 * 1024 * 1024)
    index_document = parse_product_index_document(root, configuration.products, index_bytes)
    index = index_document.value
    matches = [entry for entry in index.products if entry.id == product_id]
    if len(matches) != 1:
        raise ValueError(f"Select one indexed product ID: {product_id}")
    entry = matches[0]
    if (
        not any(
            within_roots(entry.path, (directory,))
            and len(Path(entry.path).relative_to(directory).parts) == 2
            for directory in configuration.product_roots
        )
        or Path(entry.path).name != "product.json"
    ):
        raise ValueError("Indexed product must live in a configured product island")
    product_path = repo_path(root, entry.path)
    product_capture = capture_product_source(product_path, entry.path)
    product_source = product_capture.source
    product_bytes = product_capture.content
    product = product_source.record
    supporting_files = capture_product_supporting_files(root, product)
    if product.id != product_id:
        raise ValueError("Indexed product identity differs from its record")
    selected_variants = [item for item in product.variants if item.id == variant_id]
    if len(selected_variants) != 1:
        raise ValueError(f"Select one declared product variant: {variant_id}")
    variant = selected_variants[0]
    registry = registry_snapshot.registry
    project_ids = set(entry.project_ids) | {
        assembly.project_id for assembly in product.assemblies if assembly.project_id is not None
    }
    product_view_project_ids = {
        project.id
        for project in registry.projects
        if project.kind in {ProjectKind.SYSTEM_WIRING, ProjectKind.HARNESS_INTERFACE}
    }
    known_project_ids = {project.id for project in registry.projects}
    project_configuration_selection = capture_project_configuration_selection(
        root,
        tuple(sorted(product_view_project_ids | (project_ids & known_project_ids))),
        registry_snapshot=registry_snapshot,
    )
    catalog_inputs = capture_product_catalog_inputs(
        root,
        registry_snapshot,
        retain_parts_bytes=True,
    )
    parts_document = catalog_inputs.parts
    parts_bytes = parts_document.content
    if parts_bytes is None:
        raise ValueError("Product visualization requires the captured parts catalog bytes")
    baseline = (
        configuration.discovery,
        configuration.products,
        registry.catalogs.parts,
        registry.catalogs.interfaces,
        entry.path,
    )
    captured_hashes: dict[RepositoryPath, Digest] = {
        registry_snapshot.discovery.source.path: registry_snapshot.discovery.source.sha256,
        index_document.source.path: index_document.source.sha256,
        catalog_inputs.parts.source.path: catalog_inputs.parts.source.sha256,
        catalog_inputs.interfaces.source.path: catalog_inputs.interfaces.source.sha256,
        product_source.path: product_source.sha256,
    }
    source_hashes: dict[RepositoryPath, Digest] = {name: captured_hashes[name] for name in baseline}
    layout_source = registry_snapshot.discovery.repository_configuration.source
    if layout_source.sha256 is not None:
        source_hashes[CONFIG_NAME] = layout_source.sha256
    source_hashes.update(
        {
            item.path: item.identity.sha256
            for item in supporting_files.files
            if item.identity is not None
        }
    )
    # Load shared typed catalogs without validating unrelated product islands.
    repository = load_repository(
        root,
        (),
        registry_snapshot=registry_snapshot,
        product_index_document=index_document,
        catalog_inputs=catalog_inputs,
        related_project_configuration_selection=project_configuration_selection,
    )
    policy_issues = validate_product(
        root,
        product,
        repository.parts,
        repository.interfaces,
        repository.projects,
        project_configuration_selection=project_configuration_selection,
        supporting_files=supporting_files,
    )
    issues = [f"{issue.code} at {issue.location}: {issue.message}" for issue in policy_issues]
    try:
        instances = project_instances(
            product,
            variant,
            set(repository.parts),
            occurrence_index=product_occurrence_index(product_source),
        )
    except ValueError as exc:
        instances = ()
        issues.append(f"Assembly hierarchy cannot be expanded: {exc}")
    known_paths = {item.path for item in instances}
    relations = _relationships(product, variant, known_paths)
    projects = _project_identities(
        root,
        project_ids,
        project_configuration_selection,
        source_hashes,
    )
    for project in projects:
        if project.issue:
            issues.append(f"Project {project.project_id}: {project.issue}")
    harness_observations = build_product_harness_observations(
        root,
        product,
        variant,
        instances,
        projects,
        project_ids,
        registry,
        electrical_receipts,
        project_configuration_selection=project_configuration_selection,
    )
    unresolved = sum(item.population == "UNRESOLVED" for item in relations)
    if unresolved:
        issues.append(f"{unresolved} authored relation(s) have unresolved references.")
    if not instances:
        issues.append("Assembly hierarchy is unavailable; inspect the product record.")
    projection_available = not issues
    system = system_view(product, variant) if projection_available else None
    schedule = harness_schedule(product, variant) if projection_available else None
    system_bytes = model_json_bytes(system) if system is not None else None
    schedule_bytes = model_json_bytes(schedule) if schedule is not None else None

    freshness = ProductVisualFreshnessEvidence(
        root=root,
        registry_snapshot=registry_snapshot,
        catalog_inputs=catalog_inputs,
        index_document=index_document,
        product_file=ProductFileIdentity(path=product_source.path, sha256=product_source.sha256),
        supporting_files=supporting_files,
        project_configuration_selection=project_configuration_selection,
        project_ids=frozenset(project_ids),
        projects=projects,
        harness_observations=harness_observations,
    )
    freshness.verify()
    target = output or Path("build/product-visual") / f"{product_id}-{variant_id}-{uuid4().hex[:8]}"
    with staged_source_bound_receipt(freshness, product_id, target) as publication:
        directory = publication.staging_directory
        (directory / "product.json").write_bytes(product_bytes)
        (directory / "product-index.json").write_bytes(index_bytes)
        (directory / "parts-catalog.json").write_bytes(parts_bytes)
        if system_bytes is not None:
            (directory / "system.json").write_bytes(system_bytes)
        if schedule_bytes is not None:
            (directory / "harness-schedule.json").write_bytes(schedule_bytes)
        report = ProductVisualReport(
            product_id=product_id,
            product_revision=product.revision,
            variant_id=variant.id,
            variant_revision=variant.revision,
            status="CURRENT" if projection_available else "REVIEW",
            product_path=entry.path,
            product_sha256=product_source.sha256,
            parts_catalog_path=parts_document.source.path,
            parts_catalog_sha256=parts_document.source.sha256,
            source_hashes=source_hashes,
            projects=projects,
            harness_board_evidence=harness_observations.projects,
            harness_endpoint_observations=harness_observations.endpoints,
            observation_status=harness_observations.observation_status,
            observed_board_endpoints=harness_observations.observed_board_endpoints,
            instances=instances,
            relations=relations,
            harnesses=schedule.rows if schedule is not None else (),
            system_projection=system_bytes is not None,
            harness_projection=schedule_bytes is not None,
            open_items=product.blocking_issues,
            issues=tuple(issues),
            output_directory=str(publication.output_directory),
        )
        (directory / "index.html").write_text(render_product_visual(report, root), encoding="utf-8")
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory(
                    {path.name: digest(path) for path in directory.iterdir()}
                )
            }
        )
        write_model(directory / "product-visual.json", report)
    return report
