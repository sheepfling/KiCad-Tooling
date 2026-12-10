"""Register the read-only CLI/MCP surface coverage inspection tool."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .mcp_server_guardrails import service_operation
from .surface import inspect_tool_surfaces as inspect_surfaces
from .surface_models import ToolSurfaceReport


def register_surface_inspection_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
) -> None:
    """Register the inspection of declared CLI/MCP coverage and drift."""

    def inspect_tool_surfaces() -> ToolSurfaceReport:
        """Compare CLI and full MCP coverage, declared gaps and interface drift.

        This covers all server capabilities, not only those enabled in this session.
        PASS requires interface coverage and core parity policy; behavior tests are
        NOT_RUN by this inspection. The full CI gate executes the referenced tests.
        """
        with service_operation(operation):
            return inspect_surfaces(root)

    server.tool(annotations=read_only)(inspect_tool_surfaces)
