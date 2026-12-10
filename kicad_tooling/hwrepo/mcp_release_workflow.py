"""Release-owned MCP workflows over shared typed release services."""

from __future__ import annotations

import sys
from pathlib import Path

from ..verify import run_command
from . import packaging, releasing
from .contracts import read_model, repo_path, write_model
from .doctor import NativeRunner, doctor
from .evidence import capture_source_state, require_source_state_capture
from .exports import export as generate_exports
from .exports import require_declared_variant, verify_exports
from .mcp_workflow_paths import artifact_file, fresh_output
from .native_toolchain import cli_executable
from .portable_evidence import verify_release_portable
from .project_configuration_sources import capture_project_configuration_by_id
from .release import check as release_check
from .release_contract_models import ReleaseManifest, ReleaseStatus
from .release_model_types import ReleaseClass
from .release_operation_models import ReleasePreparationRequest
from .release_package_models import ReleasePackageReport
from .release_report_models import ReleaseExportReport, ReleaseReadinessReport
from .release_variants import resolve_variants
from .source_state_models import SourceState

__all__ = (
    "captured_command",
    "check_release",
    "clean_source",
    "export_project",
    "package_release",
    "prepare_review",
    "prepare_review_scope",
    "restore_package",
    "selected_cli",
    "verify_package",
)


def selected_cli(root: Path, project_id: str, runner: NativeRunner) -> str | None:
    """Use doctor selection and resolve the fixed local command; callers cannot supply one."""
    result = doctor(root, native=True, project_id=project_id, runner=runner)
    if result.status != "PASS":
        raise ValueError("Native prerequisites failed: " + "; ".join(result.next_actions))
    native = next((check.observed for check in result.checks if check.id == "native-runner"), None)
    if native == "container":
        return None
    if native != "local":
        raise ValueError("Doctor did not select an exact native runner")
    executable = cli_executable("kicad-cli")
    if executable is None:
        raise ValueError("The selected local KiCad executable is no longer available")
    return executable


def clean_source(root: Path) -> SourceState:
    capture = capture_source_state(root)
    source = require_source_state_capture(
        capture,
        purpose="Release exports cannot verify repository source identity",
    )
    if not source.clean or source.commit is None:
        raise ValueError("Commit the reviewed source first; exports require a clean checkout")
    return source


def _require_source_unchanged(root: Path, source: SourceState, *, phase: str) -> None:
    """Recheck source identity without converting capture failure into source drift."""
    current = require_source_state_capture(
        capture_source_state(root),
        purpose=f"Project source identity could not be reverified {phase}",
    )
    if current != source:
        raise ValueError(f"Project source changed {phase}")


def captured_command(root: Path, argv: tuple[str, ...], log: Path, timeout: int) -> None:
    """Keep subprocess output out of the MCP protocol and preserve failure evidence."""
    repo_path(root, log.relative_to(root).as_posix())
    if log.exists():
        raise ValueError(f"Command receipt already exists: {log.relative_to(root)}")
    log.parent.mkdir(parents=True, exist_ok=True)
    command = run_command(root, argv, timeout=timeout)
    write_model(log, command)
    if command.returncode != 0 or command.error is not None:
        raise ValueError(f"Workflow command failed; inspect {log.relative_to(root)}")


