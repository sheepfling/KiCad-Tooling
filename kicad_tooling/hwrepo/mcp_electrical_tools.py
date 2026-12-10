"""Register MCP operations for electrical setup, evidence, charts, and analysis."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_electrical as electrical
from . import mcp_new_workflows as new_workflows
from .doctor import NativeRunner
from .electrical_chart_models import ElectricalChartsReport, ElectricalChartsSuiteReport
from .electrical_report_models import (
    ElectricalAnalysisReport,
    ElectricalInputInventory,
    ElectricalSetupReport,
    ElectricalSuiteReport,
)
from .mcp_server_guardrails import service_operation


def register_electrical_setup_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    edit: ToolAnnotations,
) -> None:
    """Register pending electrical-requirement setup under edit authority."""

    def init_electrical(
        project_id: str, ngspice_version: str = "UNREVIEWED"
    ) -> ElectricalSetupReport:
        """Create pending electrical requirements without overwriting existing contracts.

        An engineer must author limits and reviewed model bindings before analysis.
        Initialization does not approve electrical expectations or authorize a build.
        """
        with service_operation(operation):
            return electrical.init_electrical(root, project_id, ngspice_version)

    server.tool(annotations=edit)(init_electrical)


def register_electrical_receipt_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
) -> None:
    """Register source-input capture and chart exports under create-only authority."""

    def capture_electrical_inputs(
        project_id: str,
        view_id: str,
        models: Sequence[str] | None = None,
    ) -> ElectricalInputInventory:
        """Capture UNREVIEWED source/model hashes in a fresh ignored receipt."""
        with service_operation(operation):
            return electrical.capture_electrical_inputs(
                root, project_id, view_id, tuple(models or ())
            )

    server.tool(annotations=create_only)(capture_electrical_inputs)

    def export_electrical_charts(view_id: str, receipt: str) -> ElectricalChartsReport:
        """Export charts and full precision CSV from a saved, hashed electrical receipt.

        This does not rerun simulation or approve physical behavior.
        Missing or failed waveforms remain explicit in the report.
        """
        with service_operation(operation):
            return new_workflows.export_electrical_charts(root, view_id, receipt)

    server.tool(annotations=create_only)(export_electrical_charts)

    def export_electrical_chart_suite(view_id: str, suite: str) -> ElectricalChartsSuiteReport:
        """Export charts for every project in a saved electrical suite receipt."""
        with service_operation(operation):
            return new_workflows.export_electrical_chart_suite(root, view_id, suite)

    server.tool(annotations=create_only)(export_electrical_chart_suite)


def register_electrical_analysis_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
) -> None:
    """Register electrical checks under the host's execution authority."""

    def analyze_electrical(
        project_id: str,
        view_id: str,
        native_summary: str | None = None,
        runner: NativeRunner = "auto",
    ) -> ElectricalAnalysisReport:
        """Analyze reviewed circuit and PCB return-path requirements with fixed toolchains.

        Optional native_summary is source-bound build evidence. FAIL/NOT_CONFIGURED
        remain explicit. Simulated results do not establish physical acceptance.
        """
        with service_operation(operation):
            return electrical.analyze_electrical(root, project_id, view_id, native_summary, runner)

    server.tool(annotations=execution)(analyze_electrical)

    def check_electrical_scope(
        project_ids: Sequence[str] | None = None,
        product_ids: Sequence[str] | None = None,
        tags: Sequence[str] | None = None,
        exclude_tags: Sequence[str] | None = None,
    ) -> ElectricalSuiteReport:
        """Run the CLI's selected electrical suite, preserving failures and missing requirements."""
        with service_operation(operation):
            return electrical.check_electrical_scope(
                root,
                tuple(project_ids or ()),
                tuple(product_ids or ()),
                tuple(tags or ()),
                tuple(exclude_tags or ()),
            )

    server.tool(annotations=execution)(check_electrical_scope)
