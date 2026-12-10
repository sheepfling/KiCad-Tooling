"""Register source-bound offline visualization exports."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .mcp_visualization_evidence_exports import register_evidence_visualization_exports
from .mcp_visualization_layout_exports import register_layout_visualization_exports
from .mcp_visualization_product_exports import register_product_visualization_exports


def register_visualization_export_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
    permitted_sources: tuple[Path, ...],
) -> None:
    """Bind fresh, ignored visualization receipts to the shared typed services."""
    register_layout_visualization_exports(server, root, operation, create_only, permitted_sources)
    register_product_visualization_exports(server, root, operation, create_only, permitted_sources)
    register_evidence_visualization_exports(server, root, operation, create_only, permitted_sources)
