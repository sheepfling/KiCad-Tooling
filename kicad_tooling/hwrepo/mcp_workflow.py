"""MCP diagnosis and review adapters with compatibility re-exports."""

from __future__ import annotations

from pathlib import Path

from . import (
    contract_coach,
    design_lint,
    diagnostics,
    rescue,
)
from . import (
    mcp_3d_workflow as _mcp_3d_workflow,
)
from . import (
    mcp_generation_workflow as _mcp_generation_workflow,
)
from . import (
    mcp_workflow_paths as _mcp_workflow_paths,
)
from . import (
    model_population as _model_population,
)
from .contract_coach_models import ContractCoachReport
from .design_lint_inspection_models import DesignLintInspectionRequest
from .design_lint_reconciliation import (
    parse_baseline_design_lint_report,
)
from .design_lint_reconciliation_models import DesignLintReconciliationReport
from .design_lint_reconciliation_readback import build_design_lint_reconciliation_readback
from .design_lint_reconciliation_readback_models import DesignLintReconciliationReadback
from .design_lint_report_models import DesignLintReport
from .diagnostic_operation_models import (
    ImportDiagnosticRequest,
    ProjectDiagnosticRequest,
    ProjectRescueRequest,
)
from .diagnostic_reporting import format_text
from .diagnostics_models import DiagnosticReport, LocalRescueReport
from .doctor import NativeRunner
from .mcp_release_workflow import (
    captured_command,
    check_release,
    clean_source,
    export_project,
    package_release,
    prepare_review,
    prepare_review_scope,
    restore_package,
    selected_cli,
    verify_package,
)
from .mcp_response_models import McpScopeReport
from .mcp_workflow_journal import journal
from .portable_pipeline import run_portable_pipeline
from .project_static_pipeline_models import ProjectStaticPipelineRequest
from .selection import ProjectSelector, resolve_project_ids
from .sharding import shard_projects
from .static_pipeline_models import RepositoryStaticPipelineRequest

__all__ = (
    "apply_model_population",
    "artifact_file",
    "capture_contract",
    "captured_command",
    "check_release",
    "check_scope",
    "clean_source",
    "diagnose_import",
    "diagnose_project",
    "export_3d",
    "export_project",
    "fresh_output",
    "generate_views",
    "identifier",
    "inspect_3d_models",
    "inspect_contract",
    "inspect_design_lint",
    "model_population",
    "native_summary_path",
    "package_release",
    "pcb_config",
    "prepare_review",
    "prepare_review_scope",
    "preview_model_population",
    "reconcile_design_lint",
    "reconcile_design_lint_with_current_report",
    "rescue_project",
    "restore_package",
    "selected_cli",
    "selected_project",
    "verify_package",
)


model_population = _model_population


generate_views = _mcp_generation_workflow.generate_views


apply_model_population = _mcp_3d_workflow.apply_model_population


export_3d = _mcp_3d_workflow.export_3d


inspect_3d_models = _mcp_3d_workflow.inspect_3d_models


pcb_config = _mcp_3d_workflow.pcb_config


preview_model_population = _mcp_3d_workflow.preview_model_population


artifact_file = _mcp_workflow_paths.artifact_file


fresh_output = _mcp_workflow_paths.fresh_output


identifier = _mcp_workflow_paths.identifier


native_summary_path = _mcp_workflow_paths.native_summary_path


selected_project = _mcp_workflow_paths.selected_project


def diagnose_import(
    root: Path,
    source: Path,
    project_id: str,
    toolchain_id: str,
) -> DiagnosticReport:
    """Diagnose an already-authorized import source and retain the preview receipt."""
    with journal(root, project_id) as receipt:
        result = diagnostics.diagnose_import_request(
            root,
            ImportDiagnosticRequest(
                source=source,
                project_id=project_id,
                toolchain_id=toolchain_id,
            ),
            receipt,
        )
        result = result.model_copy(update={"run_directory": str(receipt.directory)})
        receipt.finish(result, format_text(result, "full"), result.status)
        return result


def diagnose_project(
    root: Path,
    project_id: str,
    native_report: str | None = None,
    bom: str | None = None,
) -> DiagnosticReport:
    """Run selected diagnosis; optional native/BOM inputs must be ignored artifacts."""
    if bom is not None and native_report is None:
        raise ValueError("BOM diagnosis requires the selected project's native_report")
    native = None if native_report is None else native_summary_path(root, native_report)
    bom_path = None if bom is None else artifact_file(root, bom)
    with journal(root, project_id) as receipt:
        result = diagnostics.diagnose_project_request(
            root,
            ProjectDiagnosticRequest(
                project_id=project_id,
                native_report=native,
                bom=bom_path,
            ),
            receipt,
        )
        result = result.model_copy(update={"run_directory": str(receipt.directory)})
        receipt.finish(result, format_text(result, "full"), result.status)
        return result


