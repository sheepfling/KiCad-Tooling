"""Compatibility facade for release preparation and retained evidence paths."""

from __future__ import annotations

from pathlib import Path

from .product_repository_models import ProductRepository as ProductRepository  # noqa: PLC0414
from .release_artifact_inputs import (
    capture_release_artifact_inventory,
    require_release_artifact_inventory,
)
from .release_contract_models import ReleaseManifest
from .release_population import verify_board_population
from .release_preparation import artifact_kind, prepare, prepare_request, reference, run_native
from .release_repository import (
    ReleaseRepositoryCapture,
    configured_toolchains,
    load_release_repository_capture,
    selected_products,
    selected_project_records,
)
from .release_scope import (
    SelectedReleaseScope,
    capture_selected_scope,
    resolve_variants,
    selected_projects,
    selected_scope,
)


def retained_paths(root: Path, manifest: ReleaseManifest) -> set[str]:
    """Close artifact inventories over every hashed native report dependency."""
    if manifest.evidence is None:
        raise ValueError("Candidate lacks evidence")
    capture = capture_release_artifact_inventory(root, manifest)
    require_release_artifact_inventory(capture)
    return set(capture.files_sha256)


__all__ = (
    "ProductRepository",
    "ReleaseRepositoryCapture",
    "SelectedReleaseScope",
    "artifact_kind",
    "capture_release_artifact_inventory",
    "capture_selected_scope",
    "configured_toolchains",
    "load_release_repository_capture",
    "prepare",
    "prepare_request",
    "reference",
    "require_release_artifact_inventory",
    "resolve_variants",
    "retained_paths",
    "run_native",
    "selected_products",
    "selected_project_records",
    "selected_projects",
    "selected_scope",
    "verify_board_population",
)
