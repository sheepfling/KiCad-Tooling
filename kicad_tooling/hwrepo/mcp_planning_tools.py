"""Register MCP tools for check planning and retained planning inputs."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_planning as planning
from .impact_models import ImpactPlan
from .mcp_server_guardrails import service_operation
from .sourcing_models import SourcingSnapshotReport


def register_planning_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
) -> None:
    """Bind read-only project and sourcing planning services."""

    def plan_impact(
        base: str | None = None,
        head: str = "HEAD",
        paths: tuple[str, ...] | None = None,
        full: bool = False,
        select_project: str | None = None,
        select_tag: str | None = None,
        select_product: str | None = None,
        exclude_tag: str | None = None,
        shard: str | None = None,
    ) -> ImpactPlan:
        """Plan checks from one Git diff, path list, full request or manual selector.

        Git refs resolve to commits before diffing; head defaults to HEAD. exclude_tag
        applies only to manual project/tag/product selection. This does not run checks;
        ambiguous changed paths conservatively select the full scope.
        """
        with service_operation(operation):
            return planning.plan_impact(
                root,
                base,
                head,
                paths,
                full,
                select_project,
                select_tag,
                select_product,
                exclude_tag,
                shard,
            )

    server.tool(annotations=read_only)(plan_impact)

    def inspect_sourcing_snapshot(path: str) -> SourcingSnapshotReport:
        """Check a recorded supplier snapshot, without live sourcing or purchase approval.

        Supply a checkout-relative build artifact containing typed sourcing-snapshot JSON.
        PASS checks recorded offer identities and catalog part references; it does not
        establish current stock, price, component approval or authorization to build.
        """
        with service_operation(operation):
            return planning.inspect_sourcing_snapshot(root, path)

    server.tool(annotations=read_only)(inspect_sourcing_snapshot)
