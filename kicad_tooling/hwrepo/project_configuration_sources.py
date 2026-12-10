"""Capture the source documents that project configuration projects from."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import cast

from .catalog_source_documents import (
    CatalogSourceDocument,
    read_catalog_document,
    require_catalog_document_current,
)
from .catalog_source_models import CatalogSourceIdentity
from .contracts import repo_path
from .discovery import (
    ProjectConfigDocument,
    ProjectRegistryEntry,
    ProjectRegistrySnapshot,
    load_project_config_document_from_snapshot,
    load_registry_snapshot,
    require_project_config_document_current,
    require_project_registry_snapshot_current,
)
from .project_configuration_identity_models import (
    ProjectConfigurationFileIdentity,
    ProjectConfigurationIdentity,
)
from .project_models import ProjectConfig, ProjectRecord, ToolchainRecord, ToolchainsCatalog
from .selection import UnknownProjectError
from .source_state_models import SourceHashInventory


@dataclass(frozen=True, slots=True)
class ProjectConfigurationSources:
    """One project configuration bound to its selected manifest, contract, and toolchain catalog."""

    registry: ProjectRegistrySnapshot
    entry: ProjectRegistryEntry
    toolchains_document: CatalogSourceDocument[ToolchainsCatalog]
    config_document: ProjectConfigDocument

    def __post_init__(self) -> None:
        if self.entry not in self.registry.entries:
            raise ValueError("Project configuration entry must belong to the captured registry")
        if self.toolchains_document.source.path != self.registry.registry.catalogs.toolchains:
            raise ValueError("Project toolchain source must come from the captured registry")
        if self.config_document.project_id != self.entry.record.id:
            raise ValueError("Project config must belong to the captured registry entry")
        config = self.config_document.value
        matches = tuple(
            item
            for item in self.toolchains_document.value.toolchains
            if item.id == config.toolchain_id
        )
        if len(matches) != 1:
            raise ValueError("Project config must select one captured toolchain")
        toolchain = matches[0]
        if (
            config.kicad_version != toolchain.kicad_version
            or config.cli_profile != toolchain.cli_profile
            or config.image != toolchain.image
        ):
            raise ValueError("Project config must project the captured toolchain values")

    @property
    def project(self) -> ProjectRecord:
        """Return the project record selected by the captured registry."""
        return self.entry.record

    @property
    def config(self) -> ProjectConfig:
        """Return config parsed from the captured manifest and checks contract."""
        return self.config_document.value

    @property
    def toolchain(self) -> ToolchainRecord:
        """Return the unique toolchain projected by this config from the captured catalog."""
        return next(
            item
            for item in self.toolchains_document.value.toolchains
            if item.id == self.config.toolchain_id
        )

    @property
    def toolchains_catalog_source(self) -> CatalogSourceIdentity:
        """Return the identity of the exact toolchain-catalog bytes used for projection."""
        return self.toolchains_document.source

    @property
    def identity(self) -> ProjectConfigurationIdentity:
        """Return role-tagged identities for the exact direct configuration inputs."""
        return ProjectConfigurationIdentity(
            project_id=self.project.id,
            toolchain_id=self.config.toolchain_id,
            project_manifest=ProjectConfigurationFileIdentity(
                path=self.entry.source.path,
                sha256=self.entry.source.sha256,
            ),
            checks_contract=ProjectConfigurationFileIdentity(
                path=self.config_document.test_contract.source.path,
                sha256=self.config_document.test_contract.source.sha256,
            ),
            toolchains_catalog=ProjectConfigurationFileIdentity(
                path=self.toolchains_document.source.path,
                sha256=self.toolchains_document.source.sha256,
            ),
        )

    @property
    def source_hashes(self) -> SourceHashInventory:
        """Return the direct inputs that determine the selected project configuration."""
        return self.identity.source_hashes

    def require_current(self, root: Path, *, label: str = "Project configuration") -> None:
        """Reject changes to the registry, manifest, checks contract, or selected catalog."""
        try:
            require_project_registry_snapshot_current(root, self.registry)
            require_project_config_document_current(root, self.config_document)
            require_catalog_document_current(
                root,
                self.toolchains_document,
                label="Project toolchain catalog",
            )
        except ValueError as exc:
            cause: OSError | ValueError | None = cast(OSError | ValueError | None, exc.__cause__)
            if isinstance(cause, OSError):
                raise OSError(f"{label} source is unavailable: {exc}") from exc
            raise ValueError(f"{label} source changed during operation: {exc}") from exc


@dataclass(frozen=True, slots=True)
class ProjectConfigurationSelection:
    """One registry/catalog capture with source-bound configs for selected projects."""

    registry: ProjectRegistrySnapshot
    toolchains_document: CatalogSourceDocument[ToolchainsCatalog]
    projects: tuple[ProjectConfigurationSources, ...]

    def __post_init__(self) -> None:
        if self.toolchains_document.source.path != self.registry.registry.catalogs.toolchains:
            raise ValueError(
                "Project configuration selection must use its registry toolchain catalog"
            )
        projects = tuple(self.projects)
        project_ids = tuple(item.project.id for item in projects)
        if len(project_ids) != len(set(project_ids)):
            raise ValueError("Project configuration selection cannot contain duplicate IDs")
        if any(
            item.registry is not self.registry
            or item.toolchains_document is not self.toolchains_document
            for item in projects
        ):
            raise ValueError(
                "Selected project configs must share one registry and toolchain capture"
            )
        object.__setattr__(self, "projects", projects)

    @classmethod
    def from_project(cls, sources: ProjectConfigurationSources) -> ProjectConfigurationSelection:
        """Wrap an existing single-project capture without rereading any source."""
        return cls(
            registry=sources.registry,
            toolchains_document=sources.toolchains_document,
            projects=(sources,),
        )

    @property
    def project_ids(self) -> tuple[str, ...]:
        """Return the selected project IDs in request order."""
        return tuple(item.project.id for item in self.projects)

    @property
    def identities(self) -> tuple[ProjectConfigurationIdentity, ...]:
        """Return selected project identities in the same order as the capture."""
        return tuple(item.identity for item in self.projects)

    def project(self, project_id: str) -> ProjectConfigurationSources | None:
        """Return a selected project's exact config capture, if it is in this selection."""
        return next((item for item in self.projects if item.project.id == project_id), None)

    def for_projects(self, project_ids: tuple[str, ...]) -> ProjectConfigurationSelection:
        """Project an exact subset without recapturing its authored sources."""
        requested_ids = tuple(dict.fromkeys(project_ids))
        selected = tuple(self.project(project_id) for project_id in requested_ids)
        if any(sources is None for sources in selected):
            missing = next(
                project_id
                for project_id, sources in zip(requested_ids, selected, strict=True)
                if sources is None
            )
            raise ValueError(f"Project configuration selection does not contain project {missing}")
        return ProjectConfigurationSelection(
            registry=self.registry,
            toolchains_document=self.toolchains_document,
            projects=tuple(sources for sources in selected if sources is not None),
        )

    def capture_additional_projects(
        self,
        root: Path,
        project_ids: tuple[str, ...],
    ) -> ProjectConfigurationSelection:
        """Capture more project configs while retaining this registry and catalog identity."""
        root = root.resolve()
        self.require_current(root, label="Project configuration selection")
        projects = list(self.projects)
        selected_ids = set(self.project_ids)
        for project_id in dict.fromkeys(project_ids):
            if project_id in selected_ids:
                continue
            entry = self.registry.by_id.get(project_id)
            if entry is None:
                raise UnknownProjectError(project_id)
            projects.append(
                _capture_project_configuration(
                    root,
                    self.registry,
                    entry,
                    self.toolchains_document,
                )
            )
            selected_ids.add(project_id)
        selection = ProjectConfigurationSelection(
            registry=self.registry,
            toolchains_document=self.toolchains_document,
            projects=tuple(projects),
        )
        selection.require_current(root, label="Extended project configuration selection")
        return selection

    def require_scope(
        self,
        project_ids: tuple[str, ...] | None,
        *,
        label: str,
    ) -> None:
        """Require a consumer's selected projects to match this capture exactly."""
        if project_ids is None or set(project_ids) != set(self.project_ids):
            raise ValueError(f"{label} scope must match its captured project configuration")

    def require_contains_scope(
        self,
        project_ids: tuple[str, ...],
        *,
        label: str,
    ) -> None:
        """Require this capture to contain every project a consumer will inspect."""
        missing = set(project_ids) - set(self.project_ids)
        if missing:
            raise ValueError(
                f"{label} scope is missing captured project configuration: {sorted(missing)}"
            )

    def require_current(self, root: Path, *, label: str = "Project configuration") -> None:
        """Recheck shared sources once and every selected project's checks contract."""
        if self.projects:
            self.projects[0].require_current(root, label=label)
            for sources in self.projects[1:]:
                require_project_config_document_current(root, sources.config_document)
            return
        try:
            require_project_registry_snapshot_current(root, self.registry)
            require_catalog_document_current(
                root,
                self.toolchains_document,
                label="Project toolchain catalog",
            )
        except ValueError as exc:
            cause: OSError | ValueError | None = cast(OSError | ValueError | None, exc.__cause__)
            if isinstance(cause, OSError):
                raise OSError(f"{label} source is unavailable: {exc}") from exc
            raise ValueError(f"{label} source changed during operation: {exc}") from exc