def export_project(
    root: Path,
    project_id: str,
    export_id: str,
    runner: NativeRunner = "auto",
    assembly_variant: str | None = None,
) -> ReleaseExportReport:
    """Export explicit PCB settings into a fresh ignored directory for review."""
    root = root.resolve()
    source = clean_source(root)
    project_configuration_sources = capture_project_configuration_by_id(root, project_id)
    project_configuration_sources.require_current(
        root,
        label="MCP release export configuration",
    )
    _require_source_unchanged(
        root,
        source,
        phase="during release export configuration capture",
    )
    project = project_configuration_sources.project
    manifest = project_configuration_sources.entry.manifest
    if manifest.release_exports is None or manifest.kind.value != "pcb":
        raise ValueError("PCB release exports require project.json release_exports settings")
    if assembly_variant is not None and not assembly_variant.strip():
        raise ValueError("KiCad assembly variant cannot be blank")
    selected_variant = assembly_variant or manifest.release_exports.assembly_variant
    config = project_configuration_sources.config
    require_declared_variant(repo_path(root, config.project), selected_variant)
    directory = fresh_output(root, "exports", export_id)
    output = repo_path(root, (directory / "files").relative_to(root).as_posix())
    cli = selected_cli(root, project_id, runner)
    project_configuration_sources.require_current(
        root,
        label="MCP release export configuration",
    )
    _require_source_unchanged(root, source, phase="during native runner preflight")
    dependency_path = (
        fresh_output(root, "release-deps", "mcp-export-" + export_id) if cli is None else None
    )
    directory.mkdir(parents=True, exist_ok=False)
    dependencies: Path | None = None
    if dependency_path is not None:
        dependencies = dependency_path.relative_to(root)
        config = project_configuration_sources.config
        captured_command(
            root,
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.native_deps",
                "--root",
                str(root),
                "--image",
                config.image,
                "--output",
                dependencies.as_posix(),
            ),
            directory / "dependencies.command.json",
            600,
        )
    if cli is not None:
        report = generate_exports(
            root,
            project.config,
            output,
            cli,
            assembly_variant,
            project_configuration_sources=project_configuration_sources,
            expected_source_commit=source.commit,
        )
    else:
        try:
            releasing.run_native(
                root,
                project,
                output,
                cli,
                dependencies,
                export_only=True,
                assembly_variant=assembly_variant,
                project_configuration_sources=project_configuration_sources,
                expected_source_commit=source.commit,
            )
        except ValueError:
            # The CLI exits 1 for a typed domain FAIL. Preserve that report when
            # present; startup/container failures without a report remain errors.
            path = repo_path(root, (output / "exports.json").relative_to(root).as_posix())
            if not path.is_file():
                raise
            report = read_model(path, ReleaseExportReport)
            if report.status != "FAIL":
                raise
        else:
            report = read_model(output / "exports.json", ReleaseExportReport)
    project_configuration_sources.require_current(
        root,
        label="MCP release export configuration",
    )
    end_capture = capture_source_state(root)
    if end_capture.source is None:
        report = report.with_source_verification_failure(
            "Project source could not be reverified after export: "
            f"{end_capture.failure or end_capture.status.value}"
        )
    elif end_capture.source != source:
        report = report.with_source_drift_failure()
    if (
        report.schema_version != "2"
        or report.project_configuration_identity != project_configuration_sources.identity
    ):
        raise ValueError("Export report differs from the captured project configuration identity")
    if (
        report.project_id != project_id
        or report.source != source
        or report.toolchain_id != project_configuration_sources.config.toolchain_id
        or report.settings != manifest.release_exports
        or report.assembly_variant != selected_variant
    ):
        raise ValueError("Export report differs from the requested project/source/settings")
    if report.status == "FAIL":
        return report
    return verify_exports(
        root,
        releasing.reference(root, output / "exports.json"),
        source,
        project_id,
        project.config,
        assembly_variant,
        project_configuration_sources=project_configuration_sources,
    )


