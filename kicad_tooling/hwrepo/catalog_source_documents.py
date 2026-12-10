"""Stable reads and freshness checks for typed project catalogs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

from .catalog_source_models import CatalogSourceIdentity
from .content_digest import digest_bytes
from .contracts import parse_model_text, read_regular_bytes, repo_path
from .model_primitives import Digest, RepositoryPath

Catalog = TypeVar("Catalog", bound=BaseModel)


class CatalogSource(Protocol):
    """Path and digest fields shared by source-bound catalog records."""

    @property
    def path(self) -> RepositoryPath: ...

    @property
    def sha256(self) -> Digest: ...


@dataclass(frozen=True, slots=True)
class CatalogSourceDocument(Generic[Catalog]):
    """Validated catalog value paired with its exact source identity."""

    source: CatalogSourceIdentity
    value: Catalog
    maximum_bytes: int | None = None
    content: bytes | None = None

    def __post_init__(self) -> None:
        if self.maximum_bytes is not None and self.maximum_bytes < 0:
            raise ValueError("Catalog byte limit cannot be negative")
        if self.content is not None:
            if self.maximum_bytes is None:
                raise ValueError("Retained catalog content requires an explicit byte limit")
            if len(self.content) > self.maximum_bytes:
                raise ValueError("Captured catalog content exceeds its byte limit")
            if digest_bytes(self.content) != self.source.sha256:
                raise ValueError("Captured catalog content differs from its source digest")


def read_catalog_document(
    root: Path,
    value: RepositoryPath,
    model: type[Catalog],
    *,
    maximum_bytes: int | None = None,
    retain_content: bool = False,
) -> CatalogSourceDocument[Catalog]:
    """Read stable JSON bytes once, validate them, and retain their source identity."""
    if retain_content and maximum_bytes is None:
        raise ValueError("Retaining catalog content requires an explicit byte limit")
    root = root.resolve()
    path = repo_path(root, value)
    content, _ = read_regular_bytes(path, maximum_bytes)
    catalog = parse_model_text(content.decode("utf-8"), model)
    source = CatalogSourceIdentity(
        path=path.relative_to(root).as_posix(),
        sha256=digest_bytes(content),
    )
    return CatalogSourceDocument(
        source=source,
        value=catalog,
        maximum_bytes=maximum_bytes,
        content=content if retain_content else None,
    )


def require_catalog_source_current(
    root: Path,
    source: CatalogSource,
    *,
    maximum_bytes: int | None = None,
    label: str = "Catalog",
) -> None:
    """Reject a catalog source that no longer contains its captured bytes."""
    path = repo_path(root.resolve(), source.path)
    try:
        content, _ = read_regular_bytes(path, maximum_bytes)
    except (OSError, ValueError) as exc:
        raise ValueError(f"{label} source is unavailable: {source.path}: {exc}") from exc
    if digest_bytes(content) != source.sha256:
        raise ValueError(f"{label} source changed during operation: {source.path}")


def require_catalog_document_current(
    root: Path,
    document: CatalogSourceDocument[Catalog],
    *,
    label: str = "Catalog",
) -> None:
    """Recheck a captured document with the same path and byte limit."""
    require_catalog_source_current(
        root,
        document.source,
        maximum_bytes=document.maximum_bytes,
        label=label,
    )
