"""Native runner readiness, execution, and source-bound summary validation."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from .command_evidence_models import CommandEvidence, command_evidence_for_timeout
from .container_git import git_metadata_mounts
from .contracts import read_model
from .diagnostic_journal import DiagnosticJournal
from .doctor import doctor
from .doctor_models import TemplateDoctorReport
from .native_container_context import NATIVE_CONTAINER_IMAGE_ENV
from .native_dependencies import require_current_native_runtime_environment
from .native_dependency_models import NativeRuntimeEnvironmentReceipt
from .native_project_check import run_native_project_check
from .native_project_check_models import CheckAllSummary, NativeProjectCheckRequest
from .native_project_validation_models import ValidationSummary
from .native_summary_binding import validate_native_summary_binding
from .project_configuration_sources import ProjectConfigurationSources
from .project_verification_models import ProjectVerificationRequest


@dataclass(frozen=True, slots=True)
class NativeVerificationStageResult:
    """Typed evidence returned from the native portion of one verification run."""

    doctor: TemplateDoctorReport
    runner: Literal["none", "local", "container"]
    dependency_command: CommandEvidence | None
    native_command: CommandEvidence | None
    native: CheckAllSummary | None
    native_output: Path
    diagnosis_summary: Path | None
    next_actions: tuple[str, ...]

    @property
    def passed(self) -> bool:
        """A passing summary is usable only when its container command also succeeded."""
        return (
            self.native is not None
            and self.native.status == "PASS"
            and (self.native_command is None or self.native_command.returncode == 0)
        )


def run_command(root: Path, argv: tuple[str, ...], timeout: int) -> CommandEvidence:
    """Capture the complete subprocess result, including startup and timeout failures."""
    started = datetime.now(UTC).isoformat()
    try:
        completed = subprocess.run(
            argv,
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return command_evidence_for_timeout(
            argv,
            started,
            stdout=exc.stdout,
            stderr=exc.stderr,
            error=f"Runner timed out after {timeout} seconds",
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return CommandEvidence(argv=argv, started_utc=started, returncode=127, error=str(exc))
    return CommandEvidence(
        argv=argv,
        started_utc=started,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def container_command(
    root: Path,
    image: str,
    project_id: str,
    dependencies: Path,
    native_output: Path,
) -> tuple[str, ...]:
    """Replay the hosted native command with only catalogued image and selected project."""
    deps = dependencies.relative_to(root).as_posix()
    output = native_output.relative_to(root).as_posix()
    command = ["docker", "run", "--rm", "--platform", "linux/amd64"]
    if sys.platform != "win32":
        command.extend(("--user", f"{os.getuid()}:{os.getgid()}"))
    command.extend(
        (
            "--entrypoint",
            f"/work/{deps}/bin/python",
            "-e",
            "HOME=/tmp/kicad-template",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-e",
            f"{NATIVE_CONTAINER_IMAGE_ENV}={image}",
            "--mount",
            f"type=bind,source={root},target=/work",
            *git_metadata_mounts(root),
            "-w",
            "/work",
            image,
            "-I",
            "-B",
            "-m",
            "kicad_tooling.ci",
            "--kicad",
            "--project",
            project_id,
            "--output",
            output,
        )
    )
    return tuple(command)


def run_native_verification_stage(
    root: Path,
    request: ProjectVerificationRequest,
    journal: DiagnosticJournal,
    project_configuration_sources: ProjectConfigurationSources,
) -> NativeVerificationStageResult:
    """Run runner readiness, native checks, and exact source-bound closeout."""
    config = project_configuration_sources.config
    project_id = request.project_id
    native_output = journal.directory / "native"
    selected_runner: Literal["none", "local", "container"] = "none"
    dependency_command: CommandEvidence | None = None
    native_command: CommandEvidence | None = None
    native: CheckAllSummary | None = None
    diagnosis_summary: Path | None = None
    next_actions: tuple[str, ...] = ()

    project_configuration_sources.require_current(
        root,
        label="Project verification configuration",
    )
    with journal.stage("runner-readiness"):
        native_doctor = doctor(
            root,
            native=True,
            toolchain_id=config.toolchain_id,
            cli=request.cli,
            project_id=project_id,
            runner=request.runner,
            electrical=request.depth == "electrical",
            ngspice=request.ngspice,
        )
        journal.save_model("doctor", native_doctor)
    project_configuration_sources.require_current(
        root,
        label="Project verification configuration",
    )

    if native_doctor.status != "PASS":
        next_actions = native_doctor.next_actions
    else:
        choice = next(
            check.observed for check in native_doctor.checks if check.id == "native-runner"
        )
        if choice == "local":
            selected_runner = "local"
        elif choice == "container":
            selected_runner = "container"
        else:
            raise ValueError(f"Doctor selected an unknown runner: {choice!r}")

        if choice == "local":
            with journal.stage("native-local"):
                native = run_native_project_check(
                    root,
                    NativeProjectCheckRequest(
                        output=native_output,
                        cli=request.cli,
                        project_ids=(project_id,),
                    ),
                    project_configuration_sources=project_configuration_sources,
                )
        else:
            dependency_command, native_command, native, next_actions = _run_container_check(
                root,
                request,
                journal,
                native_output,
                project_configuration_sources,
            )

    if native is not None:
        journal.save_model("native", native)
        project_configuration_sources.require_current(
            root,
            label="Project verification configuration",
        )
        if native.status == "PASS":
            project_summary_path = native_output / project_id / "summary.json"
            if not project_summary_path.is_file():
                raise ValueError("Passing native check has no per-project validation summary")
            validation_summary = read_model(project_summary_path, ValidationSummary)
            unchanged = validation_summary.checks.get("source_unchanged")
            if unchanged is None or unchanged.status != "PASS":
                raise ValueError("Passing native check has no unchanged project source inventory")
            validate_native_summary_binding(
                validation_summary,
                config,
                unchanged.source_hashes,
                project_configuration_sources.toolchains_catalog_source,
            )
        if native.status == "FAIL":
            project_summary_path = native_output / project_id / "summary.json"
            if project_summary_path.is_file():
                diagnosis_summary = project_summary_path
                next_actions = (
                    f"Fix the first native finding in {journal.directory / 'diagnosis.txt'} "
                    + "and rerun into a fresh receipt.",
                )
            else:
                next_actions = (
                    f"Inspect {native_output / 'summary.json'} and the runner command; "
                    + "repair the preflight blocker before retrying.",
                )
        elif native_command is not None and native_command.returncode != 0:
            next_actions = (
                "The container returned a failure after writing a passing summary. "
                + "Inspect native-command.json and retain this receipt for tool repair.",
            )

    return NativeVerificationStageResult(
        doctor=native_doctor,
        runner=selected_runner,
        dependency_command=dependency_command,
        native_command=native_command,
        native=native,
        native_output=native_output,
        diagnosis_summary=diagnosis_summary,
        next_actions=next_actions,
    )


def _run_container_check(
    root: Path,
    request: ProjectVerificationRequest,
    journal: DiagnosticJournal,
    native_output: Path,
    project_configuration_sources: ProjectConfigurationSources,
) -> tuple[CommandEvidence, CommandEvidence | None, CheckAllSummary | None, tuple[str, ...]]:
    """Prepare the exact container runtime, invoke KiCad, and read its summary."""
    image = project_configuration_sources.config.image
    dependencies = journal.directory / "policy-deps"
    dep_relative = dependencies.relative_to(root).as_posix()
    with journal.stage("container-dependencies"):
        dependency_command = run_command(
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
                image,
                "--output",
                dep_relative,
            ),
            600,
        )
        journal.save_model("dependency-command", dependency_command)
    if dependency_command.returncode != 0:
        return (
            dependency_command,
            None,
            None,
            (
                "Open dependency-command.json for the image probe or wheel-resolution "
                + "error; start Docker, restore package access, then rerun into a fresh receipt.",
            ),
        )
    try:
        runtime_environment = read_model(
            dependencies / "runtime-environment.json",
            NativeRuntimeEnvironmentReceipt,
        )
        if runtime_environment.image != image:
            raise ValueError("Runtime environment image differs from selected project image")
    except (OSError, ValueError) as exc:
        return (
            dependency_command,
            None,
            None,
            (
                "Native dependency preparation returned success without a valid "
                + f"runtime-environment.json ({exc}); inspect dependency-command.json "
                + "and rerun into a fresh receipt.",
            ),
        )

    journal.save_model("runtime-environment", runtime_environment)
    require_current_native_runtime_environment(dependencies, runtime_environment)
    with journal.stage("native-container"):
        native_command = run_command(
            root,
            container_command(
                root,
                image,
                request.project_id,
                dependencies,
                native_output,
            ),
            900,
        )
        journal.save_model("native-command", native_command)
    require_current_native_runtime_environment(dependencies, runtime_environment)
    summary_path = native_output / "summary.json"
    native = read_model(summary_path, CheckAllSummary) if summary_path.is_file() else None
    if native is None and native_command.returncode != 0:
        next_actions = (
            "Open native-command.json for Docker or KiCad stderr; verify the pinned image and "
            + "Docker mount, then rerun into a fresh receipt.",
        )
    elif native is None:
        next_actions = (
            "The container returned success without native/summary.json. "
            + "Inspect native-command.json and report this as a runner defect.",
        )
    else:
        next_actions = ()
    return dependency_command, native_command, native, next_actions
