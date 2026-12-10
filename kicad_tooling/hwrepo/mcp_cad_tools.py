"""Register exact-source CAD review, download, and import capabilities."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_new_workflows as cad_workflow
from . import mcp_parts_extensions as part_workflow
from .auto_cad_models import AutoCadReport
from .cad_source_models import CadImportReport, CadSourcingReview, CadStepReport
from .mcp_server_guardrails import service_operation


def register_cad_review_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
    create_only: ToolAnnotations,
    *,
    allow_checks: bool,
    allow_downloads: bool,
) -> None:
    """Register CAD previews and exact-source reviews under existing host gates."""

    def preview_auto_cad(project_id: str, view_id: str) -> AutoCadReport:
        """Preview paired footprint/model imports and retain exact source changes.

        Official CAD downloads need host --allow-downloads. Without it,
        repository, installed or validated cached assets can be used. Physical fit still needs review.
        """
        with service_operation(operation):
            return part_workflow.preview_auto_cad(
                root, project_id, view_id, allow_downloads=allow_downloads
            )

    server.tool(annotations=execution if allow_downloads else create_only)(preview_auto_cad)

    def source_cad(
        project_id: str,
        view_id: str,
        supplier_id: str,
        expected_mpn: str | None = None,
        refresh: bool = False,
    ) -> CadSourcingReview:
        """Check an exact LCSC identity, freeze CAD and preview project import.

        Without --allow-downloads, only an intact verified cache may be used.
        A provider response or internal pin match is not a part approval.
        """
        with service_operation(operation):
            return cad_workflow.source_cad(
                root,
                project_id,
                view_id,
                supplier_id,
                expected_mpn,
                refresh,
                allow_downloads=allow_downloads,
            )

    server.tool(annotations=execution if allow_downloads else create_only)(source_cad)

    def preview_cad_import(project_id: str, view_id: str, source_report: str) -> CadImportReport:
        """Preview source changes from a saved exact-part CAD cache receipt."""
        with service_operation(operation):
            return cad_workflow.preview_cad_import(root, project_id, view_id, source_report)

    server.tool(annotations=create_only)(preview_cad_import)

    if allow_checks:

        def check_step_alignment(
            project_id: str,
            view_id: str,
            supplier_id: str,
            expected_mpn: str | None = None,
            refresh: bool = False,
            source_report: str | None = None,
        ) -> CadStepReport:
            """Render paired WRL/STEP views with pinned KiCad for visual review.

            A saved source_report reuses an exact frozen part. Network fetches
            require host --allow-downloads. REVIEW requires human inspection;
            STEP is not installed and physical fit is not approved.
            """
            with service_operation(operation):
                return cad_workflow.check_step_alignment(
                    root,
                    project_id,
                    view_id,
                    supplier_id,
                    expected_mpn,
                    refresh,
                    source_report,
                    allow_downloads=allow_downloads,
                )

        server.tool(annotations=execution)(check_step_alignment)


def register_cad_apply_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    edit: ToolAnnotations,
    execution: ToolAnnotations,
    *,
    allow_downloads: bool,
) -> None:
    """Register reviewed CAD plan application with current digest checks."""

    def apply_auto_cad(
        project_id: str,
        view_id: str,
        plan: str,
        expected_sha256: str,
    ) -> AutoCadReport:
        """Apply exactly a retained CAD plan with current source and plan hashes.

        A missing official asset can be downloaded only with host --allow-downloads.
        Source edits remain reviewable and require subsequent native/geometry checks.
        """
        with service_operation(operation):
            return part_workflow.apply_auto_cad(
                root,
                project_id,
                view_id,
                plan,
                expected_sha256,
                allow_downloads=allow_downloads,
            )

    server.tool(annotations=execution if allow_downloads else edit)(apply_auto_cad)

    def apply_cad_import(
        project_id: str,
        view_id: str,
        plan: str,
        expected_sha256: str,
    ) -> CadImportReport:
        """Import project-local CAD from the exact reviewed plan bytes.

        Current source, cached assets and planned edits are rechecked before
        applying. Placed components are not altered or electrically approved.
        """
        with service_operation(operation):
            return cad_workflow.apply_cad_import(root, project_id, view_id, plan, expected_sha256)

    server.tool(annotations=edit)(apply_cad_import)
