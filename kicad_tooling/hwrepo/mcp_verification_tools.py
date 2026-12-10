"""Register MCP project verification and contract-evidence operations."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_checks as checks
from . import mcp_workflow as workflow
from .contract_coach_models import ContractCoachReport
from .contracts import repo_path
from .diagnostics_models import DiagnosticReport
from .doctor import NativeRunner
from .mcp_response_models import McpNativeScopeReport, McpScopeReport
from .mcp_server_guardrails import service_operation
from .project_verification import verify_request
from .project_verification_models import ProjectVerificationRequest, VerificationDepth
from .project_verification_report_models import ProjectVerificationReport
from .review_overview import build_review_overview
from .review_overview_models import ReviewOverviewReport


def register_contract_inspection_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
) -> None:
    """Bind read-only inspection of source-bound contract evidence."""

    def inspect_contract(project_id: str, native_summary: str) -> ContractCoachReport:
        """Compare source-bound native observations with authored expectations; retain UNREVIEWED.

        native_summary is a repository-relative build artifact. This reads evidence;
        it does not execute KiCad or modify the independent test contract.
        """
        with service_operation(operation):
            return workflow.inspect_contract(root, project_id, native_summary)

    server.tool(annotations=read_only)(inspect_contract)


def register_project_verification_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
) -> None:
    """Bind project checks, diagnosis, and contract capture under the check opt-in."""

    def check_native_scope(
        view_id: str,
        project_ids: Sequence[str] | None = None,
        product_ids: Sequence[str] | None = None,
        tags: Sequence[str] | None = None,
        exclude_tags: Sequence[str] | None = None,
    ) -> McpNativeScopeReport:
        """Run the CLI grouped native lane with local kicad-cli and retain every failure.

        Matches kicad_tooling.ci --kicad. Include selectors form a union then exclusions
        subtract. Output uses fresh build/native/view_id. Each board checks its
        exact toolchain. Use check_project for automatic/container runner selection.
        """
        with service_operation(operation):
            return checks.check_native_scope(
                root,
                view_id,
                tuple(project_ids or ()),
                tuple(product_ids or ()),
                tuple(tags or ()),
                tuple(exclude_tags or ()),
            )

    server.tool(annotations=execution)(check_native_scope)

    def check_project(
        project_id: str,
        depth: VerificationDepth = "portable",
        runner: NativeRunner = "auto",
    ) -> ProjectVerificationReport:
        """Run trusted project tests and keep a fresh ignored verification receipt.

        This executes repository code, which may change files or contact services.
        Native depth uses exact local KiCad or pinned Docker and may download images
        and dependencies. Inspect status, diagnosis and run_directory in the report.
        """
        with service_operation(operation):
            # DiagnosticJournal creates this directory; reject links before it writes.
            repo_path(root, "build/diagnostics")
            return verify_request(
                root,
                ProjectVerificationRequest(
                    project_id=project_id,
                    depth=depth,
                    runner=runner,
                ),
            )

    server.tool(annotations=execution)(check_project)

    def diagnose_project(
        project_id: str,
        native_report: str | None = None,
        bom: str | None = None,
    ) -> DiagnosticReport:
        """Run project diagnosis with repair findings, optional native evidence and BOM review.

        Executes project/product tests and saves a receipt. Native report and BOM
        paths must be repository-relative build artifacts; BOM requires a matching
        native report. Stale or mismatched evidence must be repaired, not waived.
        """
        with service_operation(operation):
            return workflow.diagnose_project(root, project_id, native_report, bom)

    server.tool(annotations=execution)(diagnose_project)

    def capture_contract(
        project_id: str,
        runner: NativeRunner = "auto",
    ) -> ContractCoachReport:
        """Capture exact-toolchain netlist observations for review; never author expectations."""
        with service_operation(operation):
            return workflow.capture_contract(root, project_id, runner)

    server.tool(annotations=execution)(capture_contract)

    def check_scope(
        project_ids: Sequence[str] | None = None,
        product_ids: Sequence[str] | None = None,
        tags: Sequence[str] | None = None,
        exclude_tags: Sequence[str] | None = None,
        shard: str | None = None,
        jobs: int = 1,
    ) -> McpScopeReport:
        """Run selected project/product/tag checks or the full portable gate when unselected.

        Include selectors form a union; excluded tags subtract afterward. Executes
        repository tests. Use the full gate after shared tooling, catalog or policy edits.
        """
        with service_operation(operation):
            return workflow.check_scope(
                root,
                tuple(project_ids or ()),
                tuple(product_ids or ()),
                tuple(tags or ()),
                tuple(exclude_tags or ()),
                shard,
                jobs,
            )

    server.tool(annotations=execution)(check_scope)


def register_review_overview_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
) -> None:
    """Bind an offline index over explicitly selected saved project evidence."""

    def export_review_overview(
        project_id: str,
        view_id: str,
        native_summary: str | None = None,
        findings_view: str | None = None,
        parts_report: str | None = None,
        three_d_report: str | None = None,
        charts_report: str | None = None,
        verification_report: str | None = None,
    ) -> ReviewOverviewReport:
        """Index saved evidence in one offline project page without running checks or approval."""
        with service_operation(operation):
            return build_review_overview(
                root,
                project_id,
                native_summary=None if native_summary is None else Path(native_summary),
                findings_view=None if findings_view is None else Path(findings_view),
                parts_report=None if parts_report is None else Path(parts_report),
                three_d_report=None if three_d_report is None else Path(three_d_report),
                charts_report=None if charts_report is None else Path(charts_report),
                verification_report=None
                if verification_report is None
                else Path(verification_report),
                output=workflow.fresh_output(root, "review-overview", view_id),
            )

    server.tool(annotations=create_only)(export_review_overview)
