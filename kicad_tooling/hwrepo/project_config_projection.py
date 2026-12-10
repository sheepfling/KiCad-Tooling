"""Pure projections from one project manifest into shared tooling records."""

from __future__ import annotations

from pathlib import Path

from .contracts import repo_path
from .model_primitives import RepositoryPath
from .project_models import (
    ProjectConfig,
    ProjectManifest,
    ProjectRecord,
    ProjectTestContract,
    ToolchainsCatalog,
)


def local_name(root: Path, directory: Path, name: str) -> str:
    """Resolve a portable project-local path without permitting parent traversal."""
    return repo_path(directory, name).relative_to(root.resolve()).as_posix()


def project_record(root: Path, path: Path, manifest: ProjectManifest) -> ProjectRecord:
    """Project one captured manifest into its registry-facing record."""
    return ProjectRecord(
        id=manifest.id,
        kind=manifest.kind,
        status=manifest.status,
        assurance_profile=manifest.assurance_profile,
        config=path.relative_to(root).as_posix(),
        project=local_name(root, path.parent, manifest.project),
        component_identity=manifest.component_identity,
        tags=manifest.tags,
        interfaces=manifest.interfaces,
        library_ids=manifest.library_ids,
        mechanical_handoff=(
            None
            if manifest.mechanical_handoff is None
            else local_name(root, path.parent, manifest.mechanical_handoff)
        ),
        governance_record=(
            None
            if manifest.governance_record is None
            else local_name(root, path.parent, manifest.governance_record)
        ),
    )


def build_project_config(
    root: Path,
    manifest_path: RepositoryPath,
    manifest: ProjectManifest,
    toolchains: ToolchainsCatalog,
    contract: ProjectTestContract,
) -> ProjectConfig:
    """Project captured policy models into the selected project's runtime config."""
    root = root.resolve()
    path = repo_path(root, manifest_path)
    matching = [record for record in toolchains.toolchains if record.id == manifest.toolchain_id]
    if len(matching) != 1:
        raise ValueError(f"Need one declared toolchain: {manifest.toolchain_id}")
    toolchain = matching[0]
    return ProjectConfig(
        schema_version="1",
        project_id=manifest.id,
        kind=manifest.kind,
        component_identity=manifest.component_identity,
        assurance_profile=manifest.assurance_profile,
        not_for_manufacture=manifest.assurance_profile != "production",
        toolchain_id=toolchain.id,
        kicad_version=toolchain.kicad_version,
        cli_profile=toolchain.cli_profile,
        image=toolchain.image,
        project=local_name(root, path.parent, manifest.project),
        source_roots=tuple(local_name(root, path.parent, name) for name in manifest.source_roots)
        + manifest.shared_source_roots,
        required_inputs=tuple(
            local_name(root, path.parent, name) for name in manifest.required_inputs
        )
        + manifest.shared_inputs,
        validation=contract.validation,
        electrical=(
            None
            if contract.electrical is None
            else local_name(root, path.parent, contract.electrical)
        ),
        design_lint=contract.design_lint,
        interfaces=manifest.interfaces,
        connector_reviews=manifest.connector_reviews,
        connector_inventory_review=manifest.connector_inventory_review,
    )
