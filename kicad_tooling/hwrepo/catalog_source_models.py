"""Typed identities for source-bound project catalogs."""

from __future__ import annotations

from dataclasses import dataclass

from .model_primitives import Digest, RepositoryPath


@dataclass(frozen=True, slots=True)
class CatalogSourceIdentity:
    """Repository path and digest of the exact bytes parsed as one catalog."""

    path: RepositoryPath
    sha256: Digest