def prepare_review_scope(
    root: Path,
    release_id: str,
    project_ids: tuple[str, ...] = (),
    variants: tuple[str, ...] = (),
    portable: str | None = None,
    runner: NativeRunner = "auto",
) -> ReleaseManifest:
    """Prepare an engineering-review scope using the same selections as the release CLI."""
    root = root.resolve()
    if runner not in {"auto", "local", "container"}:
        raise ValueError(f"Unknown native runner: {runner}")
    output = fresh_output(root, "releases", release_id)
    fresh_output(root, "release-deps", release_id)
    source = clean_source(root)
    if source.commit is None:
        raise ValueError("Commit the reviewed source before preparing a review")
    selections = resolve_variants(root, variants)
    request = ReleaseManifest(
        release_id=release_id,
        release_class=ReleaseClass.ENGINEERING_REVIEW,
        status=ReleaseStatus.CANDIDATE,
        source_commit=source.commit,
        toolchain_id="pending",
        projects=project_ids,
        variants=selections,
        libraries=(),
        interfaces=(),
        artifacts=(),
    )
    selected_scope = releasing.capture_selected_scope(root, request, source)
    projects = selected_scope.projects
    portable_path = None if portable is None else artifact_file(root, portable)
    if portable_path is not None:
        verify_release_portable(
            root,
            releasing.reference(root, portable_path),
            source,
            tuple(project.id for project in projects),
            project_configuration_selection=selected_scope.project_configuration_selection,
        )
    cli = selected_cli(root, projects[0].id, runner)
    selected_scope.require_current(root)
    if cli is not None:
        return releasing.prepare_request(
            root,
            ReleasePreparationRequest(
                release_id=release_id,
                project_ids=project_ids,
                variants=selections,
                release_class=ReleaseClass.ENGINEERING_REVIEW,
                cli=cli,
                portable=None if portable_path is None else portable_path.relative_to(root),
                expected_source_commit=source.commit,
            ),
            selected_scope=selected_scope,
        )
    # The container lane crosses a process boundary; bind its typed CLI request
    # to the exact clean commit captured before native-runner preflight.
    selection_args = tuple(
        value for project_id in project_ids for value in ("--project", project_id)
    )
    variant_args = tuple(value for variant in variants for value in ("--variant", variant))
    portable_args = (
        ()
        if portable_path is None
        else (
            "--portable",
            portable_path.relative_to(root).as_posix(),
        )
    )
    captured_command(
        root,
        (
            sys.executable,
            "-I",
            "-B",
            "-m",
            "kicad_tooling.release",
            "prepare",
            "--root",
            str(root),
            *selection_args,
            *variant_args,
            *portable_args,
            "--release-id",
            release_id,
            "--release-class",
            "engineering_review",
            "--expected-source-commit",
            source.commit,
            "--format",
            "json",
        ),
        output.parent / f"{output.name}.command.json",
        1800,
    )
    candidate = read_model(
        repo_path(root, (output / "manifest.json").relative_to(root).as_posix()),
        ReleaseManifest,
    )
    _require_source_unchanged(root, source, phase="during release preparation")
    if (
        candidate.release_id != release_id
        or candidate.projects != project_ids
        or candidate.variants != selections
        or candidate.release_class is not ReleaseClass.ENGINEERING_REVIEW
        or candidate.status is not ReleaseStatus.CANDIDATE
        or candidate.approval is not None
        or candidate.source_commit != source.commit
    ):
        raise ValueError("Prepared candidate differs from the requested review or current source")
    return candidate


def prepare_review(
    root: Path,
    project_id: str,
    release_id: str,
    runner: NativeRunner = "auto",
) -> ReleaseManifest:
    """Prepare one engineering-review candidate without approval or production authority."""
    return prepare_review_scope(root, release_id, (project_id,), runner=runner)


def check_release(root: Path, manifest: str) -> ReleaseReadinessReport:
    return release_check(root, read_model(artifact_file(root, manifest), ReleaseManifest))


def package_release(root: Path, manifest: str, package_id: str) -> ReleasePackageReport:
    path = artifact_file(root, manifest)
    output = fresh_output(root, "packages", package_id, ".zip")
    return packaging.package(root, path.relative_to(root).as_posix(), output)


def verify_package(root: Path, archive: str) -> ReleasePackageReport:
    return packaging.verify(artifact_file(root, archive))


def restore_package(root: Path, archive: str, restore_id: str) -> ReleasePackageReport:
    path = artifact_file(root, archive)
    output = fresh_output(root, "restores", restore_id)
    output.parent.mkdir(parents=True, exist_ok=True)
    return packaging.restore(path, output)
