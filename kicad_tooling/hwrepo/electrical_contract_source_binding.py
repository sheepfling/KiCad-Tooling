"""Typed source identity shared by electrical-contract coverage consumers."""

from __future__ import annotations

from dataclasses import dataclass

from .model_primitives import Digest, RepositoryPath


@dataclass(frozen=True, slots=True)
class ElectricalContractSourceIdentity:
    """Exact repository-relative path and digest of the current electrical contract."""

    path: RepositoryPath
    sha256: Digest


def electrical_contract_source_matches(
    source_path: str | None,
    source_sha256: str | None,
    current: ElectricalContractSourceIdentity | None,
) -> bool:
    """Return whether coverage names the exact currently inspected contract source."""
    return current is not None and source_path == current.path and source_sha256 == current.sha256
