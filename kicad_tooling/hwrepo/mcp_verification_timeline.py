"""MCP adapter for explicit verification timeline exports."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .mcp_server_guardrails import service_operation
from .mcp_workflow_paths import fresh_output
from .verification_timeline import build_verification_timeline
from .verification_timeline_models import (
    TimelinePointSelection,
    VerificationTimelineReport,
)


def register_verification_timeline_tool(
    server: MCPServer[None], root: Path, operation: Lock, create_only: ToolAnnotations
) -> None:
    """Expose the same timeline builder used by the command-line interface."""

    def export_verification_timeline(
        project_id: str,
        view_id: str,
        points: tuple[TimelinePointSelection, ...],
    ) -> VerificationTimelineReport:
        """Show ordered saved review evidence and transitions without rerunning checks."""
        with service_operation(operation):
            return build_verification_timeline(
                root,
                project_id,
                points,
                output=fresh_output(root, "verification-timeline", view_id),
            )

    server.tool(annotations=create_only)(export_verification_timeline)
