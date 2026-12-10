"""MCP adapter for the source-bound temperature review."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .mcp_server_guardrails import service_operation
from .mcp_workflow_paths import fresh_output
from .thermal_review import build_thermal_review
from .thermal_review_models import ThermalReviewReport


def register_thermal_review_tool(
    server: MCPServer[None], root: Path, operation: Lock, create_only: ToolAnnotations
) -> None:
    """Expose the same typed thermal review used by the CLI."""

    def export_thermal_review(
        project_id: str,
        view_id: str,
        measured_receipt: str,
        capture: str,
        requirement: str | None = None,
    ) -> ThermalReviewReport:
        """Review recorded temperature against exact authored Celsius limits."""
        with service_operation(operation):
            return build_thermal_review(
                root,
                project_id,
                Path(measured_receipt),
                Path(capture),
                None if requirement is None else Path(requirement),
                fresh_output(root, "thermal-review", view_id),
            )

    server.tool(annotations=create_only)(export_thermal_review)
