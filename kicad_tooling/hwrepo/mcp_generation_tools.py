"""Register product-view generation over the shared typed generation service."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_generation_workflow as workflow
from .mcp_response_models import McpGenerationReport
from .mcp_server_guardrails import service_operation


def register_generate_views_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
) -> None:
    """Bind catalog-derived product and BOM views to a fresh ignored output."""

    def generate_views(
        view_id: str,
        project_ids: Sequence[str] | None = None,
        product_ids: Sequence[str] | None = None,
        tags: Sequence[str] | None = None,
        exclude_tags: Sequence[str] | None = None,
    ) -> McpGenerationReport:
        """Generate product BOMs, harness schedules and review views into fresh ignored output.

        Select projects/products/tags or leave unselected for all configured views.
        These catalog-derived projections are distinct from native assembly/purchasing BOMs.
        """
        with service_operation(operation):
            return workflow.generate_views(
                root,
                view_id,
                tuple(project_ids or ()),
                tuple(product_ids or ()),
                tuple(tags or ()),
                tuple(exclude_tags or ()),
            )

    server.tool(annotations=create_only)(generate_views)
