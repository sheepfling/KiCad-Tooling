"""Deterministic typed review projections; procurement rows never authorize a build."""

from __future__ import annotations

import hashlib
import os
import platform
import stat
import tempfile
from collections.abc import Set as AbstractSet
from pathlib import Path
from uuid import uuid4

from ..git import git_output
from . import __version__
from .contracts import read_model, repo_path, write_model
from .discovery import (
    load_registry_snapshot,
    require_project_registry_snapshot_current,
    settings,
)
from .evidence import digest as file_digest
from .generation_output_inputs import (
    GenerationOutputInputs,
    capture_generation_output_inputs,
    require_generation_output_inputs_current,
)
from .generation_outputs import (
    ExpectedGeneratedFilesByRepositoryPath,
    bom_rows,
    csv_bytes,
    csv_cell,
    electrical_view,
    expected_outputs_from_repository,
    harness_schedule,
    harness_schedule_csv_bytes,
    library_sbom_from_catalog,
    model_json_bytes,
    schema_json_bytes,
    system_view,
)
from .generation_snapshot_models import (
    SnapshotManifest,
    SnapshotVerification,
)
from .layout import CONFIG_NAME, layout
from .library_catalog_models import LibrarySbom
from .library_catalog_source import (
    capture_library_catalog_source,
    require_library_catalog_source_current,
)
from .model_primitives import Digest, RepositoryPath
from .project_configuration_sources import ProjectConfigurationSelection
from .repository import ephemeral
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory

__all__ = [
    "bom_rows",
    "check_generation",
    "csv_bytes",
    "csv_cell",
    "drift",
    "electrical_view",
    "expected_outputs",
    "generate",
    "harness_schedule",
    "harness_schedule_csv_bytes",
    "library_sbom",
    "model_json_bytes",
    "schema_json_bytes",
    "snapshot",
    "system_view",
    "verify_snapshot",
]


def _project_generation_outputs(
    inputs: GenerationOutputInputs,
) -> ExpectedGeneratedFilesByRepositoryPath:
    """Keep generation coordinators on the same pure repository projection."""
    return expected_outputs_from_repository(
        inputs.repository,
        inputs.selected_project_ids,
        library_catalog=inputs.library_catalog,
    )


def library_sbom(root: Path) -> LibrarySbom:
    """Compatibility adapter for the configured, source-bound library catalog."""
    snapshot = load_registry_snapshot(root)
    source = capture_library_catalog_source(root, snapshot)
    result = library_sbom_from_catalog(source.catalog)
    require_project_registry_snapshot_current(root, snapshot)
    require_library_catalog_source_current(root, source)
    return result


