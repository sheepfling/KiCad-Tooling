"""Source-bound shared catalogs used to validate and prepare release candidates."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .discovery import ProjectRegistrySnapshot, require_project_registry_snapshot_current
from .interface_catalog_models import InterfacesCatalog
from .library_catalog_models import LibrariesCatalog
from .library_catalog_source import (
    LibraryCatalogSource,
    capture_library_catalog_source,
    require_library_catalog_source_current,
)
from .product_catalog_inputs import (
    ProductCatalogInputs,
    require_product_catalog_inputs_current,
)


@dataclass(frozen=True, slots=True)
class ReleaseCatalogInputs:
    """Product catalogs and shared libraries resolved through one registry route."""

    registry_snapshot: ProjectRegistrySnapshot
    product_catalog_inputs: ProductCatalogInputs
    library_catalog_source: LibraryCatalogSource

    def __post_init__(self) -> None:
        catalogs = self.registry_snapshot.registry.catalogs
        if self.library_catalog_source.path != catalogs.libraries:
            raise ValueError("Release library source differs from the captured registry route")
        if self.product_catalog_inputs.parts.source.path != catalogs.parts:
            raise ValueError("Release parts source differs from the captured registry route")
        if self.product_catalog_inputs.interfaces.source.path != catalogs.interfaces:
            raise ValueError("Release interface source differs from the captured registry route")

    @property
    def libraries(self) -> LibrariesCatalog:
        """Return library records from the retained source-bound catalog."""
        return self.library_catalog_source.catalog

    @property
    def interfaces(self) -> InterfacesCatalog:
        """Return interface records from the retained source-bound catalog."""
        return self.product_catalog_inputs.interfaces.value

    def require_current(self, root: Path) -> None:
        """Reject stale registry, parts, interface, or library catalog inputs."""
        require_project_registry_snapshot_current(root, self.registry_snapshot)
        require_product_catalog_inputs_current(
            root,
            self.registry_snapshot,
            self.product_catalog_inputs,
        )
        require_library_catalog_source_current(root, self.library_catalog_source)


def capture_release_catalog_inputs(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot,
    product_catalog_inputs: ProductCatalogInputs,
) -> ReleaseCatalogInputs:
    """Bind release catalog reads to the product repository's captured sources."""
    inputs = ReleaseCatalogInputs(
        registry_snapshot=registry_snapshot,
        product_catalog_inputs=product_catalog_inputs,
        library_catalog_source=capture_library_catalog_source(root, registry_snapshot),
    )
    inputs.require_current(root)
    return inputs
