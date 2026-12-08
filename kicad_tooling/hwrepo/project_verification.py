"""Application service for one source-scoped project verification run."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from .command_evidence_models import CommandEvidence
from .container_git import git_metadata_mounts
from .contracts import read_model
from .design_lint_report_models import DesignLintReport
from .diagnostic_journal import DiagnosticJournal
from .diagnostic_operation_models import ProjectDiagnosticRequest
from .diagnostic_reporting import format_text
from .diagnostics import diagnose_project_request
from .diagnostics_models import DiagnosticReport
from .discovery import load_config, load_registry
from .doctor import doctor
from .native_container_context import NATIVE_CONTAINER_IMAGE_ENV
from .native_project_check import run_native_project_check
from .native_project_check_models import CheckAllSummary, NativeProjectCheckRequest
from .project_models import has_independent_connectivity_expectations
from .project_static_pipeline import run_project_static_pipeline
from .project_static_pipeline_models import (
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
)
from .project_verification_models import ProjectVerificationRequest
from .project_verification_report_models import ProjectVerificationReport
from .repository import checkout_input_hashes
from .selection import ProjectSelector, resolve_project_ids
from .verification_receipts import save_verification_output_manifest


class SelectionFailure(Exception):
    """A user-selected project cannot be discovered from the repository contract."""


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

        def output(value: bytes | str | None) -> str:
            return (
                value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value or ""
            )

        return CommandEvidence(
            argv=argv,
            started_utc=started,
            returncode=124,
            stdout=output(exc.stdout),
            stderr=output(exc.stderr),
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


def format_report(
    result: ProjectVerificationReport, detail: Literal["brief", "full"] = "brief"
) -> str:
    """Keep routine output short while retaining exact repair findings in the receipt."""
    lines = [
        f"Project verify: {result.status}",
        f"Project: {result.project_id}",
        f"Depth: {result.depth}",
        f"Portable: {result.portable.status if result.portable is not None else 'NOT_RUN'}",
    ]
    if result.depth in {"native", "electrical"}:
        lines.append(f"Runner: {result.runner}")
        lines.append(f"Native: {result.native.status if result.native is not None else 'NOT_RUN'}")
    lines.append(f"Design lint: {result.design_lint.status if result.design_lint else 'NOT_RUN'}")
    if result.design_lint is not None:
        open_findings = sorted(
            (finding for finding in result.design_lint.findings if finding.disposition == "OPEN"),
            key=lambda finding: (finding.rule_id, finding.subject.casefold(), finding.subject),
        )
        if open_findings:
            lines.append(f"Open design-lint findings: {len(open_findings)}")
            visible_findings = open_findings if detail == "full" else open_findings[:5]
            for finding in visible_findings:
                disposition = "BLOCK" if finding.mode == "block" else "REVIEW"
                lines.append(f"  {disposition} {finding.rule_id}: {finding.subject}")
            if len(visible_findings) < len(open_findings):
                lines.append(
                    f"  {len(open_findings) - len(visible_findings)} more; see design-lint.json."
                )
    lines.append(
        f"Electrical analysis: {result.electrical.status if result.electrical else 'NOT_RUN'}"
    )
    lines.append(f"Receipt: {result.run_directory}")
    if result.error:
        lines.append(f"Tool error: {result.error}")
    if result.diagnosis is not None:
        lines.append(format_text(result.diagnosis, detail))
    for action in result.next_actions:
        lines.append(f"Next: {action}")
    if result.status != "PASS":
        lines.append(
            "Full evidence: verification.json, events.log, and stage reports in the receipt."
        )
    return "\n".join(lines)


def verify_request(root: Path, request: ProjectVerificationRequest) -> ProjectVerificationReport:
    """Run the typed project-verification operation and retain its evidence."""
    project_id = request.project_id
    depth = request.depth
    runner = request.runner
    cli = request.cli
    output = request.output
    detail = request.detail
    ngspice = request.ngspice
    root = root.resolve()
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", project_id) is None:
        raise ValueError("Project ID must use letters, digits, periods, underscores or hyphens")
    if output is not None:
        output = (root / output).resolve() if not output.is_absolute() else output.resolve()
        if not output.is_relative_to(root / "build"):
            raise ValueError("Verification output must be under this repository's ignored build/")
    journal = DiagnosticJournal(root, project_id, output, label="verify")
    try:
        source_before = checkout_input_hashes(root)
    except (OSError, ValueError) as exc:
        source_before = None
        journal.event("source-manifest", "UNAVAILABLE", str(exc))
    portable: ProjectStaticPipelineReport | None = None
    config = None
    native_doctor = None
    dependency_command = None
    native_command = None
    native = None
    electrical_report = None
    design_lint_report: DesignLintReport | None = None
    diagnosis: DiagnosticReport | None = None
    selected_runner: Literal["none", "local", "container"] = "none"
    next_actions: tuple[str, ...] = ()
    error: str | None = None
    status: Literal["PASS", "REVIEW", "FAIL", "ERROR"] = "FAIL"

    def diagnose(native_report: Path | None = None) -> DiagnosticReport:
        result = diagnose_project_request(
            root,
            ProjectDiagnosticRequest(
                project_id=project_id,
                native_report=native_report,
                portable_report=portable,
            ),
            journal,
        )
        result = result.model_copy(update={"run_directory": str(journal.directory)})
        journal.save_model("diagnosis", result)
        (journal.directory / "diagnosis.txt").write_text(
            format_text(result, detail) + "\n",
            encoding="utf-8",
        )
        return result

    try:
        with journal.stage("project-selection"):
            try:
                selected = resolve_project_ids(root, ProjectSelector(project_ids=(project_id,)))
                project = next(
                    item for item in load_registry(root).projects if item.id == selected[0]
                )
                config = load_config(root, project.config)
            except (OSError, ValueError, StopIteration) as exc:
                raise SelectionFailure(str(exc)) from exc
        with journal.stage("portable"):
            portable = run_project_static_pipeline(
                root, ProjectStaticPipelineRequest(project_ids=selected)
            )
            journal.save_model("portable", portable)
        if portable.status != "PASS":
            diagnosis = diagnose()
            next_actions = (
                f"Fix the first blocking finding in {journal.directory / 'diagnosis.txt'}.",
            )
        elif depth == "portable":
            status = "PASS"
        else:
            with journal.stage("runner-readiness"):
                native_doctor = doctor(
                    root,
                    native=True,
                    toolchain_id=config.toolchain_id,
                    cli=cli,
                    project_id=project_id,
                    runner=runner,
                    electrical=depth == "electrical",
                    ngspice=ngspice,
                )
                journal.save_model("doctor", native_doctor)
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
                native_output = journal.directory / "native"
                if choice == "local":
                    with journal.stage("native-local"):
                        native = run_native_project_check(
                            root,
                            NativeProjectCheckRequest(
                                output=native_output,
                                cli=cli,
                                project_ids=(project_id,),
                            ),
                        )
                else:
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
                                config.image,
                                "--output",
                                dep_relative,
                            ),
                            600,
                        )
                        journal.save_model("dependency-command", dependency_command)
                    if dependency_command.returncode != 0:
                        next_actions = (
                            "Open dependency-command.json for the image probe or wheel-resolution "
                            + "error; start Docker, restore package access, then rerun into a fresh receipt.",
                        )
                    else:
                        with journal.stage("native-container"):
                            native_command = run_command(
                                root,
                                container_command(
                                    root,
                                    config.image,
                                    project_id,
                                    dependencies,
                                    native_output,
                                ),
                                900,
                            )
                            journal.save_model("native-command", native_command)
                        summary_path = native_output / "summary.json"
                        if summary_path.is_file():
                            native = read_model(summary_path, CheckAllSummary)
                        if native is None and native_command.returncode != 0:
                            next_actions = (
                                "Open native-command.json for Docker or KiCad stderr; verify the "
                                + "pinned image and Docker mount, then rerun into a fresh receipt.",
                            )
                        elif native is None:
                            next_actions = (
                                "The container returned success without native/summary.json. "
                                + "Inspect native-command.json and report this as a runner defect.",
                            )
                if native is not None:
                    journal.save_model("native", native)
                    if native.status in {"FAIL", "REVIEW"}:
                        project_summary = native_output / project_id / "summary.json"
                        if project_summary.is_file():
                            diagnosis = diagnose(project_summary)
                            has_blocking = any(
                                item.severity == "BLOCKING" for item in diagnosis.findings
                            )
                            if native.status == "FAIL" or has_blocking:
                                status = "FAIL"
                                next_actions = (
                                    f"Resolve the first blocking finding in {journal.directory / 'diagnosis.txt'} "
                                    + "and rerun into a fresh receipt.",
                                )
                            else:
                                status = "REVIEW"
                                next_actions = (
                                    f"Review the open findings in {journal.directory / 'diagnosis.txt'} "
                                    + "and record any required project-owned dispositions.",
                                )
                        else:
                            status = "FAIL"
                            next_actions = (
                                f"Inspect {native_output / 'summary.json'} and the runner command; "
                                + "repair the preflight blocker before retrying.",
                            )
                    elif native_command is not None and native_command.returncode != 0:
                        next_actions = (
                            "The container returned a failure after writing a passing summary. "
                            + "Inspect native-command.json and retain this receipt for tool repair.",
                        )
                    else:
                        status = "PASS"
                summary_path = native_output / project_id / "summary.json"
                if (
                    native is not None
                    and config.kind.value in {"pcb", "schematic"}
                    and (summary_path.is_file() or config.design_lint is not None)
                ):
                    from .design_lint import inspect_request as inspect_design_lint
                    from .design_lint_inspection_models import DesignLintInspectionRequest

                    with journal.stage("design-lint"):
                        design_lint_report = inspect_design_lint(
                            root,
                            DesignLintInspectionRequest(
                                project_id=project_id,
                                native_summary=summary_path,
                            ),
                        )
                        journal.save_model("design-lint", design_lint_report)
                    if design_lint_report.status != "PASS":
                        has_connectivity_contract = has_independent_connectivity_expectations(
                            config.validation
                        )
                        status = (
                            "REVIEW"
                            if design_lint_report.status == "REVIEW"
                            and status == "PASS"
                            and has_connectivity_contract
                            else "FAIL"
                            if design_lint_report.status in {"FAIL", "BLOCKED"}
                            or not has_connectivity_contract
                            else status
                        )
                        if not has_connectivity_contract:
                            next_actions += (
                                "Author independent component and net connectivity expectations before rerunning.",
                            )
                        if not any("design-lint.json" in item for item in next_actions):
                            next_actions += (
                                "Review the design-lint findings and project-owned decisions in "
                                f"{journal.directory / 'design-lint.json'}."
                                if design_lint_report.status == "REVIEW"
                                else "Resolve the design-lint blocker in "
                                f"{journal.directory / 'design-lint.json'}.",
                            )
        if depth == "electrical" and status == "PASS":
            from .electrical_operation_models import ElectricalAnalysisRequest
            from .electrical_runner import analyze_request

            with journal.stage("electrical"):
                electrical_report = analyze_request(
                    root,
                    ElectricalAnalysisRequest(
                        project_id=project_id,
                        output=journal.directory / "electrical",
                        native_summary=journal.directory / "native" / project_id / "summary.json",
                        cli=cli,
                        ngspice=ngspice,
                        runner_mode=runner,
                    ),
                )
                journal.save_model("electrical", electrical_report)
            if electrical_report.status != "PASS":
                status = "FAIL"
                next_actions = (
                    f"Resolve the electrical findings in {electrical_report.run_directory}.",
                )

    except SelectionFailure:
        diagnosis = diagnose()
        next_actions = (f"Repair the selection finding in {journal.directory / 'diagnosis.txt'}.",)
    except KeyboardInterrupt as exc:
        journal.fail(exc)
        raise
    except Exception as exc:  # noqa: BLE001 - retain a receipt for unexpected runner errors
        journal.fail(exc)
        status = "ERROR"
        error = f"{type(exc).__name__}: {exc}"
        next_actions = (
            f"Inspect {journal.directory / 'events.log'} and "
            + f"{journal.directory / 'error.txt'}; report a tool defect if inputs are valid.",
        )

    if (
        status == "PASS"
        and depth != "electrical"
        and config is not None
        and config.kind.value in {"pcb", "schematic"}
    ):
        next_actions += (
            "Full electrical analysis was not run at this depth. Review grounding, power and "
            "transient/frequency applicability with the electrical owner; "
            + (
                f"start with kicad-team electrical --project {project_id} --init, then "
                if config.electrical is None
                else ""
            )
            + f"run kicad-team verify --project {project_id} --depth electrical. "
            "Any configured static budgets or native grounding checks retain their separate results.",
        )

    result = ProjectVerificationReport(
        project_id=project_id,
        depth=depth,
        runner=selected_runner,
        run_directory=str(journal.directory),
        portable=portable,
        doctor=native_doctor,
        dependency_command=dependency_command,
        native_command=native_command,
        native=native,
        design_lint=design_lint_report,
        electrical=electrical_report,
        diagnosis=diagnosis,
        status=status,
        next_actions=next_actions,
        error=error,
    )
    human_text = format_report(result, detail)
    if status == "ERROR":
        journal.save_model("verification", result)
        (journal.directory / "verification.txt").write_text(human_text + "\n", encoding="utf-8")
    else:
        journal.finish_named("verification", result, human_text, status)
    if source_before is not None:
        try:
            save_verification_output_manifest(root, journal.directory, source_before)
        except (OSError, ValueError) as exc:
            journal.event("source-manifest", "UNAVAILABLE", str(exc))
    return result
