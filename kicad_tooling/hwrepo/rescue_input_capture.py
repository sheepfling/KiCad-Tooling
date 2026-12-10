"""Capture and close out the selected-project data route for local rescue."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .catalog_source_documents import (
    CatalogSourceDocument,
    read_catalog_document,
)
from .contracts import parse_model_text, repo_path
from .diagnostic_input_identity import DiagnosticFileCapture, capture_diagnostic_file
from .discovery import (
    ProjectConfigDocument,
    ProjectDiscoveryDocument,
    manifest_paths,
    project_config_document_from_manifest,
    read_project_discovery,
)
from .layout import (
    RepositoryLayoutDocument,
    read_repository_layout,
)
from .model_primitives import RepositoryPath
from .project_models import ProjectConfig, ProjectManifest, ToolchainsCatalog
from .project_source_hashes import ProjectSourceInventoryInput, capture_project_source_inventory
from .rescue_input_identity import (
    RescueInputCaptureIssue,
    identity_for_file,
    identity_manifest,
    input_identity,
)
from .rescue_input_identity_models import (
    RescueInputFileIdentity,
    RescueInputIdentityManifest,
    RescueSourceFileIdentity,
)


@dataclass(frozen=True, slots=True)
class RescueProjectInputCapture:
    """Exact data consumed by one selected-project local inspection."""

    root: Path
    project_id: str
    selected_manifest: Path | None
    layout_document: RepositoryLayoutDocument | None
    discovery_document: ProjectDiscoveryDocument | None
    manifest_file: DiagnosticFileCapture | None
    manifest: ProjectManifest | None
    toolchain_catalog: CatalogSourceDocument[ToolchainsCatalog] | None
    config_document: ProjectConfigDocument | None
    source_inventory: ProjectSourceInventoryInput | None
    design_file: DiagnosticFileCapture | None
    cad_parser_inputs: tuple[tuple[RepositoryPath, DiagnosticFileCapture], ...]
    issues: tuple[RescueInputCaptureIssue, ...]
    identity_manifest: RescueInputIdentityManifest

    @property
    def config(self) -> ProjectConfig | None:
        return None if self.config_document is None else self.config_document.value


def _empty_capture(
    root: Path,
    project_id: str,
    issue: RescueInputCaptureIssue,
    *,
    selected_manifest: Path | None = None,
    layout_document: RepositoryLayoutDocument | None = None,
    discovery_document: ProjectDiscoveryDocument | None = None,
    manifest_file: DiagnosticFileCapture | None = None,
    manifest: ProjectManifest | None = None,
    toolchain_catalog: CatalogSourceDocument[ToolchainsCatalog] | None = None,
    inputs: tuple[RescueInputFileIdentity, ...] = (),
) -> RescueProjectInputCapture:
    manifest_path = (
        None if selected_manifest is None else selected_manifest.relative_to(root).as_posix()
    )
    current_inputs = list(inputs)
    if layout_document is not None:
        source = layout_document.source
        current_inputs.append(
            input_identity(
                "repository_layout",
                source.path,
                source.sha256,
                "DEFAULTED" if source.state == "DEFAULTED" else "AUTHORED",
            )
        )
    if discovery_document is not None:
        current_inputs.append(
            input_identity(
                "project_discovery",
                discovery_document.source.path,
                discovery_document.source.sha256,
                "CAPTURED",
            )
        )
    if manifest_file is not None:
        current_inputs.append(identity_for_file(root, "selected_manifest", manifest_file))
    if toolchain_catalog is not None:
        current_inputs.append(
            input_identity(
                "toolchain_catalog",
                toolchain_catalog.source.path,
                toolchain_catalog.source.sha256,
                "CAPTURED",
            )
        )
    return RescueProjectInputCapture(
        root=root,
        project_id=project_id,
        selected_manifest=selected_manifest,
        layout_document=layout_document,
        discovery_document=discovery_document,
        manifest_file=manifest_file,
        manifest=manifest,
        toolchain_catalog=toolchain_catalog,
        config_document=None,
        source_inventory=None,
        design_file=None,
        cad_parser_inputs=(),
        issues=(issue,),
        identity_manifest=identity_manifest(
            project_id,
            None if manifest_path is None else Path(manifest_path),
            complete=False,
            inputs=tuple(current_inputs),
            issues=(issue.observed,),
            closeout="INCOMPLETE",
        ),
    )


def _configuration_identities(
    root: Path,
    layout_document: RepositoryLayoutDocument,
    discovery_document: ProjectDiscoveryDocument,
    manifest_file: DiagnosticFileCapture,
    toolchains: CatalogSourceDocument[ToolchainsCatalog],
    config_document: ProjectConfigDocument,
) -> tuple[RescueInputFileIdentity, ...]:
    layout_source = layout_document.source
    layout_identity = input_identity(
        "repository_layout",
        layout_source.path,
        layout_source.sha256,
        "DEFAULTED" if layout_source.state == "DEFAULTED" else "AUTHORED",
    )
    return (
        layout_identity,
        input_identity(
            "project_discovery",
            discovery_document.source.path,
            discovery_document.source.sha256,
            "CAPTURED",
        ),
        identity_for_file(root, "selected_manifest", manifest_file),
        input_identity(
            "toolchain_catalog",
            toolchains.source.path,
            toolchains.source.sha256,
            "CAPTURED",
        ),
        input_identity(
            "test_contract",
            config_document.test_contract.source.path,
            config_document.test_contract.source.sha256,
            "CAPTURED",
        ),
    )


def _capture_selected_file(
    root: Path,
    name: RepositoryPath,
    role: Literal["selected_design", "cad_parser_input"],
    expected_digest: str,
) -> tuple[DiagnosticFileCapture | None, RescueInputCaptureIssue | None]:
    try:
        captured = capture_diagnostic_file(repo_path(root, name))
    except (OSError, ValueError) as exc:
        return None, RescueInputCaptureIssue(
            code="SELECTED_SOURCE_CHANGED",
            location=name,
            observed=f"Cannot capture selected input bytes: {exc}",
        )
    if captured.identity.sha256 != expected_digest:
        return captured, RescueInputCaptureIssue(
            code="SELECTED_SOURCE_CHANGED",
            location=name,
            observed="Captured parser bytes differ from the selected source inventory digest.",
        )
    return captured, None


def capture_rescue_project_inputs(root: Path, project_id: str) -> RescueProjectInputCapture:
    """Capture only one selected island, its direct policy, and consumed parser bytes."""
    root = root.resolve()
    layout_document: RepositoryLayoutDocument | None = None
    discovery_document: ProjectDiscoveryDocument | None = None
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", project_id) is None:
        issue = RescueInputCaptureIssue(
            code="RESCUE_SELECTION",
            location="catalog/projects.json",
            observed="Project ID must be one portable directory name",
        )
        return _empty_capture(root, project_id, issue)

    try:
        layout_document = read_repository_layout(root)
        discovery_document = read_project_discovery(
            root,
            repository_configuration=layout_document,
        )
        candidates = manifest_paths(
            root,
            project_id,
            discovery_document=discovery_document,
        )
        if not candidates:
            raise ValueError(f"No project.json for {project_id!r} in configured project roots")
        if len(candidates) != 1:
            raise ValueError(
                "The selected ID is ambiguous across configured roots: "
                + ", ".join(path.relative_to(root).as_posix() for path in candidates)
            )
        selected_manifest = candidates[0]
    except (OSError, ValueError) as exc:
        issue = RescueInputCaptureIssue(
            code="RESCUE_SELECTION",
            location="catalog/projects.json",
            observed=str(exc),
        )
        return _empty_capture(
            root,
            project_id,
            issue,
            layout_document=layout_document,
            discovery_document=discovery_document,
        )

    try:
        manifest_file = capture_diagnostic_file(selected_manifest)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        issue = RescueInputCaptureIssue(
            code="SELECTED_MANIFEST",
            location=selected_manifest.relative_to(root).as_posix(),
            observed=str(exc),
        )
        return _empty_capture(
            root,
            project_id,
            issue,
            selected_manifest=selected_manifest,
            layout_document=layout_document,
            discovery_document=discovery_document,
        )
    try:
        manifest = parse_model_text(manifest_file.content.decode("utf-8"), ProjectManifest)
    except (UnicodeError, ValueError, TypeError) as exc:
        issue = RescueInputCaptureIssue(
            code="SELECTED_MANIFEST",
            location=selected_manifest.relative_to(root).as_posix(),
            observed=str(exc),
        )
        return _empty_capture(
            root,
            project_id,
            issue,
            selected_manifest=selected_manifest,
            layout_document=layout_document,
            discovery_document=discovery_document,
            manifest_file=manifest_file,
        )
    if manifest.id != project_id:
        issue = RescueInputCaptureIssue(
            code="SELECTED_IDENTITY",
            location=selected_manifest.relative_to(root).as_posix(),
            observed=f"Manifest ID {manifest.id!r} differs from selected directory {project_id!r}.",
        )
        return _empty_capture(
            root,
            project_id,
            issue,
            selected_manifest=selected_manifest,
            layout_document=layout_document,
            discovery_document=discovery_document,
            manifest_file=manifest_file,
            manifest=manifest,
        )

    try:
        toolchains = read_catalog_document(
            root,
            discovery_document.value.catalogs.toolchains,
            ToolchainsCatalog,
            retain_content=True,
            maximum_bytes=1_000_000,
        )
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        issue = RescueInputCaptureIssue(
            code="SELECTED_CONFIG",
            location=selected_manifest.relative_to(root).as_posix(),
            observed=str(exc),
        )
        return _empty_capture(
            root,
            project_id,
            issue,
            selected_manifest=selected_manifest,
            layout_document=layout_document,
            discovery_document=discovery_document,
            manifest_file=manifest_file,
            manifest=manifest,
        )

    try:
        config_document = project_config_document_from_manifest(
            root,
            selected_manifest.relative_to(root).as_posix(),
            manifest,
            toolchains.value,
        )
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        issue = RescueInputCaptureIssue(
            code="SELECTED_CONFIG",
            location=selected_manifest.relative_to(root).as_posix(),
            observed=str(exc),
        )
        return _empty_capture(
            root,
            project_id,
            issue,
            selected_manifest=selected_manifest,
            layout_document=layout_document,
            discovery_document=discovery_document,
            manifest_file=manifest_file,
            manifest=manifest,
            toolchain_catalog=toolchains,
        )

    config = config_document.value
    inventory = capture_project_source_inventory(root, config.source_roots)
    source_files = tuple(
        RescueSourceFileIdentity(path=path, sha256=value)
        for path, value in sorted(inventory.inventory.items())
    )
    identities = list(
        _configuration_identities(
            root,
            layout_document,
            discovery_document,
            manifest_file,
            toolchains,
            config_document,
        )
    )
    problems: list[RescueInputCaptureIssue] = []
    design_file: DiagnosticFileCapture | None = None
    try:
        design_path = repo_path(root, config.project)
        if design_path.suffix != ".kicad_pro" or not design_path.is_file():
            problems.append(
                RescueInputCaptureIssue(
                    code="SELECTED_DESIGN",
                    location=config.project,
                    observed=f"Selected .kicad_pro is missing or misnamed: {config.project}",
                )
            )
        else:
            expected_digest = inventory.inventory.get(config.project)
            if expected_digest is None:
                problems.append(
                    RescueInputCaptureIssue(
                        code="SELECTED_SOURCE_CHANGED",
                        location=config.project,
                        observed="Selected .kicad_pro is absent from the source inventory.",
                    )
                )
            else:
                design_file, issue = _capture_selected_file(
                    root,
                    config.project,
                    "selected_design",
                    expected_digest,
                )
                if design_file is not None:
                    identities.append(identity_for_file(root, "selected_design", design_file))
                if issue is not None:
                    problems.append(issue)
    except (OSError, ValueError) as exc:
        problems.append(
            RescueInputCaptureIssue(
                code="SELECTED_SOURCE_CHANGED",
                location=config.project,
                observed=str(exc),
            )
        )

    cad_inputs: list[tuple[RepositoryPath, DiagnosticFileCapture]] = []
    cad_names = tuple(
        name
        for name in config.required_inputs
        if Path(name).suffix in {".kicad_pcb", ".kicad_mod"}
        or Path(name).name in {"sym-lib-table", "fp-lib-table"}
    )
    for name in cad_names:
        expected_digest = inventory.inventory.get(name)
        if expected_digest is None:
            continue
        try:
            path = repo_path(root, name)
            if not path.is_file():
                continue
            captured, issue = _capture_selected_file(
                root,
                name,
                "cad_parser_input",
                expected_digest,
            )
        except (OSError, ValueError) as exc:
            captured = None
            issue = RescueInputCaptureIssue(
                code="SELECTED_SOURCE_CHANGED",
                location=name,
                observed=f"Cannot capture selected CAD parser input: {exc}",
            )
        if captured is not None:
            identities.append(identity_for_file(root, "cad_parser_input", captured))
            if issue is None:
                cad_inputs.append((name, captured))
        if issue is not None:
            problems.append(issue)

    if inventory.state != "EVALUATED":
        problems.append(
            RescueInputCaptureIssue(
                code="SELECTED_INVENTORY",
                location=selected_manifest.relative_to(root).as_posix(),
                observed=f"Selected source inventory is {inventory.state}: {inventory.issue}",
            )
        )
    complete = inventory.state == "EVALUATED" and design_file is not None and not problems
    issue_text = tuple(problem.observed for problem in problems)
    identity = identity_manifest(
        project_id,
        Path(selected_manifest.relative_to(root).as_posix()),
        complete=complete,
        source_roots=tuple(config.source_roots),
        inputs=tuple(identities),
        source_files=source_files,
        issues=issue_text,
        closeout="NOT_CHECKED",
    )
    return RescueProjectInputCapture(
        root=root,
        project_id=project_id,
        selected_manifest=selected_manifest,
        layout_document=layout_document,
        discovery_document=discovery_document,
        manifest_file=manifest_file,
        manifest=manifest,
        toolchain_catalog=toolchains,
        config_document=config_document,
        source_inventory=inventory,
        design_file=design_file,
        cad_parser_inputs=tuple(cad_inputs),
        issues=tuple(problems),
        identity_manifest=identity,
    )