def expected_outputs(
    root: Path,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> dict[str, bytes]:
    """Capture generation inputs, project them, and reject a stale source route."""
    inputs = capture_generation_output_inputs(
        root,
        selected_project_ids,
        project_configuration_selection=project_configuration_selection,
    )
    outputs = _project_generation_outputs(inputs)
    require_generation_output_inputs_current(root, inputs)
    return dict(outputs)


def drift(
    root: Path,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    output: Path | None = None,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> tuple[str, ...]:
    """Detect full or selected-product output drift without writing files."""
    inputs = capture_generation_output_inputs(
        root,
        selected_project_ids,
        project_configuration_selection=project_configuration_selection,
    )
    outputs = _project_generation_outputs(inputs)
    destination = root if output is None else output
    issues = [
        f"GENERATION_DRIFT: {name}"
        for name, expected in sorted(outputs.items())
        if not (path := repo_path(destination, name)).is_file() or path.read_bytes() != expected
    ]
    index_document = inputs.repository.product_index_document
    if index_document is None:
        raise ValueError("Cannot inspect stale outputs without a captured product index")
    directories = ["generated", "schemas"] if selected_project_ids is None else []
    directories.extend(
        f"{Path(entry.path).parent.as_posix()}/build"
        for entry in index_document.value.products
        if selected_project_ids is None or set(selected_project_ids).intersection(entry.project_ids)
    )
    found = {
        path.relative_to(destination).as_posix()
        for directory in directories
        for path in (destination / directory).rglob("*")
        if path.is_file()
        and path.relative_to(destination).as_posix()
        not in {"generated/README.md", "schemas/README.md"}
    }
    issues.extend(f"STALE_OUTPUT: {name}" for name in sorted(found - set(outputs)))
    require_generation_output_inputs_current(root, inputs)
    return tuple(issues)


def _read_generation_output(path: Path) -> bytes | None:
    """Capture one regular generated file without following a symlink."""
    if path.is_symlink():
        raise ValueError(f"Generated output path is a symlink: {path}")
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f"Generated output path is not a regular file: {path}")
    return path.read_bytes()


def _make_generation_parent(path: Path) -> tuple[Path, ...]:
    """Create missing output parents and return only directories made here."""
    created: list[Path] = []
    missing: list[Path] = []
    parent = path.parent
    while not parent.exists():
        missing.append(parent)
        parent = parent.parent
    for directory in reversed(missing):
        try:
            directory.mkdir()
        except FileExistsError:
            continue
        created.append(directory)
    return tuple(created)


def _replace_generation_output(path: Path, content: bytes) -> None:
    """Replace one output atomically while retaining existing permission bits."""
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(content)
        if path.exists():
            temporary.chmod(stat.S_IMODE(path.stat().st_mode))
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _publish_generation_outputs(
    root: Path,
    destination: Path,
    inputs: GenerationOutputInputs,
    outputs: ExpectedGeneratedFilesByRepositoryPath,
) -> tuple[str, ...]:
    """Publish captured projections and roll back if freshness or a write fails."""
    destinations = {name: repo_path(destination, name) for name in outputs}
    previous = {name: _read_generation_output(path) for name, path in destinations.items()}
    created_directories: list[Path] = []
    published: list[str] = []
    try:
        require_generation_output_inputs_current(root, inputs)
        for name in sorted(outputs):
            path = destinations[name]
            created_directories.extend(_make_generation_parent(path))
            if _read_generation_output(path) != previous[name]:
                raise ValueError(f"Generated output changed during operation: {name}")
            _replace_generation_output(path, outputs[name])
            published.append(name)
            if _read_generation_output(path) != outputs[name]:
                raise ValueError(f"Generated output changed while publishing: {name}")
        for name, path in destinations.items():
            if _read_generation_output(path) != outputs[name]:
                raise ValueError(f"Generated output changed before publication completed: {name}")
        require_generation_output_inputs_current(root, inputs)
    except BaseException as error:
        rollback_failures: list[str] = []
        for name in reversed(published):
            path = destinations[name]
            try:
                current = _read_generation_output(path)
                if current != outputs[name]:
                    raise ValueError(f"{name} changed externally; retained for recovery")
                old = previous[name]
                if old is None:
                    path.unlink()
                else:
                    _replace_generation_output(path, old)
            except (OSError, ValueError) as rollback_error:
                rollback_failures.append(str(rollback_error))
        for directory in reversed(created_directories):
            try:
                directory.rmdir()
            except FileNotFoundError:
                pass
            except OSError as rollback_error:
                rollback_failures.append(
                    f"could not remove empty generation directory {directory}: {rollback_error}"
                )
        if rollback_failures:
            raise ValueError(
                f"Generation publication failed: {error}. Recovery needs review: "
                + "; ".join(rollback_failures)
            ) from error
        raise
    return tuple(sorted(outputs))


def generate(
    root: Path,
    output: Path | None = None,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> tuple[str, ...]:
    """Write validated projections only; intentional stale files remain for review."""
    inputs = capture_generation_output_inputs(
        root,
        selected_project_ids,
        project_configuration_selection=project_configuration_selection,
    )
    outputs = _project_generation_outputs(inputs)
    destination = root if output is None else output
    return _publish_generation_outputs(root, destination, inputs, outputs)


def check_generation(
    root: Path,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> tuple[str, ...]:
    """Regenerate in isolation and compare an independent pass, without cached outputs."""
    with tempfile.TemporaryDirectory(prefix="kicad-generation-") as temporary:
        output = Path(temporary).resolve()
        generate(
            root,
            output,
            selected_project_ids,
            project_configuration_selection=project_configuration_selection,
        )
        return drift(
            root,
            selected_project_ids,
            output=output,
            project_configuration_selection=project_configuration_selection,
        )


def _git(root: Path, *args: str) -> str:
    return git_output(root, *args)


def _snapshot_git_identity(root: Path) -> tuple[str, str]:
    """Capture the commit and exact porcelain status used by one snapshot."""
    return (
        _git(root, "rev-parse", "HEAD"),
        _git(root, "status", "--porcelain=v1", "--untracked-files=all"),
    )


def _snapshot_source_hashes(
    root: Path,
    directories: AbstractSet[str],
    explicit_files: tuple[str, ...],
) -> SourceHashInventory:
    """Capture the configured snapshot source scope as one exact path map."""
    sources: set[Path] = set()
    for directory in sorted(directories):
        for path in repo_path(root, directory).rglob("*"):
            name = path.relative_to(root).as_posix()
            if ephemeral(name):
                continue
            path = repo_path(root, name)
            if path.is_file():
                sources.add(path)
    for name in explicit_files:
        path = repo_path(root, name)
        if path.is_file():
            sources.add(path)
    source_hashes: dict[RepositoryPath, Digest] = {
        path.relative_to(root).as_posix(): file_digest(path) for path in sorted(sources)
    }
    return freeze_path_digest_inventory(source_hashes)


def snapshot(root: Path, output: Path) -> SnapshotManifest:
    """Write a retained integrity manifest; it explicitly is not release evidence."""
    root, output = root.resolve(), output.resolve()
    inputs = capture_generation_output_inputs(root)
    outputs = _project_generation_outputs(inputs)
    if output == root or (root in output.parents and not output.is_relative_to(root / "build")):
        raise ValueError("In-repository review output must be under build/")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite retained evidence: {output}")
    configuration = layout(root)
    policy = settings(root)
    directories = {
        "catalog",
        "products",
        "projects",
        "examples",
        "libraries",
        "tools",
        "tests",
        ".github",
        "docs",
        "templates",
        *policy.project_roots,
        *configuration.product_roots,
        *configuration.library_roots,
        configuration.templates,
        configuration.workflow_docs,
    }
    library_source = inputs.library_catalog_source
    if library_source is None:
        raise ValueError("Full snapshot capture requires the library catalog source")
    explicit_files = (
        configuration.discovery,
        configuration.products,
        configuration.team_policy,
        policy.catalogs.parts,
        policy.catalogs.interfaces,
        policy.catalogs.libraries,
        policy.catalogs.toolchains,
        policy.catalogs.release_policies,
        "README.md",
        "AGENTS.md",
        "CLAUDE.md",
        "CHANGELOG.md",
        ".gitattributes",
        ".gitignore",
        "pyproject.toml",
        "template-adoption.json",
        CONFIG_NAME,
        library_source.path,
    )
    source_hashes = _snapshot_source_hashes(root, directories, explicit_files)
    commit, git_status = _snapshot_git_identity(root)
    manifest = SnapshotManifest(
        commit=commit,
        working_tree_clean=not bool(git_status),
        git_status=git_status,
        python_version=platform.python_version(),
        policy_version=__version__,
        products=tuple(product.id for product in inputs.repository.products),
        checks={
            "product_policy": "PASS",
            "kicad": "NOT_RUN",
            "mechanical_fit": "NOT_RUN",
            "human_review": "NOT_RUN",
        },
        sources_sha256=source_hashes,
        artifacts_sha256={
            name: hashlib.sha256(content).hexdigest() for name, content in sorted(outputs.items())
        },
    )
    require_generation_output_inputs_current(root, inputs)
    if _snapshot_git_identity(root) != (commit, git_status):
        raise ValueError("Snapshot repository identity changed during capture")
    if _snapshot_source_hashes(root, directories, explicit_files) != source_hashes:
        raise ValueError("Snapshot source inventory changed during capture")
    output.mkdir(parents=True, exist_ok=False)
    for name, content in outputs.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    write_model(output / "manifest.json", manifest)
    return manifest


def verify_snapshot(output: Path) -> SnapshotVerification:
    """Check retained bytes and inventory, not authenticity or source reproduction."""
    manifest = read_model(output / "manifest.json", SnapshotManifest)
    for name, expected in manifest.artifacts_sha256.items():
        if file_digest(repo_path(output, name)) != expected:
            raise ValueError(f"Artifact hash mismatch: {name}")
    actual = {path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file()}
    if actual != set(manifest.artifacts_sha256) | {"manifest.json"}:
        raise ValueError("Retained artifact inventory differs")
    return SnapshotVerification(
        status="PASS",
        artifacts=len(manifest.artifacts_sha256),
        scope="artifact_integrity_only_not_authenticity_or_source_reconstruction",
    )