def _capture_project_configuration(
    root: Path,
    registry: ProjectRegistrySnapshot,
    entry: ProjectRegistryEntry,
    toolchains_document: CatalogSourceDocument[ToolchainsCatalog],
) -> ProjectConfigurationSources:
    config_document = load_project_config_document_from_snapshot(
        root,
        entry,
        toolchains_document.value,
    )
    return ProjectConfigurationSources(
        registry=registry,
        entry=entry,
        toolchains_document=toolchains_document,
        config_document=config_document,
    )


def capture_project_configuration_selection(
    root: Path,
    project_ids: tuple[str, ...],
    *,
    registry_snapshot: ProjectRegistrySnapshot | None = None,
) -> ProjectConfigurationSelection:
    """Capture one registry and toolchain catalog for a selected project batch."""
    root = root.resolve()
    registry = registry_snapshot or load_registry_snapshot(root)
    requested_ids = tuple(dict.fromkeys(project_ids))
    entries = tuple(registry.by_id.get(project_id) for project_id in requested_ids)
    if any(entry is None for entry in entries):
        unknown = next(
            project_id
            for project_id, entry in zip(requested_ids, entries, strict=True)
            if entry is None
        )
        raise UnknownProjectError(unknown)
    toolchains_document = read_catalog_document(
        root,
        registry.registry.catalogs.toolchains,
        ToolchainsCatalog,
    )
    projects = tuple(
        _capture_project_configuration(root, registry, entry, toolchains_document)
        for entry in entries
        if entry is not None
    )
    selection = ProjectConfigurationSelection(
        registry=registry,
        toolchains_document=toolchains_document,
        projects=projects,
    )
    selection.require_current(root)
    return selection


def capture_project_configuration_by_id(
    root: Path,
    project_id: str,
) -> ProjectConfigurationSources:
    """Capture project configuration for one registry-selected project ID."""
    return capture_project_configuration_selection(root, (project_id,)).projects[0]


def capture_project_configuration_by_manifest(
    root: Path,
    manifest_path: str | Path,
) -> ProjectConfigurationSources:
    """Capture configuration for the exact manifest path selected by a caller."""
    root = root.resolve()
    requested = Path(manifest_path)
    if requested.is_absolute():
        try:
            requested = requested.relative_to(root)
        except ValueError as exc:
            raise ValueError("Project manifest must remain inside the repository root") from exc
    selected_path = repo_path(root, requested.as_posix()).relative_to(root).as_posix()
    registry = load_registry_snapshot(root)
    entries = tuple(entry for entry in registry.entries if entry.source.path == selected_path)
    if len(entries) != 1:
        raise ValueError(
            f"Project manifest is not selected exactly once by the registry: {selected_path}"
        )
    toolchains_document = read_catalog_document(
        root,
        registry.registry.catalogs.toolchains,
        ToolchainsCatalog,
    )
    sources = _capture_project_configuration(root, registry, entries[0], toolchains_document)
    sources.require_current(root)
    return sources
