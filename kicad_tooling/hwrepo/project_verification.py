"""Application service for one source-scoped project verification run."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from .design_lint_report_models import DesignLintReport
from .diagnostic_journal import DiagnosticJournal
from .diagnostic_operation_models import ProjectDiagnosticRequest
from .diagnostic_reporting import format_text
from .diagnostics import diagnose_project_request
from .diagnostics_models import DiagnosticReport
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_static_pipeline import (
    ProjectStaticPipelineCapture,
    run_project_static_pipeline,
    run_project_static_pipeline_capture,
)
from .project_static_pipeline_models import (
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
)
from .project_verification_models import ProjectVerificationRequest
from .project_verification_native import run_native_verification_stage
from .project_verification_report_models import ProjectVerificationReport
from .repository import checkout_input_hashes
from .verification_receipts import save_verification_output_manifest


class SelectionFailure(Exception):
    """A user-selected project cannot be discovered from the repository contract."""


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
    portable_capture: ProjectStaticPipelineCapture | None = None
    config = None
    project_configuration_sources: ProjectConfigurationSources | None = None
    project_configuration_selection: ProjectConfigurationSelection | None = None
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
    status: Literal["PASS", "FAIL", "ERROR"] = "FAIL"

    def diagnose(native_report: Path | None = None) -> DiagnosticReport:
        result = diagnose_project_request(
            root,
            ProjectDiagnosticRequest(
                project_id=project_id,
                native_report=native_report,
            ),
            journal,
            project_configuration_sources=project_configuration_sources,
            project_configuration_selection=project_configuration_selection,
            portable_capture=portable_capture,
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
                project_configuration_sources = capture_project_configuration_by_id(
                    root,
                    project_id,
                )
                project_configuration_sources.require_current(
                    root,
                    label="Project verification configuration",
                )
                project_configuration_selection = ProjectConfigurationSelection.from_project(
                    project_configuration_sources
                )
                config = project_configuration_sources.config
                selected = (project_id,)
            except (OSError, ValueError, StopIteration) as exc:
                raise SelectionFailure(str(exc)) from exc
        with journal.stage("portable"):
            portable_request = ProjectStaticPipelineRequest(project_ids=selected)
            try:
                portable_capture = run_project_static_pipeline_capture(
                    root,
                    portable_request,
                    project_configuration_selection=project_configuration_selection,
                    source_hashes_before=source_before,
                )
                portable = portable_capture.report
            except (OSError, ValueError, StopIteration) as exc:
                journal.event("portable-source", "UNAVAILABLE", str(exc))
                portable = run_project_static_pipeline(
                    root,
                    portable_request,
                    project_configuration_selection=project_configuration_selection,
                )
            journal.save_model("portable", portable)
            project_configuration_sources.require_current(
                root,
                label="Project verification configuration",
            )
        if (
            portable.status != "PASS"
            or portable_capture is None
            or not portable_capture.source_stable
        ):
            diagnosis = diagnose()
            if portable.status != "PASS":
                next_actions = (
                    f"Fix the first blocking finding in {journal.directory / 'diagnosis.txt'}.",
                )
            else:
                next_actions = (
                    "Rerun project verification after the checkout can be inventoried as one stable source snapshot.",
                )
        elif depth == "portable":
            status = "PASS"
        else:
            native_stage = run_native_verification_stage(
                root,
                request,
                journal,
                project_configuration_sources=project_configuration_sources,
            )
            native_doctor = native_stage.doctor
            selected_runner = native_stage.runner
            dependency_command = native_stage.dependency_command
            native_command = native_stage.native_command
            native = native_stage.native
            next_actions = native_stage.next_actions
            if native_stage.diagnosis_summary is not None:
                diagnosis = diagnose(native_stage.diagnosis_summary)
            if native_stage.passed:
                status = "PASS"

            summary_path = native_stage.native_output / project_id / "summary.json"
            if (
                native is not None
                and config.kind.value in {"pcb", "schematic"}
                and (summary_path.is_file() or config.design_lint is not None)
            ):
                from .design_lint_inspection_models import DesignLintInspectionRequest
                from .design_lint_project_inspection import inspect_design_lint_request

                with journal.stage("design-lint"):
                    design_lint_report = inspect_design_lint_request(
                        root,
                        DesignLintInspectionRequest(
                            project_id=project_id,
                            native_summary=summary_path,
                        ),
                        project_configuration_sources=project_configuration_sources,
                    )
                    journal.save_model("design-lint", design_lint_report)
                if design_lint_report.status != "PASS":
                    status = "FAIL"
                    next_actions += (
                        (
                            "Review the design-lint findings and project-owned decisions in "
                            f"{journal.directory / 'design-lint.json'}."
                        ),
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
                    project_configuration_sources=project_configuration_sources,
                )
                journal.save_model("electrical", electrical_report)
            if electrical_report.status != "PASS":
                status = "FAIL"
                next_actions = (
                    f"Resolve the electrical findings in {electrical_report.run_directory}.",
                )
        project_configuration_sources.require_current(
            root,
            label="Project verification configuration",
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
        schema_version="2",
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
