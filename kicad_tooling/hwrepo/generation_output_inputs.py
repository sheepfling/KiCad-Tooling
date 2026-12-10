"""Capture and freshness checks for deterministic product-output inputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .discovery import (
    ProjectRegistrySnapshot,
    load_registry_snapshot,
    require_project_registry_snapshot_current,
)
from .library_catalog_models import LibrariesCatalog
from .library_catalog_source import (
    LibraryCatalogSource,
    capture_library_catalog_source,
    require_library_catalog_source_current,
)
from .product import load_repository
from .product_catalog_inputs import (
    ProductCatalogInputs,
    capture_product_catalog_inputs,
    require_product_catalog_inputs_current,
)
from .product_repository_models import ProductRepository
from .project_configuration_sources import ProjectConfigurationSelection


@dataclass(frozen=True, slots=True)
class GenerationOutputInputs:
    """One registry, product repository, product catalogs, and optional library catalog."""

    registry_snapshot: ProjectRegistrySnapshot
    repository: ProductRepository
    catalog_inputs: ProductCatalogInputs
    selected_project_ids: tuple[str, ...] | None
    library_catalog_source: LibraryCatalogSource | None
    project_configuration_selection: ProjectConfigurationSelection | None = None

    @property
    def library_catalog(self) -> LibrariesCatalog | None:
        """Return the captured catalog value without reopening its source."""
        if self.library_catalog_source is None:
            return None
        return self.library_catalog_source.catalog

    def __post_init__(self) -> None:
        needs_library_catalog = self.selected_project_ids is None
        if needs_library_catalog != (self.library_catalog_source is not None):
            raise ValueError("Only full generation captures require the library catalog")
        if self.repository.catalog_inputs is not self.catalog_inputs:
            raise ValueError("Repository and generation inputs must share one catalog capture")
        if self.project_configuration_selection is not None:
            if self.registry_snapshot is not self.project_configuration_selection.registry:
                raise ValueError(
                    "Generation and project configuration must share one registry capture"
                )
            self.project_configuration_selection.require_scope(
                self.selected_project_ids,
                label="Generation",
            )
        catalogs = self.registry_snapshot.registry.catalogs
        if (
            self.catalog_inputs.parts.source.path != catalogs.parts
            or self.catalog_inputs.interfaces.source.path != catalogs.interfaces
        ):
            raise ValueError("Product catalog sources must match the captured registry route")
        if (
            self.library_catalog_source is not None
            and self.library_catalog_source.path
            != self.registry_snapshot.registry.catalogs.libraries
        ):
            raise ValueError("Library catalog source must match the captured registry route")


def capture_generation_output_inputs(
    root: Path,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> GenerationOutputInputs:
    """Capture the registry, repository, and full-output catalog through one route."""
    root = root.resolve()
    if project_configuration_selection is not None:
        project_configuration_selection.require_scope(selected_project_ids, label="Generation")
        project_configuration_selection.require_current(
            root,
            label="Generation project configuration",
        )
        registry_snapshot = project_configuration_selection.registry
    else:
        registry_snapshot = load_registry_snapshot(root)
    library_source = (
        None
        if selected_project_ids is not None
        else capture_library_catalog_source(root, registry_snapshot)
    )
    catalog_inputs = capture_product_catalog_inputs(root, registry_snapshot)
    repository = load_repository(
        root,
        selected_project_ids,
        registry_snapshot=registry_snapshot,
        catalog_inputs=catalog_inputs,
        project_configuration_selection=project_configuration_selection,
    )
    inputs = GenerationOutputInputs(
        registry_snapshot=registry_snapshot,
        repository=repository,
        catalog_inputs=catalog_inputs,
        selected_project_ids=selected_project_ids,
        library_catalog_source=library_source,
        project_configuration_selection=project_configuration_selection,
    )
    require_generation_output_inputs_current(root, inputs)
    return inputs


def require_generation_output_inputs_current(
    root: Path,
    inputs: GenerationOutputInputs,
) -> None:
    """Recheck discovery and the optional catalog before publishing projections."""
    root = root.resolve()
    require_project_registry_snapshot_current(root, inputs.registry_snapshot)
    if inputs.project_configuration_selection is not None:
        inputs.project_configuration_selection.require_current(
            root,
            label="Generation project configuration",
        )
    inputs.repository.require_sources_current(root)
    require_product_catalog_inputs_current(root, inputs.registry_snapshot, inputs.catalog_inputs)
    if inputs.library_catalog_source is not None:
        require_library_catalog_source_current(root, inputs.library_catalog_source)
