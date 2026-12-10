"""Run pinned local or container native release commands."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from .command_evidence_models import CommandEvidence, command_evidence_for_timeout
from .container_git import git_metadata_mounts
from .contracts import write_model
from .discovery import load_config
from .product_repository_models import ProductRepository as ProductRepository  # noqa: PLC0414
from .project_configuration_sources import (
    ProjectConfigurationSources,
)
from .project_models import ProjectRecord
from .release_population import (
    verify_board_population as verify_board_population,  # noqa: PLC0414 - compatibility
)


def run_native(
    root: Path,
    project: ProjectRecord,
    output: Path,
    cli: str | None,
    dependencies: Path | None,
    export_only: bool = False,
    assembly_variant: str | None = None,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
    expected_source_commit: str | None = None,
) -> None:
    if project_configuration_sources is not None:
        if project_configuration_sources.project.id != project.id:
            raise ValueError("Native release capture belongs to a different project")
        project_configuration_sources.require_current(root, label="Native release configuration")
    if cli is not None:
        if export_only:
            from .exports import export

            exported = export(
                root,
                project.config,
                output,
                cli,
                assembly_variant,
                project_configuration_sources=project_configuration_sources,
                expected_source_commit=expected_source_commit,
            )
            if exported.status != "PASS":
                raise ValueError(f"Release exports failed for {project.id}; see {output}")
        else:
            from .native_project_validation import validate_project
            from .native_project_validation_models import NativeProjectValidationRequest

            native = validate_project(
                root,
                NativeProjectValidationRequest(
                    output=output,
                    cli=cli,
                    config_path=Path(project.config),
                ),
                project_configuration_sources=project_configuration_sources,
            )
            if native.status != "PASS":
                raise ValueError(f"Native checks failed for {project.id}; see {output}")
        if project_configuration_sources is not None:
            project_configuration_sources.require_current(
                root,
                label="Native release configuration",
            )
        return
    if dependencies is None:
        raise ValueError("Container dependencies were not prepared")
    config = (
        load_config(root, project.config)
        if project_configuration_sources is None
        else project_configuration_sources.config
    )
    command = (
        (
            "kicad_tooling.release",
            "export",
            "--project",
            project.id,
            *(("--assembly-variant", assembly_variant) if assembly_variant else ()),
            *(
                ("--expected-source-commit", expected_source_commit)
                if expected_source_commit is not None
                else ()
            ),
        )
        if export_only
        else ("kicad_tooling.validate", "--config", project.config)
    )
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    argv = (
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        *user,
        "--entrypoint",
        f"/work/{dependencies.as_posix()}/bin/python",
        "-e",
        "HOME=/tmp/kicad-release",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-v",
        f"{root}:/work",
        *git_metadata_mounts(root),
        "-w",
        "/work",
        config.image,
        "-I",
        "-B",
        "-m",
        *command,
        "--root",
        "/work",
        "--output",
        output.relative_to(root).as_posix(),
    )
    started = datetime.now(UTC).isoformat()
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path = output.parent / f"{project.id}.container.command.json"
    try:
        result = subprocess.run(
            argv, cwd=root, capture_output=True, text=True, check=False, timeout=600
        )
        record = CommandEvidence(
            argv=argv,
            started_utc=started,
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )
    except subprocess.TimeoutExpired as exc:
        record = command_evidence_for_timeout(
            argv,
            started,
            stdout=exc.stdout,
            stderr=exc.stderr,
            error=f"Pinned container timed out after 600 seconds: {exc}",
        )
    except OSError as exc:
        record = CommandEvidence(argv=argv, started_utc=started, returncode=127, error=str(exc))
    write_model(log_path, record)
    if record.returncode != 0:
        raise ValueError(f"Pinned container failed for {project.id}; see {log_path}")
    if project_configuration_sources is not None:
        project_configuration_sources.require_current(root, label="Native release configuration")
