"""Register MCP project creation and scoped recovery operations."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_workflow as workflow
from .diagnostics_models import LocalRescueReport
from .mcp_server_guardrails import service_operation
from .project_models import ProjectKind, ProjectScaffoldReport
from .scaffold import new_project as scaffold_project


def register_project_recovery_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
) -> None:
    """Register local recovery for one project when global discovery is broken."""

    def rescue_project(project_id: str) -> LocalRescueReport:
        """Inspect one island when global discovery is broken; always UNVERIFIED_GLOBAL.

        Saves an ignored receipt without running project tests. Repair discovery before
        normal diagnosis/checks; this result is never CI or release evidence.
        """
        with service_operation(operation):
            return workflow.rescue_project(root, project_id)

    server.tool(annotations=create_only)(rescue_project)


def register_project_scaffold_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
) -> None:
    """Register project scaffolding at the composition root's existing write gate."""

    def new_project(
        project_id: str,
        kind: ProjectKind,
        toolchain_id: str,
    ) -> ProjectScaffoldReport:
        """Create a new project skeleton without overwriting an existing island.

        Select kind and toolchain from the repository guidance and inventory. The
        skeleton is incomplete until an engineer supplies the design and expectations.
        """
        with service_operation(operation):
            return scaffold_project(root, project_id, kind, toolchain_id)

    server.tool(annotations=create_only)(new_project)
