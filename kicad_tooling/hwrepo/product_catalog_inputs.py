"""Typed parts and interface catalogs captured from one project registry."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .catalog_source_documents import (
    CatalogSourceDocument,
    read_catalog_document,
    require_catalog_document_current,
)
from .discovery import ProjectRegistrySnapshot
from .interface_catalog_models import InterfacesCatalog
from .part_catalog_models import PartsCatalog

PRODUCT_VISUAL_PARTS_LIMIT = 8 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class ResolvedProductCatalogs:
    """Resolved typed catalog values and their optional captured sources."""

    inputs: ProductCatalogInputs | None
    parts: PartsCatalog
    interfaces: InterfacesCatalog


@dataclass(frozen=True, slots=True)
class ProductCatalogInputs:
    """The exact typed catalog sources used to validate product records."""

    parts: CatalogSourceDocument[PartsCatalog]
    interfaces: CatalogSourceDocument[InterfacesCatalog]

    def __post_init__(self) -> None:
        if self.parts.source.path == self.interfaces.source.path:
            raise ValueError("Parts and interface catalogs must have distinct source paths")


def capture_product_catalog_inputs(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot,
    *,
    retain_parts_bytes: bool = False,
) -> ProductCatalogInputs:
    """Capture both catalogs using the routes declared by one registry snapshot."""
    catalogs = registry_snapshot.registry.catalogs
    parts = read_catalog_document(
        root,
        catalogs.parts,
        PartsCatalog,
        maximum_bytes=PRODUCT_VISUAL_PARTS_LIMIT if retain_parts_bytes else None,
        retain_content=retain_parts_bytes,
    )
    interfaces = read_catalog_document(root, catalogs.interfaces, InterfacesCatalog)
    return ProductCatalogInputs(parts=parts, interfaces=interfaces)


def resolve_product_catalogs(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot,
    *,
    inputs: ProductCatalogInputs | None = None,
    parts: PartsCatalog | None = None,
    interfaces: InterfacesCatalog | None = None,
) -> ResolvedProductCatalogs:
    """Resolve explicit typed catalogs or capture the missing source documents."""
    if inputs is None and (parts is None or interfaces is None):
        inputs = capture_product_catalog_inputs(root, registry_snapshot)
    if inputs is not None:
        catalogs = registry_snapshot.registry.catalogs
        if inputs.parts.source.path != catalogs.parts:
            raise ValueError("Captured parts catalog path differs from registry configuration")
        if inputs.interfaces.source.path != catalogs.interfaces:
            raise ValueError("Captured interface catalog path differs from registry configuration")
        if parts is not None and parts != inputs.parts.value:
            raise ValueError("Supplied parts catalog differs from its captured source")
        if interfaces is not None and interfaces != inputs.interfaces.value:
            raise ValueError("Supplied interface catalog differs from its captured source")
        return ResolvedProductCatalogs(
            inputs=inputs,
            parts=inputs.parts.value,
            interfaces=inputs.interfaces.value,
        )
    if parts is None or interfaces is None:
        raise ValueError("Product loading requires both typed catalog values")
    return ResolvedProductCatalogs(inputs=None, parts=parts, interfaces=interfaces)


def require_product_catalog_inputs_current(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot,
    inputs: ProductCatalogInputs,
) -> None:
    """Validate catalog routes and freshness against the same registry capture."""
    catalogs = registry_snapshot.registry.catalogs
    if inputs.parts.source.path != catalogs.parts:
        raise ValueError("Captured parts catalog path differs from registry configuration")
    if inputs.interfaces.source.path != catalogs.interfaces:
        raise ValueError("Captured interface catalog path differs from registry configuration")
    require_catalog_document_current(root, inputs.parts, label="Parts catalog")
    require_catalog_document_current(root, inputs.interfaces, label="Interface catalog")
