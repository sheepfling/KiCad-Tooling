"""Register MCP PCB model review, population, and native 3D export tools."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_3d_workflow as workflow_3d
from . import mcp_planning as planning
from .doctor import NativeRunner
from .mcp_3d_models import McpModelMapAssignment
from .mcp_server_guardrails import service_operation
from .three_d_models import (
    ModelInventoryReport,
    ModelMapAssignment,
    ModelPopulationReport,
    ThreeDReport,
    ThreeDView,
)


def register_model_map_draft_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
    *,
    allow_exports: bool,
) -> None:
    """Expose model-map drafts only when the host enables exports."""
    if not allow_exports:
        return

    def init_model_map(project_id: str, view_id: str) -> ModelPopulationReport:
        """Create a source-bound model-map DRAFT in fresh build/model-maps/view_id.

        The draft lists unassigned footprints with blank model choices and candidate
        hints. Read it as an artifact, independently select physical models, then use
        preview_model_population before applying. The draft does not edit the board.
        """
        with service_operation(operation):
            return planning.init_model_map(root, project_id, view_id)

    server.tool(annotations=create_only)(init_model_map)


def register_3d_model_review_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
    create_only: ToolAnnotations,
) -> None:
    """Bind static model inventory and source-bound assignment preview."""

    def inspect_3d_models(project_id: str) -> ModelInventoryReport:
        """Inspect placed-footprint references; candidate filenames do not prove package fit.

        READY describes static references only. REVIEW preserves missing, hidden
        or toolchain-dependent geometry, and never certifies package identity.
        """
        with service_operation(operation):
            return workflow_3d.inspect_3d_models(root, project_id)

    server.tool(annotations=read_only)(inspect_3d_models)

    def preview_model_population(
        project_id: str,
        board_sha256: str,
        assignments: tuple[McpModelMapAssignment, ...],
    ) -> ModelPopulationReport:
        """Preview explicit assignments and retain a fresh ignored PLAN receipt.

        Supply the board SHA256 from read_project_file and reviewed reference/model
        pairs. Model paths are checkout-relative declared source assets. Review the
        board and manifest diffs before applying; package identity and fit stay
        unverified.
        """
        with service_operation(operation):
            reviewed = tuple(
                ModelMapAssignment(
                    reference=item.reference,
                    model=item.model,
                    candidate_assets=tuple(item.candidate_assets),
                    model_sha256=item.model_sha256,
                )
                for item in assignments
            )
            return workflow_3d.preview_model_population(root, project_id, board_sha256, reviewed)

    server.tool(annotations=create_only)(preview_model_population)


def register_model_population_apply_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    edit: ToolAnnotations,
) -> None:
    """Bind plan application at the composition root's existing edit gate."""

    def apply_model_population(project_id: str, plan: str) -> ModelPopulationReport:
        """Apply a reviewed plan only while source hashes and exact edits still match.

        Give the checkout-relative model-population.json receipt path. Its sibling
        model-map.json supplies the explicit assignments. Close KiCad before
        applying; source, manifest, model hashes and diffs must still match. Rerun
        checks and inspect geometry afterward. This neither selects models nor
        approves fit. Check receipt_error before retrying: APPLIED means source
        edits may already be present even if the operation receipt could not be
        finalized.
        """
        with service_operation(operation):
            return workflow_3d.apply_model_population(root, project_id, plan)

    server.tool(annotations=edit)(apply_model_population)


def register_3d_export_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
) -> None:
    """Bind native 3D exports under the composition root's existing gates."""

    def export_3d(
        project_id: str,
        view_id: str,
        runner: NativeRunner = "auto",
        assembly_variant: str | None = None,
        views: tuple[ThreeDView, ...] | None = None,
    ) -> ThreeDReport:
        """Generate selected PCB images and STEP/GLB in a fresh 3D receipt.

        By default, render all six orthographic sides and four angled views.
        Pass named views to select a smaller set, matching CLI --view. Uses exact
        local KiCad or a pinned container; never edits the board or assigns models.
        Export PASS can still have model coverage REVIEW. Inspect actual geometry
        before making mechanical decisions.
        """
        with service_operation(operation):
            return workflow_3d.export_3d(root, project_id, view_id, runner, assembly_variant, views)

    server.tool(annotations=execution)(export_3d)
