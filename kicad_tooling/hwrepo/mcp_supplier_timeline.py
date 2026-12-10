"""MCP adapter for the shared supplier offer history service."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .mcp_server_guardrails import service_operation
from .mcp_workflow_paths import fresh_output
from .supplier_timeline import build_supplier_timeline
from .supplier_timeline_models import (
    SupplierTimelinePointSelection,
    SupplierTimelineReport,
)


def register_supplier_timeline_tool(
    server: MCPServer[None], root: Path, operation: Lock, create_only: ToolAnnotations
) -> None:
    """Expose a typed timeline export over selected saved offer snapshots."""

    def export_supplier_timeline(
        project_id: str,
        view_id: str,
        parts_receipt: str,
        points: tuple[SupplierTimelinePointSelection, ...],
        as_of: str,
        max_age_days: int,
    ) -> SupplierTimelineReport:
        """Render ordered, currency-scoped offers from three or more saved snapshots."""
        with service_operation(operation):
            return build_supplier_timeline(
                root,
                project_id,
                Path(parts_receipt),
                points,
                date.fromisoformat(as_of),
                max_age_days,
                fresh_output(root, "supplier-timeline", view_id),
            )

    server.tool(annotations=create_only)(export_supplier_timeline)
