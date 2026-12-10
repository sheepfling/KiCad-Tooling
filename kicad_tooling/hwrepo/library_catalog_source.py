"""Source-bound reads for the project-owned shared-library catalog."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .catalog_source_documents import (
    CatalogSourceIdentity,
    read_catalog_document,
    require_catalog_source_current,
)
from .discovery import ProjectRegistrySnapshot
from .library_catalog_models import LibrariesCatalog
from .model_primitives import Digest, RepositoryPath


@dataclass(frozen=True, slots=True)
class LibraryCatalogSource:
    """Validated library records paired with the exact repository bytes read."""

    path: RepositoryPath
    sha256: Digest
    catalog: LibrariesCatalog


def capture_library_catalog_source(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot,
) -> LibraryCatalogSource:
    """Read the catalog selected by one captured project-registry snapshot."""
    root = root.resolve()
    path = registry_snapshot.registry.catalogs.libraries
    try:
        document = read_catalog_document(root, path, LibrariesCatalog)
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return LibraryCatalogSource(
        path=document.source.path,
        sha256=document.source.sha256,
        catalog=document.value,
    )


def require_library_catalog_source_current(
    root: Path,
    source: LibraryCatalogSource,
) -> None:
    """Reject use of catalog records after their configured source has changed."""
    require_catalog_source_current(
        root,
        CatalogSourceIdentity(path=source.path, sha256=source.sha256),
        label="Library catalog",
    )
