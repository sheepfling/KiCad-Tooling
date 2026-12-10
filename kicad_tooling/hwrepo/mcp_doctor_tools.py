"""Register the read-only MCP environment readiness check."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .doctor import NativeRunner
from .doctor import doctor as inspect_environment
from .doctor_models import TemplateDoctorReport
from .mcp_server_guardrails import service_operation


def register_doctor_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
) -> None:
    """Register environment readiness without running project tests."""

    def doctor(
        project_id: str | None = None,
        native: bool = False,
        toolchain_id: str | None = None,
        runner: NativeRunner = "auto",
        electrical: bool = False,
    ) -> TemplateDoctorReport:
        """Inspect setup without running project tests; select a project for native readiness."""
        with service_operation(operation):
            return inspect_environment(
                root,
                native=native,
                project_id=project_id,
                toolchain_id=toolchain_id,
                runner=runner,
                electrical=electrical,
                ngspice="ngspice",
            )

    server.tool(annotations=read_only)(doctor)
