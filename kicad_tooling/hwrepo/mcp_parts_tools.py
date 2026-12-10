"""Register MCP parts purchasing and reviewed part-selection capabilities."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from threading import Lock
from typing import Annotated

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field, StrictInt

from . import mcp_parts as parts
from . import mcp_parts_extensions as part_workflow
from .doctor import NativeRunner
from .mcp_server_guardrails import service_operation
from .part_selection_models import (
    PartPickerReport,
    PartSelectionAssignment,
    PartSelectionReport,
)
from .purchasing_models import PurchasingReport
from .purchasing_preference_models import McpPurchasingPreferencesResult, PurchasingPreferences


def register_purchasing_preference_tool(
    server: MCPServer[None], root: Path, operation: Lock, edit: ToolAnnotations
) -> None:
    """Register reviewed project purchasing preferences under edit authority."""

    def save_parts_preferences(
        project_id: str,
        preferences: PurchasingPreferences,
        expected_sha256: str | None = None,
    ) -> McpPurchasingPreferencesResult:
        """Save reviewed quantities and exact supplier SKUs to docs/purchasing.json.

        For an existing file, supply its current SHA256 from read_project_file.
        Omit the digest only to create a new file. These choices do not select
        substitutes, verify live supplier data or authorize a purchase.
        """
        with service_operation(operation):
            return parts.save_parts_preferences(root, project_id, preferences, expected_sha256)

    server.tool(annotations=edit)(save_parts_preferences)


def register_parts_preparation_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
    create_only: ToolAnnotations,
    *,
    allow_checks: bool,
) -> None:
    """Register source-bound parts capture and procurement review output."""

    def prepare_parts(
        project_id: str,
        view_id: str,
        native_summary: str | None = None,
        preferences: str | None = None,
        boards: Annotated[StrictInt, Field(gt=0)] | None = None,
        spare_percent: Annotated[StrictInt, Field(ge=0, le=100)] | None = None,
        spare_minimum: Annotated[StrictInt, Field(ge=0)] | None = None,
        runner: NativeRunner = "auto",
    ) -> PurchasingReport:
        """Write a source-bound parts checklist, BOM and conditional DigiKey CSV.

        Reuse a native_summary build artifact or enable checks for fresh native
        capture. Outputs use a fresh build/parts/view_id. Preferences default to
        selected docs/purchasing.json; alternative paths use that island's docs
        or build artifacts. Numeric overrides affect this run only. Metadata
        readiness never authorizes purchasing or overrides failed electrical checks.
        """
        with service_operation(operation):
            return parts.prepare_parts(
                root,
                project_id,
                view_id,
                native_summary,
                preferences,
                boards,
                spare_percent,
                spare_minimum,
                runner,
                allow_checks=allow_checks,
            )

    server.tool(annotations=execution if allow_checks else create_only)(prepare_parts)


def register_part_selection_review_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
    create_only: ToolAnnotations,
    *,
    allow_checks: bool,
) -> None:
    """Register picker evidence and explicit part-selection previews."""

    def prepare_part_picker(
        project_id: str,
        view_id: str,
        native_summary: str | None = None,
        runner: NativeRunner = "auto",
    ) -> PartPickerReport:
        """List reviewed catalog choices from source-bound component evidence.

        Fresh native capture also requires --allow-checks. Saved evidence must be
        a build artifact. Available choices do not establish electrical suitability.
        """
        with service_operation(operation):
            return part_workflow.prepare_part_picker(
                root,
                project_id,
                view_id,
                native_summary,
                runner,
                allow_checks=allow_checks,
            )

    server.tool(annotations=execution if allow_checks else create_only)(prepare_part_picker)

    def preview_part_selection(
        project_id: str,
        view_id: str,
        picker_report: str,
        assignments: Sequence[PartSelectionAssignment],
    ) -> PartSelectionReport:
        """Preview explicit reference/part_id choices offered by a retained picker.

        Read the exact source diff and locked map before applying. This does not
        edit catalog identities, approve substitutions or change native source.
        """
        with service_operation(operation):
            return part_workflow.preview_part_selection(
                root, project_id, view_id, picker_report, assignments
            )

    server.tool(annotations=create_only)(preview_part_selection)

    def preview_model_sync(project_id: str, view_id: str) -> PartSelectionReport:
        """Preview model assignments from saved selections after KiCad's PCB update."""
        with service_operation(operation):
            return part_workflow.preview_model_sync(root, project_id, view_id)

    server.tool(annotations=create_only)(preview_model_sync)


def register_part_selection_apply_tool(
    server: MCPServer[None], root: Path, operation: Lock, edit: ToolAnnotations
) -> None:
    """Register digest-checked application of a reviewed part-selection map."""

    def apply_part_selection(
        project_id: str,
        view_id: str,
        selection_map: str,
        expected_sha256: str,
    ) -> PartSelectionReport:
        """Apply a reviewed locked selection whose exact artifact digest is still current.

        Changes selected board source only; rerun native checks and inspect geometry.
        """
        with service_operation(operation):
            return part_workflow.apply_part_selection(
                root, project_id, view_id, selection_map, expected_sha256
            )

    server.tool(annotations=edit)(apply_part_selection)