def rescue_project(root: Path, project_id: str) -> LocalRescueReport:
    """Retain a local repair view without converting UNVERIFIED_GLOBAL into a pass."""
    with journal(root, project_id) as receipt:
        result = rescue.rescue_project_request(
            root, ProjectRescueRequest(project_id=project_id), receipt
        )
        receipt.finish(result, rescue.format_rescue(result, "full"), result.status)
        return result


def check_scope(
    root: Path,
    project_ids: tuple[str, ...] = (),
    product_ids: tuple[str, ...] = (),
    tags: tuple[str, ...] = (),
    exclude_tags: tuple[str, ...] = (),
    shard: str | None = None,
    jobs: int = 1,
) -> McpScopeReport:
    """Reuse union/exclusion selection; no selectors deliberately invokes the full gate."""
    job_count: int | bool = jobs
    if type(job_count) is not int or not 1 <= job_count <= 32:
        raise ValueError("jobs must be between 1 and 32")
    selector = ProjectSelector(
        project_ids=project_ids,
        product_ids=product_ids,
        tags=tags,
        excluded_tags=exclude_tags,
    )
    selected = list(resolve_project_ids(root, selector)) if selector.active else None
    if shard is not None:
        selected = list(
            shard_projects(
                tuple(selected)
                if selected is not None
                else resolve_project_ids(root, ProjectSelector()),
                shard,
            )
        )
    with journal(root, "scope") as receipt:
        with receipt.stage("portable"):
            request = (
                RepositoryStaticPipelineRequest(workers=jobs)
                if selected is None
                else ProjectStaticPipelineRequest(
                    project_ids=tuple(selected),
                    workers=jobs,
                )
            )
            result = run_portable_pipeline(root, request)
        report = McpScopeReport(
            status=result.status,
            run_directory=str(receipt.directory),
            report=result,
        )
        receipt.finish_named("scope", report, f"Scope check: {report.status}", report.status)
        return report


def inspect_contract(root: Path, project_id: str, native_summary: str) -> ContractCoachReport:
    """Read source-bound observations without writing independent test expectations."""
    return contract_coach.inspect_summary(
        root, project_id, native_summary_path(root, native_summary)
    )


def inspect_design_lint(root: Path, project_id: str, native_summary: str) -> DesignLintReport:
    """Review source-bound heuristic findings through the same typed CLI service."""
    return design_lint.inspect_request(
        root,
        DesignLintInspectionRequest(
            project_id=project_id,
            native_summary=native_summary_path(root, native_summary),
        ),
    )


def reconcile_design_lint(
    root: Path,
    project_id: str,
    native_summary: str,
    baseline_report_json: str,
) -> DesignLintReconciliationReport:
    """Compare a saved report with current source-bound lint, preserving both findings."""
    return reconcile_design_lint_with_current_report(
        root,
        project_id,
        native_summary,
        baseline_report_json,
    ).reconciliation


def reconcile_design_lint_with_current_report(
    root: Path,
    project_id: str,
    native_summary: str,
    baseline_report_json: str,
) -> DesignLintReconciliationReadback:
    """Return reconciliation plus the exact current report from that inspection."""
    baseline = parse_baseline_design_lint_report(baseline_report_json)
    current = design_lint.inspect_request(
        root,
        DesignLintInspectionRequest(
            project_id=project_id,
            native_summary=native_summary_path(root, native_summary),
        ),
    )
    return build_design_lint_reconciliation_readback(baseline, current)


def capture_contract(
    root: Path,
    project_id: str,
    runner: NativeRunner = "auto",
) -> ContractCoachReport:
    """Capture an UNREVIEWED netlist with fixed local or digest-pinned native runners."""
    selected_project(root, project_id)
    if runner not in {"auto", "local", "container"}:
        raise ValueError(f"Unknown native runner: {runner}")
    native_runner = (
        contract_coach.LocalNetlistRunner("kicad-cli")
        if runner == "local"
        else contract_coach.ContainerNetlistRunner()
        if runner == "container"
        else contract_coach.AutoNetlistRunner("kicad-cli")
    )
    output = contract_coach.receipt_directory(root, project_id, None)
    result = contract_coach.capture(root, project_id, output, native_runner)
    contract_coach.save_receipt(output, result)
    return result
