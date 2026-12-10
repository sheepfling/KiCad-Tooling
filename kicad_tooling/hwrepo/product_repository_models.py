"""Typed result records for product repository composition."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import TypeAlias

from .interface_catalog_models import InterfaceRecord
from .model_primitives import Identifier
from .part_catalog_models import PartRecordIndex
from .policy_issue_models import PolicyIssue
from .product_catalog_inputs import ProductCatalogInputs
from .product_models import ProductRecord
from .product_source_inputs import (
    ProductFileIdentity,
    ProductIndexDocument,
    ProductRecordInput,
    ProductSourceIdentity,
    product_record_freshness_issues,
    require_product_file_current,
    require_product_index_document_current,
)
from .product_validation_inputs import (
    ProductSupportingFileCapture,
    require_product_supporting_files_current,
)
from .project_models import ProjectRecord

ProductProjectScopeIndex: TypeAlias = Mapping[Identifier, tuple[Identifier, ...]]
ProductInterfaceIndex: TypeAlias = Mapping[Identifier, InterfaceRecord]
ProjectRecordIndex: TypeAlias = Mapping[Identifier, ProjectRecord]
ProductSourceIndex: TypeAlias = Mapping[Identifier, ProductSourceIdentity]
ProductSupportingFileIndex: TypeAlias = Mapping[Identifier, ProductSupportingFileCapture]


def _empty_product_supporting_files() -> dict[Identifier, ProductSupportingFileCapture]:
    return {}


@dataclass(frozen=True, slots=True)
class ProductRepository:
    """Validated records and read-only lookup snapshots bound to captured inputs."""

    products: tuple[ProductRecord, ...]
    product_project_ids: ProductProjectScopeIndex
    parts: PartRecordIndex
    interfaces: ProductInterfaceIndex
    projects: ProjectRecordIndex
    product_sources: ProductSourceIndex
    issues: tuple[PolicyIssue, ...]
    record_inputs: tuple[ProductRecordInput, ...] = ()
    product_index_document: ProductIndexDocument | None = None
    catalog_inputs: ProductCatalogInputs | None = None
    product_supporting_files: ProductSupportingFileIndex = field(
        default_factory=_empty_product_supporting_files
    )

    def __post_init__(self) -> None:
        """Detach each lookup from its builder and prevent post-capture mutation."""
        project_scope = MappingProxyType(
            {
                product_id: tuple(project_ids)
                for product_id, project_ids in self.product_project_ids.items()
            }
        )
        if self.product_index_document is not None:
            authored_scope = {
                entry.id: entry.project_ids for entry in self.product_index_document.value.products
            }
            if dict(project_scope) != authored_scope:
                raise ValueError("Product project scope differs from the captured product index")
        parts = dict(self.parts)
        interfaces = dict(self.interfaces)
        projects = dict(self.projects)
        product_sources = dict(self.product_sources)
        supporting_files: dict[Identifier, ProductSupportingFileCapture] = dict(
            self.product_supporting_files
        )
        if any(part_id != part.id for part_id, part in parts.items()):
            raise ValueError("Part index keys must match their record IDs")
        if any(interface_id != interface.id for interface_id, interface in interfaces.items()):
            raise ValueError("Interface index keys must match their record IDs")
        if any(project_id != project.id for project_id, project in projects.items()):
            raise ValueError("Project index keys must match their record IDs")
        if any(product_id != source.record.id for product_id, source in product_sources.items()):
            raise ValueError("Product source index keys must match their record IDs")
        if self.record_inputs:
            captured_sources = {
                source.record.id: source
                for record_input in self.record_inputs
                if (source := record_input.source) is not None
            }
            if product_sources != captured_sources:
                raise ValueError("Product source index differs from captured product records")
        if self.catalog_inputs is not None:
            captured_parts = {part.id: part for part in self.catalog_inputs.parts.value.parts}
            if parts != captured_parts:
                raise ValueError("Part index differs from the captured parts catalog")
            captured_interfaces = {
                interface.id: interface
                for interface in self.catalog_inputs.interfaces.value.interfaces
            }
            if interfaces != captured_interfaces:
                raise ValueError("Interface index differs from the captured interface catalog")
        if any(
            product_id != capture.product_id for product_id, capture in supporting_files.items()
        ):
            raise ValueError("Product supporting-file captures must match their product IDs")
        object.__setattr__(self, "product_project_ids", project_scope)
        object.__setattr__(self, "parts", MappingProxyType(parts))
        object.__setattr__(self, "interfaces", MappingProxyType(interfaces))
        object.__setattr__(self, "projects", MappingProxyType(projects))
        object.__setattr__(self, "product_sources", MappingProxyType(product_sources))
        object.__setattr__(self, "product_supporting_files", MappingProxyType(supporting_files))

    def require_sources_current(self, root: Path) -> None:
        """Require the selected product index, records, and support files to remain current."""
        if self.product_index_document is not None:
            require_product_index_document_current(root, self.product_index_document)
        record_issues = product_record_freshness_issues(root, self.record_inputs)
        if record_issues:
            raise ValueError(record_issues[0])
        if not self.record_inputs:
            for source in self.product_sources.values():
                require_product_file_current(
                    root,
                    ProductFileIdentity(path=source.path, sha256=source.sha256),
                )
        for capture in self.product_supporting_files.values():
            require_product_supporting_files_current(root, capture)
