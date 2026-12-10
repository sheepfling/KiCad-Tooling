"""Bind retained evidence to observed committed source and verify its bytes."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from ..git import git_output, run_git_bytes, run_git_text
from .content_digest import digest_bytes
from .contracts import digest_regular_file, read_model, repo_path
from .model_primitives import Digest, RepositoryPath
from .native_project_validation_models import ValidationSummary
from .project_configuration_sources import ProjectConfigurationSelection
from .release_contract_models import EvidenceFile
from .release_report_models import ScopedReleasePortableReport
from .source_state_models import (
    SourceHashInventory,
    SourceState,
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
    freeze_path_digest_inventory,
)
from .static_pipeline_models import StaticPipelineReport


def git(root: Path, *args: str) -> str:
    return git_output(root, *args)


def digest(path: Path) -> str:
    """Hash one regular file through a stable, no-follow descriptor read."""
    return digest_regular_file(path).sha256


def _source_capture_error_detail(exc: Exception, stderr: str | bytes | None = None) -> str:
    if stderr:
        return os.fsdecode(stderr).strip()
    return str(exc) or "The repository source inventory could not be inspected"


def capture_source_state(root: Path) -> SourceStateCaptureResult:
    """Capture repository identity without collapsing inspection failure into dirtiness."""
    try:
        commit = git(root, "rev-parse", "HEAD")
        names = git(root, "ls-files", "-z").split("\0")
        files: dict[RepositoryPath, Digest] = {
            name: digest(repo_path(root, name)) for name in names if name
        }
        source = SourceState(
            commit=commit,
            clean=(
                not git(root, "status", "--porcelain=v1", "--untracked-files=all")
                and files == committed_hashes(root, commit)
            ),
            files_sha256=files,
        )
        return SourceStateCaptureResult(
            status=SourceStateCaptureStatus.CAPTURED,
            source=source,
        )
    except ValueError as exc:
        return SourceStateCaptureResult(
            status=SourceStateCaptureStatus.INVALID,
            error_type=type(exc).__name__,
            detail=_source_capture_error_detail(exc),
        )
    except subprocess.CalledProcessError as exc:
        return SourceStateCaptureResult(
            status=SourceStateCaptureStatus.UNAVAILABLE,
            error_type=type(exc).__name__,
            detail=_source_capture_error_detail(exc, exc.stderr),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return SourceStateCaptureResult(
            status=SourceStateCaptureStatus.UNAVAILABLE,
            error_type=type(exc).__name__,
            detail=_source_capture_error_detail(exc),
        )


def source_state(root: Path) -> SourceState:
    """Compatibility adapter that preserves the former empty-state failure result."""
    capture = capture_source_state(root)
    if capture.source is not None:
        return capture.source
    return SourceState()


def require_source_state_capture(
    capture: SourceStateCaptureResult,
    *,
    purpose: str,
) -> SourceState:
    """Require an observed identity while preserving the caller's decision context."""
    if capture.source is None:
        raise ValueError(f"{purpose}: {capture.failure or capture.status.value}")
    return capture.source


def committed_hashes(root: Path, commit: str) -> SourceHashInventory:
    """Compare against Git objects even when assume-unchanged hides local edits."""
    entries = run_git_text(root, "ls-tree", "-r", "--full-tree", "-z", commit).stdout.split("\0")
    objects: list[tuple[str, str]] = []
    for entry in entries:
        if not entry:
            continue
        metadata, name = entry.split("\t", 1)
        mode, kind, object_id = metadata.split()
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise ValueError("Release source must contain regular files, not links or submodules")
        repo_path(root, name)
        objects.append((name, object_id))
    batch = run_git_bytes(
        root,
        "cat-file",
        "--batch",
        input_bytes="".join(f"{oid}\n" for _, oid in objects).encode(),
    )
    offset = 0
    hashes: dict[RepositoryPath, Digest] = {}
    for name, _ in objects:
        end = batch.stdout.index(b"\n", offset)
        size = int(batch.stdout[offset:end].split()[-1])
        start = end + 1
        hashes[name] = digest_bytes(batch.stdout[start : start + size])
        offset = start + size + 1
    return freeze_path_digest_inventory(hashes)


def verify_source(observed: SourceState | None, expected: SourceState) -> None:
    if observed is None or not observed.clean or observed.commit is None:
        raise ValueError("Evidence was not produced from clean committed source")
    if observed != expected or not observed.files_sha256:
        raise ValueError("Evidence source commit or file hashes differ from the release source")


def evidence_path(root: Path, reference: EvidenceFile) -> Path:
    path = repo_path(root, reference.path)
    if digest(path) != reference.sha256:
        raise ValueError(f"Evidence hash differs: {reference.path}")
    return path


def verify_portable(
    root: Path, reference: EvidenceFile, source: SourceState
) -> StaticPipelineReport:
    report = read_model(evidence_path(root, reference), StaticPipelineReport)
    verify_source(report.source, source)
    gates = (
        report.registry,
        report.repository,
        report.documentation,
        report.product,
        report.generation,
        report.project_tests,
    )
    commands = (
        report.rumdl,
        report.mdrepo,
        report.ruff,
        report.pyright,
        report.unit_tests,
        *report.project_tests.commands.values(),
    )
    if (
        report.status != "PASS"
        or any(gate.status != "PASS" for gate in gates)
        or any(
            command.returncode != 0 or command.error is not None
            for command in commands
            if command is not None
        )
    ):
        raise ValueError("Portable report contains failed or missing checks")
    if any(
        (
            report.registry.issues,
            report.repository.issues,
            report.documentation.issues,
            report.product.issues,
            report.generation.issues,
        )
    ):
        raise ValueError("Portable report contains unresolved findings")
    return report


def verify_release_portable(
    root: Path,
    reference: EvidenceFile,
    source: SourceState,
    project_ids: tuple[str, ...],
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> StaticPipelineReport | ScopedReleasePortableReport:
    """Preserve the evidence-service import path for portable release verification."""
    from .portable_evidence import verify_release_portable as verify

    return verify(
        root,
        reference,
        source,
        project_ids,
        project_configuration_selection=project_configuration_selection,
    )


def verify_native(
    root: Path, reference: EvidenceFile, source: SourceState, project_id: str
) -> ValidationSummary:
    """Preserve the evidence-service import path for native evidence verification."""
    from .native_evidence import verify_native as verify

    return verify(root, reference, source, project_id)
