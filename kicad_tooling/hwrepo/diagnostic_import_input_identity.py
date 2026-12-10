"""Capture and close out the direct inputs used by import diagnosis."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .catalog_source_documents import (
    CatalogSourceDocument,
    read_catalog_document,
    require_catalog_document_current,
)
from .content_digest import digest_bytes
from .contracts import read_regular_bytes, repo_path
from .diagnostic_import_input_identity_models import (
    ImportDiagnosticInputFileIdentity,
    ImportDiagnosticInputIdentityManifest,
)
from .diagnostic_input_identity import DiagnosticFileCapture, capture_diagnostic_file
from .diagnostic_operation_models import ImportDiagnosticRequest
from .diagnostics_models import DiagnosticFinding
from .discovery import (
    ProjectDiscoverySourceIdentity,
    ProjectManifestSourceIdentity,
    ProjectRegistrySnapshot,
    load_registry_snapshot,
    project_destination,
)
from .importing import project_kind_for_import
from .layout import RepositoryLayoutSourceIdentity
from .project_models import ProjectImportReport, ProjectKind, ToolchainsCatalog


@dataclass(frozen=True, slots=True)
class ImportDiagnosticInputCapture:
    """The pre-preview repository configuration and selected import paths."""

    root: Path
    source_project: Path
    source_root: Path
    project_id: str
    toolchain_id: str
    registry: ProjectRegistrySnapshot | None
    toolchains: CatalogSourceDocument[ToolchainsCatalog] | None
    selected_kicad_version: str | None
    template: DiagnosticFileCapture | None
    destination: Path | None
    kind: ProjectKind | None
    issues: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ImportDiagnosticCadInput:
    """One CAD source captured from the exact file hash retained by import preview."""

    relative_path: str
    file: DiagnosticFileCapture


@dataclass(frozen=True, slots=True)
class ImportDiagnosticCadInputs:
    """CAD parser inputs and any source capture failures."""

    inputs: tuple[ImportDiagnosticCadInput, ...]
    issues: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ImportDiagnosticInputCloseout:
    """Freshness findings and the separate typed import-diagnosis manifest."""

    findings: tuple[DiagnosticFinding, ...]
    manifest: ImportDiagnosticInputIdentityManifest


@dataclass(frozen=True, slots=True)
class ImportDiagnosticRegistryIdentity:
    """Named source identities that determine the selected project registry."""

    discovery: ProjectDiscoverySourceIdentity
    repository_layout: RepositoryLayoutSourceIdentity
    project_manifests: tuple[ProjectManifestSourceIdentity, ...]


def capture_import_diagnostic_inputs(
    root: Path,
    request: ImportDiagnosticRequest,
) -> ImportDiagnosticInputCapture:
    """Capture discovery, toolchain, template, and destination inputs before preview."""
    root = root.resolve()
    source_root = request.source.parent.resolve()
    source_project = source_root / request.source.name
    issues: list[str] = []
    registry: ProjectRegistrySnapshot | None = None
    toolchains: CatalogSourceDocument[ToolchainsCatalog] | None = None
    selected_kicad_version: str | None = None
    template: DiagnosticFileCapture | None = None
    destination: Path | None = None
    kind: ProjectKind | None = None
    try:
        registry = load_registry_snapshot(root)
    except (OSError, ValueError, TypeError) as exc:
        issues.append(f"Project discovery could not be captured: {type(exc).__name__}: {exc}")
    if registry is not None:
        try:
            toolchains = read_catalog_document(
                root,
                registry.registry.catalogs.toolchains,
                ToolchainsCatalog,
            )
            selected = next(
                item for item in toolchains.value.toolchains if item.id == request.toolchain_id
            )
            selected_kicad_version = selected.kicad_version
        except (OSError, ValueError, TypeError, StopIteration) as exc:
            issues.append(f"Toolchain catalog could not be captured: {type(exc).__name__}: {exc}")
        try:
            kind = project_kind_for_import(source_project)
            templates = registry.discovery.repository_configuration.value.layout.templates
            template_path = repo_path(
                root,
                f"{templates}/{kind.domain_name}-project-config.example.json",
            )
            template = capture_diagnostic_file(template_path)
        except (OSError, ValueError, TypeError) as exc:
            issues.append(f"Import template could not be captured: {type(exc).__name__}: {exc}")
        try:
            destination = project_destination(root, request.project_id)
        except (OSError, ValueError, TypeError) as exc:
            issues.append(f"Import destination could not be captured: {type(exc).__name__}: {exc}")
    return ImportDiagnosticInputCapture(
        root=root,
        source_project=source_project,
        source_root=source_root,
        project_id=request.project_id,
        toolchain_id=request.toolchain_id,
        registry=registry,
        toolchains=toolchains,
        selected_kicad_version=selected_kicad_version,
        template=template,
        destination=destination,
        kind=kind,
        issues=tuple(issues),
    )


def capture_import_cad_inputs(
    capture: ImportDiagnosticInputCapture,
    preview: ProjectImportReport,
) -> ImportDiagnosticCadInputs:
    """Capture CAD parser bytes and require them to match the import preview."""
    if preview.status != "PASS":
        return ImportDiagnosticCadInputs(inputs=(), issues=())
    captured: list[ImportDiagnosticCadInput] = []
    issues: list[str] = []
    for name, expected_digest in sorted(preview.copied_sha256.items()):
        path = Path(name)
        if path.suffix not in {".kicad_pcb", ".kicad_mod"} and path.name not in {
            "sym-lib-table",
            "fp-lib-table",
        }:
            continue
        try:
            source = capture_diagnostic_file(repo_path(capture.source_root, name))
        except (OSError, ValueError, TypeError) as exc:
            issues.append(f"{name}: {type(exc).__name__}: {exc}")
            continue
        if source.identity.sha256 != expected_digest:
            issues.append(f"{name}: CAD input changed after import preview")
            continue
        captured.append(ImportDiagnosticCadInput(relative_path=name, file=source))
    return ImportDiagnosticCadInputs(inputs=tuple(captured), issues=tuple(issues))


def closeout_import_diagnostic_inputs(
    capture: ImportDiagnosticInputCapture,
    preview: ProjectImportReport,
    cad_inputs: ImportDiagnosticCadInputs,
) -> ImportDiagnosticInputCloseout:
    """Recheck every captured source and emit typed identity plus freshness findings."""
    findings: list[DiagnosticFinding] = []
    stale_issues: list[str] = []
    incomplete_issues = list(capture.issues)
    if preview.status != "PASS":
        incomplete_issues.append(f"Import preview completed with status {preview.status}")
    if capture.registry is None or capture.toolchains is None or capture.template is None:
        incomplete_issues.append(
            "One or more import diagnosis configuration inputs are unavailable"
        )

    def add_finding(code: str, location: str, observed: str, action: str) -> None:
        if any(row.code == code and row.location == location for row in findings):
            return
        findings.append(
            DiagnosticFinding(
                severity="BLOCKING",
                code=code,
                location=location,
                observed=observed,
                action=action,
                guide="docs/workflow/IMPORT_WORKFLOW.md",
            )
        )

    if preview.status == "PASS":
        for issue in cad_inputs.issues:
            stale_issues.append(issue)
            add_finding(
                "STALE_IMPORT_SOURCE",
                str(capture.source_root / issue.partition(":")[0]),
                issue,
                "Restore the source files to the reviewed import preview, then rerun diagnosis.",
            )
        if capture.issues:
            for issue in capture.issues:
                add_finding(
                    "IMPORT_INPUT_IDENTITY",
                    str(capture.source_project),
                    issue,
                    "Repair the repository configuration or selected toolchain, then rerun import diagnosis.",
                )
        if capture.registry is not None:
            try:
                current_registry = load_registry_snapshot(capture.root)
                if _registry_identity(current_registry) != _registry_identity(capture.registry):
                    raise ValueError("Project discovery inputs changed during import diagnosis")
            except (OSError, ValueError, TypeError) as exc:
                issue = f"Project discovery changed during import diagnosis: {exc}"
                stale_issues.append(issue)
                add_finding(
                    "STALE_IMPORT_CONFIGURATION",
                    "catalog/projects.json",
                    issue,
                    "Wait for project discovery and repository layout inputs to stabilize, then rerun diagnosis.",
                )
        if capture.toolchains is not None:
            try:
                require_catalog_document_current(
                    capture.root,
                    capture.toolchains,
                    label="Import toolchain catalog",
                )
            except (OSError, ValueError) as exc:
                issue = str(exc)
                stale_issues.append(issue)
                add_finding(
                    "STALE_IMPORT_CONFIGURATION",
                    capture.toolchains.source.path,
                    issue,
                    "Wait for the toolchain catalog to stabilize, then rerun import diagnosis.",
                )
        if capture.template is not None:
            try:
                capture.template.require_current()
            except (OSError, ValueError) as exc:
                issue = str(exc)
                stale_issues.append(issue)
                add_finding(
                    "STALE_IMPORT_CONFIGURATION",
                    str(capture.template.identity.path),
                    issue,
                    "Wait for the project template to stabilize, then rerun import diagnosis.",
                )
        expected_paths = set(preview.copied_sha256) | set(preview.excluded)
        try:
            current_paths = {
                path.relative_to(capture.source_root).as_posix()
                for path in capture.source_root.rglob("*")
                if path.is_file()
            }
            if current_paths != expected_paths:
                raise ValueError("Import source file membership changed after preview")
            for name, expected_digest in preview.copied_sha256.items():
                path = repo_path(capture.source_root, name)
                if path.is_symlink():
                    raise ValueError(f"Import source became a symlink: {name}")
                content, _ = read_regular_bytes(path)
                if digest_bytes(content) != expected_digest:
                    raise ValueError(f"Import source changed after preview: {name}")
        except (OSError, ValueError, TypeError) as exc:
            issue = str(exc)
            stale_issues.append(issue)
            add_finding(
                "STALE_IMPORT_SOURCE",
                str(capture.source_root),
                issue,
                "Restore the source tree to the reviewed import preview, then rerun diagnosis.",
            )
        if capture.destination is not None and (
            capture.destination.exists() or capture.destination.is_symlink()
        ):
            issue = f"Import destination appeared during diagnosis: {capture.destination}"
            stale_issues.append(issue)
            add_finding(
                "STALE_IMPORT_DESTINATION",
                str(capture.destination),
                issue,
                "Review the existing project island and rerun diagnosis with an unused project ID.",
            )
        if capture.destination is None or capture.selected_kicad_version is None:
            issue = "Import diagnosis did not capture its destination and selected toolchain"
            if issue not in incomplete_issues:
                incomplete_issues.append(issue)
            add_finding(
                "IMPORT_INPUT_IDENTITY",
                str(capture.source_project),
                issue,
                "Repair repository configuration or toolchain selection, then rerun import diagnosis.",
            )

    state = "STALE" if stale_issues else "CAPTURED"
    if preview.status != "PASS" or incomplete_issues:
        state = "UNAVAILABLE" if not stale_issues else "STALE"
    closeout_state = "STALE" if stale_issues else "CURRENT" if state == "CAPTURED" else "INCOMPLETE"
    closeout_issues = tuple(dict.fromkeys((*stale_issues, *incomplete_issues)))
    if closeout_state != "CURRENT" and not closeout_issues:
        closeout_issues = ("Import diagnosis inputs were not fully captured",)

    input_identities = _input_identities(capture, preview, cad_inputs)
    manifest = ImportDiagnosticInputIdentityManifest(
        project_id=capture.project_id,
        toolchain_id=capture.toolchain_id,
        source_project=capture.source_project,
        source_root=capture.source_root,
        preview_status=preview.status,
        preview_report_sha256=digest_bytes(
            (preview.model_dump_json(indent=2) + "\n").encode("utf-8")
        ),
        capture_state=state,
        destination=capture.destination,
        destination_absent=(
            None
            if capture.destination is None
            else not (capture.destination.exists() or capture.destination.is_symlink())
        ),
        repository_layout_state=(
            None
            if capture.registry is None
            else capture.registry.discovery.repository_configuration.source.state
        ),
        selected_kicad_version=capture.selected_kicad_version,
        inputs=input_identities,
        copied_source_paths=tuple(sorted(preview.copied_sha256)),
        excluded_source_paths=tuple(sorted(preview.excluded)),
        cad_input_paths=tuple(item.relative_path for item in cad_inputs.inputs),
        closeout_state=closeout_state,
        closeout_issues=closeout_issues,
    )
    return ImportDiagnosticInputCloseout(findings=tuple(findings), manifest=manifest)


def _registry_identity(snapshot: ProjectRegistrySnapshot) -> ImportDiagnosticRegistryIdentity:
    """Project the exact discovery, layout, and manifest identities by role."""
    return ImportDiagnosticRegistryIdentity(
        discovery=snapshot.discovery.source,
        repository_layout=snapshot.discovery.repository_configuration.source,
        project_manifests=tuple(entry.source for entry in snapshot.entries),
    )


def _input_identities(
    capture: ImportDiagnosticInputCapture,
    preview: ProjectImportReport,
    cad_inputs: ImportDiagnosticCadInputs,
) -> tuple[ImportDiagnosticInputFileIdentity, ...]:
    """Assemble role-tagged file hashes without opaque path-to-digest maps."""
    inputs: list[ImportDiagnosticInputFileIdentity] = []
    if capture.registry is not None:
        discovery = capture.registry.discovery
        inputs.append(
            ImportDiagnosticInputFileIdentity(
                role="discovery_policy",
                path=repo_path(capture.root, discovery.source.path),
                sha256=discovery.source.sha256,
            )
        )
        layout = discovery.repository_configuration.source
        if layout.sha256 is not None:
            inputs.append(
                ImportDiagnosticInputFileIdentity(
                    role="repository_layout",
                    path=repo_path(capture.root, layout.path),
                    sha256=layout.sha256,
                )
            )
        for entry in capture.registry.entries:
            inputs.append(
                ImportDiagnosticInputFileIdentity(
                    role="project_manifest",
                    path=repo_path(capture.root, entry.source.path),
                    sha256=entry.source.sha256,
                )
            )
    if capture.toolchains is not None:
        inputs.append(
            ImportDiagnosticInputFileIdentity(
                role="toolchains_catalog",
                path=repo_path(capture.root, capture.toolchains.source.path),
                sha256=capture.toolchains.source.sha256,
            )
        )
    if capture.template is not None:
        inputs.append(
            ImportDiagnosticInputFileIdentity(
                role="import_template",
                path=capture.template.identity.path,
                sha256=capture.template.identity.sha256,
            )
        )
    for name, expected_digest in sorted(preview.copied_sha256.items()):
        inputs.append(
            ImportDiagnosticInputFileIdentity(
                role="copied_source",
                path=repo_path(capture.source_root, name),
                sha256=expected_digest,
            )
        )
    for item in cad_inputs.inputs:
        inputs.append(
            ImportDiagnosticInputFileIdentity(
                role="cad_parser_input",
                path=item.file.identity.path,
                sha256=item.file.identity.sha256,
            )
        )
    return tuple(sorted(inputs, key=lambda item: (item.role, item.path.as_posix())))


__all__ = [
    "ImportDiagnosticCadInput",
    "ImportDiagnosticCadInputs",
    "ImportDiagnosticInputCapture",
    "ImportDiagnosticInputCloseout",
    "ImportDiagnosticRegistryIdentity",
    "capture_import_cad_inputs",
    "capture_import_diagnostic_inputs",
    "closeout_import_diagnostic_inputs",
]
