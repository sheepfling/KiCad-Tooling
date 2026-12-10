"""Capture and recheck the authored inputs used by 3D model-map operations."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from .catalog_source_documents import (
    CatalogSourceDocument,
    read_catalog_document,
    require_catalog_document_current,
)
from .content_digest import digest_bytes
from .contracts import parse_model_text, read_regular_bytes, repo_path
from .discovery import (
    load_registry_snapshot,
    require_project_config_document_current,
)
from .library_catalog_models import LibrariesCatalog
from .model_inventory import ModelInventorySource, capture_model_inventory_source
from .model_population_sources import ModelSourceResolution
from .model_primitives import Digest, RepositoryPath
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_models import ProjectManifest, ProjectRegistry
from .three_d_models import ModelMap


@dataclass(frozen=True, slots=True)
class ModelPopulationManifestSource:
    """The selected manifest value and bytes used by a model-population route."""

    path: RepositoryPath
    content: bytes
    sha256: Digest
    value: ProjectManifest

    def __post_init__(self) -> None:
        if digest_bytes(self.content) != self.sha256:
            raise ValueError("Model-population manifest digest differs from captured bytes")


@dataclass(frozen=True, slots=True)
class ModelPopulationMapSource:
    """A file-backed map paired with the exact typed value parsed from it."""

    path: Path
    sha256: Digest
    value: ModelMap


@dataclass(frozen=True, slots=True)
class ModelPopulationAssetSource:
    """Exact reviewed model bytes and their repository path identity."""

    path: RepositoryPath
    manifest_input_path: str
    content: bytes
    sha256: Digest

    def __post_init__(self) -> None:
        if digest_bytes(self.content) != self.sha256:
            raise ValueError("Model-population asset digest differs from captured bytes")


@dataclass(frozen=True, slots=True)
class ModelPopulationInputs:
    """One captured configuration, board, manifest, map, catalog, and asset set."""

    root: Path
    configuration: ProjectConfigurationSources
    library_catalog: CatalogSourceDocument[LibrariesCatalog]
    board: ModelInventorySource
    manifest: ModelPopulationManifestSource
    map_value: ModelMap | None = None
    map_source: ModelPopulationMapSource | None = None
    assets: tuple[ModelPopulationAssetSource, ...] = ()

    def __post_init__(self) -> None:
        if self.root != self.root.resolve():
            raise ValueError("Model-population root must be resolved")
        if self.manifest.path != self.configuration.entry.source.path:
            raise ValueError("Captured manifest must match the selected registry entry")
        if self.manifest.sha256 != self.configuration.entry.source.sha256:
            raise ValueError("Captured manifest must match the selected registry digest")
        if (
            self.board.board
            != Path(self.configuration.project.project).with_suffix(".kicad_pcb").as_posix()
        ):
            raise ValueError("Captured board must match the selected project record")
        if (
            self.library_catalog.source.path
            != self.configuration.registry.registry.catalogs.libraries
        ):
            raise ValueError("Library catalog must match the captured registry route")
        if self.map_source is not None and self.map_value != self.map_source.value:
            raise ValueError("Captured map value must match its file source")
        manifest_paths = tuple(asset.manifest_input_path for asset in self.assets)
        if len(manifest_paths) != len(set(manifest_paths)):
            raise ValueError("Model-population asset sources must have unique manifest paths")

    @property
    def registry(self) -> ProjectRegistry:
        """Return the registry projection used to select this project."""
        return self.configuration.registry.registry

    @classmethod
    def capture(
        cls,
        root: Path,
        project_id: str,
        map_input: Path | ModelMap | None = None,
    ) -> ModelPopulationInputs:
        """Read each route input stably and parse only its captured bytes."""
        root = root.resolve()
        configuration = capture_project_configuration_by_id(root, project_id)
        manifest_path = repo_path(root, configuration.entry.source.path)
        manifest_read = read_regular_bytes(manifest_path)
        manifest_digest = digest_bytes(manifest_read.content)
        if manifest_digest != configuration.entry.source.sha256:
            raise ValueError("Project manifest changed while capturing model-population inputs")
        try:
            manifest = parse_model_text(manifest_read.content.decode("utf-8"), ProjectManifest)
        except (UnicodeError, ValueError) as exc:
            raise ValueError(f"{manifest_path}: {exc}") from exc
        if manifest != configuration.entry.manifest:
            raise ValueError("Captured project manifest differs from the selected registry entry")

        board_path = Path(configuration.project.project).with_suffix(".kicad_pcb")
        board_name = repo_path(root, board_path.as_posix()).relative_to(root).as_posix()
        board = capture_model_inventory_source(root, board_name)
        library_catalog = read_catalog_document(
            root,
            configuration.registry.registry.catalogs.libraries,
            LibrariesCatalog,
        )

        map_value: ModelMap | None = None
        map_source: ModelPopulationMapSource | None = None
        if isinstance(map_input, ModelMap):
            map_value = map_input
        elif map_input is not None:
            map_path = map_input if map_input.is_absolute() else root / map_input
            map_read = read_regular_bytes(map_path)
            try:
                map_value = parse_model_text(map_read.content.decode("utf-8"), ModelMap)
            except (UnicodeError, ValueError) as exc:
                raise ValueError(f"{map_path}: {exc}") from exc
            map_source = ModelPopulationMapSource(
                path=map_path,
                sha256=digest_bytes(map_read.content),
                value=map_value,
            )
        if map_value is not None and map_value.project_id != project_id:
            raise ValueError(
                f"Map project {map_value.project_id!r} differs from selected project {project_id!r}"
            )

        inputs = cls(
            root=root,
            configuration=configuration,
            library_catalog=library_catalog,
            board=board,
            manifest=ModelPopulationManifestSource(
                path=configuration.entry.source.path,
                content=manifest_read.content,
                sha256=manifest_digest,
                value=manifest,
            ),
            map_value=map_value,
            map_source=map_source,
        )
        inputs.require_current(root)
        return inputs

    def with_assets(self, resolutions: tuple[ModelSourceResolution, ...]) -> ModelPopulationInputs:
        """Capture each distinct reviewed model file from stable regular bytes."""
        by_path: dict[str, ModelPopulationAssetSource] = {}
        for resolution in resolutions:
            name = resolution.manifest_input_path
            if name in by_path:
                continue
            path = resolution.model_path.relative_to(self.root).as_posix()
            content = read_regular_bytes(resolution.model_path).content
            by_path[name] = ModelPopulationAssetSource(
                path=path,
                manifest_input_path=name,
                content=content,
                sha256=digest_bytes(content),
            )
        return replace(self, assets=tuple(by_path[name] for name in sorted(by_path)))

    def asset(self, name: RepositoryPath) -> ModelPopulationAssetSource:
        """Return one captured model asset by its manifest input path."""
        asset = next((item for item in self.assets if item.manifest_input_path == name), None)
        if asset is None:
            raise ValueError(f"Model source was not captured: {name}")
        return asset

    def require_current(
        self,
        root: Path,
        *,
        expected_board: bytes | None = None,
        expected_manifest: bytes | None = None,
    ) -> None:
        """Check captured inputs, allowing only an exact reviewed apply result."""
        root = root.resolve()
        if root != self.root:
            raise ValueError("Model-population inputs belong to another repository root")
        board_bytes = self.board.content if expected_board is None else expected_board
        manifest_bytes = self.manifest.content if expected_manifest is None else expected_manifest
        if (expected_board is None) != (expected_manifest is None):
            raise ValueError("Apply closeout requires both expected board and manifest bytes")

        if expected_manifest is None:
            self.configuration.require_current(root, label="Model-population configuration")
        else:
            self._require_registry_current_after_apply(root, manifest_bytes)

        require_catalog_document_current(
            root,
            self.library_catalog,
            label="Model library catalog",
        )
        self._require_bytes(root, self.board.board, board_bytes, "PCB source")
        self._require_bytes(root, self.manifest.path, manifest_bytes, "Project manifest")
        if self.map_source is not None:
            try:
                map_bytes = read_regular_bytes(self.map_source.path).content
            except (OSError, ValueError) as exc:
                raise ValueError(f"Model map source is unavailable: {exc}") from exc
            if digest_bytes(map_bytes) != self.map_source.sha256:
                raise ValueError("Model map changed during model-population operation")
        for asset in self.assets:
            self._require_bytes(root, asset.path, asset.content, "Model source")

    def _require_registry_current_after_apply(self, root: Path, expected_manifest: bytes) -> None:
        """Allow the selected manifest's reviewed additions and reject other drift."""
        require_project_config_document_current(root, self.configuration.config_document)
        require_catalog_document_current(
            root,
            self.configuration.toolchains_document,
            label="Project toolchain catalog",
        )
        current = load_registry_snapshot(root)
        expected_snapshot = self.configuration.registry
        if (
            current.discovery != expected_snapshot.discovery
            or current.registry.catalogs != expected_snapshot.registry.catalogs
            or set(current.by_id) != set(expected_snapshot.by_id)
        ):
            raise ValueError("Project registry changed during model-population apply")
        selected_id = self.configuration.project.id
        for project_id, previous in expected_snapshot.by_id.items():
            observed = current.by_id[project_id]
            if project_id == selected_id:
                if observed.record != previous.record:
                    raise ValueError(
                        "Selected project record changed during model-population apply"
                    )
                if (
                    observed.source.path != self.manifest.path
                    or observed.source.sha256 != digest_bytes(expected_manifest)
                ):
                    raise ValueError(
                        "Selected project manifest changed during model-population apply"
                    )
            elif observed != previous:
                raise ValueError(
                    f"Project manifest changed during model-population apply: {observed.source.path}"
                )

    @staticmethod
    def _require_bytes(
        root: Path,
        path: RepositoryPath,
        expected: bytes,
        label: str,
    ) -> None:
        try:
            current = read_regular_bytes(repo_path(root, path)).content
        except (OSError, ValueError) as exc:
            raise ValueError(f"{label} source is unavailable: {path}: {exc}") from exc
        if current != expected:
            raise ValueError(f"{label} changed during model-population operation: {path}")


def capture_model_population_assets(
    inputs: ModelPopulationInputs,
    resolutions: tuple[ModelSourceResolution, ...],
) -> ModelPopulationInputs:
    """Capture resolved model bytes on the same route as the reviewed plan."""
    return inputs.with_assets(resolutions)
