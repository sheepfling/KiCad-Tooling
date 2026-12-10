"""Register preparation and external submission of reviewed supplier handoffs."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_parts_extensions as part_workflow
from .mcp_server_guardrails import service_operation
from .supplier_handoff_models import SupplierHandoffReport


def register_supplier_handoff_prepare_tool(
    server: MCPServer[None], root: Path, operation: Lock, create_only: ToolAnnotations
) -> None:
    """Register source-bound payload preparation without supplier contact."""

    def prepare_supplier_handoff(
        project_id: str,
        view_id: str,
        parts_report: str,
    ) -> SupplierHandoffReport:
        """Prepare a source-bound DigiKey BOM payload for review without contacting the supplier.

        Inspect the retained payload, transmitted fields and handoff SHA-256 before
        a separate submission. This creates neither a supplier list nor a purchase.
        """
        with service_operation(operation):
            return part_workflow.prepare_supplier_handoff(root, project_id, view_id, parts_report)

    server.tool(annotations=create_only)(prepare_supplier_handoff)


def register_supplier_handoff_submission_tool(
    server: MCPServer[None], root: Path, operation: Lock, execution: ToolAnnotations
) -> None:
    """Register the externally visible submission behind its dedicated host opt-in."""

    def submit_supplier_handoff(handoff: str, expected_sha256: str) -> SupplierHandoffReport:
        """Submit one explicitly reviewed BOM to DigiKey for external product matching.

        Sends the prepared identifiers, quantities, references and manufacturer notes.
        Requires the exact reviewed handoff digest and current source. An attempt is
        recorded before transmission; repeated or uncertain attempts never retry.
        No order is placed. This capability requires host --allow-supplier-submissions.
        """
        with service_operation(operation):
            return part_workflow.submit_supplier_handoff(root, handoff, expected_sha256)

    server.tool(annotations=execution)(submit_supplier_handoff)
