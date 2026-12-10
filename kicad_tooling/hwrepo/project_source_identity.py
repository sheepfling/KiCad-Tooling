"""Capture one project's current declared source identity."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from .model_primitives import Digest
from .project_configuration_sources import capture_project_configuration_by_id
from .project_source_hashes import hash_project_sources
from .source_state_models import CurrentProjectSourceIdentity, SourceHashInventory

ProjectSourceRelation = Literal["CURRENT", "HISTORICAL", "UNKNOWN"]


def current_project_source_identity(root: Path, project_id: str) -> CurrentProjectSourceIdentity:
    """Pair declared project-source hashes with the selected manifest digest."""
    sources = capture_project_configuration_by_id(root, project_id)
    sources.require_current(root, label="Project source identity configuration")
    return CurrentProjectSourceIdentity(
        source_hashes=hash_project_sources(root, sources.config.source_roots),
        project_manifest_sha256=sources.entry.source.sha256,
    )


def project_source_relation(
    snapshot_source_hashes: SourceHashInventory,
    snapshot_project_manifest_sha256: Digest,
    current: CurrentProjectSourceIdentity,
) -> ProjectSourceRelation:
    """Classify a saved source identity against one captured current identity."""
    if not snapshot_source_hashes:
        return "UNKNOWN"
    if (
        dict(snapshot_source_hashes) == dict(current.source_hashes)
        and snapshot_project_manifest_sha256 == current.project_manifest_sha256
    ):
        return "CURRENT"
    return "HISTORICAL"
