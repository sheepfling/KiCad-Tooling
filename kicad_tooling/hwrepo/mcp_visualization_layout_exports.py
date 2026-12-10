"""Register source-bound board and connectivity views."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .assembly_clearance import build_assembly_clearance
from .assembly_clearance_models import AssemblyClearanceReport
from .assembly_review import build_assembly_review
from .assembly_review_models import AssemblyReviewReport
from .connectivity_atlas import build_connectivity_atlas
from .connectivity_atlas_models import ConnectivityAtlasReport
from .connectivity_view import build_connectivity_view
from .connectivity_view_models import ConnectivityViewReport, ConnectivityViewRequest
from .findings_view import build_findings_view
from .findings_view_models import FindingsViewReport
from .grounding_view import build_grounding_view
from .grounding_view_models import GroundingViewReport
from .mcp_server_guardrails import service_operation
from .mcp_workflow_paths import fresh_output
from .pcb_return_path_view import build_pcb_return_path_view
from .pcb_return_path_view_models import PcbReturnPathViewReport
from .power_tree_view import build_power_tree_view
from .power_tree_view_models import PowerTreeViewReport


def register_layout_visualization_exports(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
    permitted_sources: tuple[Path, ...],
) -> None:
    """Register source-bound board and connectivity views."""

    def export_assembly_clearance(
        project_id: str,
        view_id: str,
        board_receipt: str,
        placement_contract: str,
        clearance_contract: str,
    ) -> AssemblyClearanceReport:
        """Measure retained board geometry to an authored rectangular free space."""
        with service_operation(operation):
            return build_assembly_clearance(
                root,
                project_id,
                Path(board_receipt),
                Path(placement_contract),
                Path(clearance_contract),
                fresh_output(root, "assembly-clearance", view_id),
            )

    server.tool(annotations=create_only)(export_assembly_clearance)

    def export_assembly_review(
        project_id: str, view_id: str, board_receipt: str, placement_contract: str
    ) -> AssemblyReviewReport:
        """Display a hash-bound board and positioned adjacent GLB offline."""
        with service_operation(operation):
            return build_assembly_review(
                root,
                project_id,
                Path(board_receipt),
                Path(placement_contract),
                fresh_output(root, "assembly-review", view_id),
            )

    server.tool(annotations=create_only)(export_assembly_review)

    def export_connectivity_view(receipt: str, net: str, view_id: str) -> ConnectivityViewReport:
        """Explore one exact observed net and its neighboring component terminals."""
        with service_operation(operation):
            return build_connectivity_view(
                ConnectivityViewRequest(
                    root=root,
                    receipt=Path(receipt),
                    net=net,
                    output_directory=fresh_output(root, "connectivity-view", view_id),
                )
            )

    server.tool(annotations=create_only)(export_connectivity_view)

    def export_connectivity_atlas(
        project_id: str, native_summary: str, view_id: str
    ) -> ConnectivityAtlasReport:
        """Browse exact connected and unconnected pins from one current native netlist."""
        with service_operation(operation):
            return build_connectivity_atlas(
                root,
                project_id,
                Path(native_summary),
                fresh_output(root, "connectivity-atlas", view_id),
            )

    server.tool(annotations=create_only)(export_connectivity_atlas)

    def export_findings_view(
        project_id: str, view_id: str, native_summary: str, lint_report: str | None = None
    ) -> FindingsViewReport:
        """Export an offline review of saved source-bound ERC, DRC, and optional lint evidence.

        This reads existing evidence, does not execute KiCad or lint, and keeps
        unmapped findings visible. Outputs use a fresh build/findings-view/view_id.
        """
        with service_operation(operation):
            return build_findings_view(
                root,
                project_id,
                Path(native_summary),
                fresh_output(root, "findings-view", view_id),
                None if lint_report is None else Path(lint_report),
            )

    server.tool(annotations=create_only)(export_findings_view)

    def export_grounding_view(view_id: str, receipt: str, net: str) -> GroundingViewReport:
        """Review one authored ground net against a saved, hash-bound observation."""
        with service_operation(operation):
            return build_grounding_view(
                root, Path(receipt), net, fresh_output(root, "grounding-view", view_id)
            )

    server.tool(annotations=create_only)(export_grounding_view)

    def export_power_tree_view(view_id: str, receipt: str, rail: str) -> PowerTreeViewReport:
        """Review one authored power rail and retained native pin membership."""
        with service_operation(operation):
            return build_power_tree_view(
                root, Path(receipt), rail, fresh_output(root, "power-tree-view", view_id)
            )

    server.tool(annotations=create_only)(export_power_tree_view)

    def export_pcb_return_path_view(
        view_id: str, receipt: str, domain_id: str
    ) -> PcbReturnPathViewReport:
        """Review one authored PCB return domain against retained native copper."""
        with service_operation(operation):
            return build_pcb_return_path_view(
                root,
                Path(receipt),
                domain_id,
                fresh_output(root, "pcb-return-path-view", view_id),
            )

    server.tool(annotations=create_only)(export_pcb_return_path_view)
