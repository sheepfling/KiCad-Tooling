"""Optional MCP adapter over the existing, typed repository workflow services."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .contracts import repo_path
from .layout import layout
from .mcp_3d_tools import (
    register_3d_export_tool,
    register_3d_model_review_tools,
    register_model_map_draft_tool,
    register_model_population_apply_tool,
)
from .mcp_cad_tools import register_cad_apply_tools, register_cad_review_tools
from .mcp_design_lint_tools import register_design_lint_tools
from .mcp_doctor_tools import register_doctor_tool
from .mcp_electrical_tools import (
    register_electrical_analysis_tools,
    register_electrical_receipt_tools,
    register_electrical_setup_tool,
)
from .mcp_file_tools import register_file_tools
from .mcp_generation_tools import register_generate_views_tool
from .mcp_import_tools import (
    register_foreign_pcb_conversion_tool,
    register_import_triage_tools,
    register_project_import_tool,
)
from .mcp_parts_tools import (
    register_part_selection_apply_tool,
    register_part_selection_review_tools,
    register_parts_preparation_tool,
    register_purchasing_preference_tool,
)
from .mcp_planning_tools import register_planning_tools
from .mcp_project_inventory import register_project_inventory_tools
from .mcp_project_lifecycle_tools import (
    register_project_recovery_tool,
    register_project_scaffold_tool,
)
from .mcp_release import (
    register_project_export_tool,
    register_release_preparation_tools,
    register_release_tools,
)
from .mcp_supplier_timeline import register_supplier_timeline_tool
from .mcp_supplier_tools import (
    register_supplier_handoff_prepare_tool,
    register_supplier_handoff_submission_tool,
)
from .mcp_surface_tools import register_surface_inspection_tool
from .mcp_thermal_review import register_thermal_review_tool
from .mcp_verification_timeline import register_verification_timeline_tool
from .mcp_verification_tools import (
    register_contract_inspection_tool,
    register_project_verification_tools,
    register_review_overview_tool,
)
from .mcp_visualization_exports import register_visualization_export_tools
from .mcp_workflow_documents import register_workflow_document_tools

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)
CREATE_ONLY = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=False,
)
EDIT = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=False,
)
EXECUTION = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=True,
)


def create_server(
    root: Path,
    *,
    allow_checks: bool = False,
    allow_writes: bool = False,
    import_roots: tuple[Path, ...] = (),
    allow_edits: bool = False,
    allow_exports: bool = False,
    allow_downloads: bool = False,
    allow_supplier_submissions: bool = False,
) -> MCPServer[None]:
    """Bind one server to a trusted checkout; tool calls cannot change its authority."""
    declared_root = root.expanduser().absolute()
    root = declared_root.resolve(strict=True)
    if not root.is_dir() or not repo_path(root, layout(root).discovery).is_file():
        raise ValueError("MCP root must have the configured project discovery catalog")
    scopes = [declared_root, root]
    for path in import_roots:
        declared = path.expanduser().absolute()
        resolved = declared.resolve(strict=True)
        if not resolved.is_dir():
            raise ValueError(f"Import root must be an existing directory: {path}")
        scopes.extend((declared, resolved))
    permitted_sources = tuple(dict.fromkeys(scopes))
    # The SDK runs synchronous tools in worker threads. Serialize operations on this
    # checkout so discovery never observes a partially staged write from this server.
    operation = Lock()
    server: MCPServer[None] = MCPServer(
        "kicad-workflow",
        version="2",
        log_level="WARNING",
        instructions=(
            f"Use only this checkout: {root}. Start with list_projects and doctor. "
            "Use inspect_tool_surfaces to see CLI/MCP coverage and intentional gaps, "
            "and list_design_lint_rules to review heuristic defaults and boundaries. "
            "Inventory input presence and import previews are not design validation. "
            "Read the status and next actions in every report. Passing checks are not "
            "electrical approval or manufacturing authorization. Follow scan/preview/import, "
            "doctor, diagnose_project, read artifacts/source, preview and apply an explicit "
            "reviewed edit, then recheck. Commit reviewed source with normal Git before "
            "export_project or prepare_review. Diagnose BOMs with the matching native report. "
            "Use prepare_parts for quantities and order-review files; it cannot place an order. "
            "Use list_artifacts/read_artifact to inspect receipts; they use repository-relative "
            "paths. Execution, creation, editing and export capabilities are enabled separately "
            "at startup. CAD downloads and supplier submissions require additional host opt-ins. "
            "Supplier submission sends a reviewed BOM externally but never places an order. "
            "Never invent electrical expectations, approvals, or waivers."
        ),
    )

    register_project_inventory_tools(server, root, operation, READ_ONLY)

    register_surface_inspection_tool(server, root, operation, READ_ONLY)
    register_doctor_tool(server, root, operation, READ_ONLY)

    register_workflow_document_tools(server, root, operation, READ_ONLY)

    register_import_triage_tools(
        server,
        root,
        operation,
        READ_ONLY,
        CREATE_ONLY,
        permitted_sources,
    )

    register_project_recovery_tool(server, root, operation, CREATE_ONLY)

    register_file_tools(
        server,
        root,
        operation,
        READ_ONLY,
        EDIT,
        allow_edits=allow_edits,
    )
    register_planning_tools(
        server,
        root,
        operation,
        READ_ONLY,
    )
    register_model_map_draft_tool(
        server,
        root,
        operation,
        CREATE_ONLY,
        allow_exports=allow_exports,
    )

    register_contract_inspection_tool(server, root, operation, READ_ONLY)

    register_design_lint_tools(server, root, operation, READ_ONLY)
    register_3d_model_review_tools(server, root, operation, READ_ONLY, CREATE_ONLY)

    register_release_tools(
        server,
        root,
        operation,
        READ_ONLY,
        CREATE_ONLY,
        allow_exports=allow_exports,
    )

    if allow_checks:
        register_project_verification_tools(server, root, operation, EXECUTION)

    if allow_writes:
        register_project_scaffold_tool(server, root, operation, CREATE_ONLY)

        register_project_import_tool(
            server,
            root,
            operation,
            CREATE_ONLY,
            permitted_sources,
        )

    if allow_edits:
        register_purchasing_preference_tool(server, root, operation, EDIT)
        register_model_population_apply_tool(server, root, operation, EDIT)

    if allow_exports:
        register_parts_preparation_tool(
            server,
            root,
            operation,
            EXECUTION,
            CREATE_ONLY,
            allow_checks=allow_checks,
        )

        register_generate_views_tool(server, root, operation, CREATE_ONLY)

        if allow_checks:
            register_project_export_tool(server, root, operation, EXECUTION)

            register_3d_export_tool(server, root, operation, EXECUTION)
            register_release_preparation_tools(server, root, operation, EXECUTION)

    if allow_edits:
        register_electrical_setup_tool(server, root, operation, EDIT)

    if allow_exports:
        register_review_overview_tool(server, root, operation, CREATE_ONLY)

        register_electrical_receipt_tools(server, root, operation, CREATE_ONLY)

        register_visualization_export_tools(server, root, operation, CREATE_ONLY, permitted_sources)
        register_verification_timeline_tool(server, root, operation, CREATE_ONLY)
        register_thermal_review_tool(server, root, operation, CREATE_ONLY)
        register_supplier_timeline_tool(server, root, operation, CREATE_ONLY)

    if allow_checks:
        register_electrical_analysis_tools(server, root, operation, EXECUTION)

        if allow_exports:
            register_foreign_pcb_conversion_tool(
                server,
                root,
                operation,
                EXECUTION,
                permitted_sources,
            )

    if allow_exports:
        register_part_selection_review_tools(
            server,
            root,
            operation,
            EXECUTION,
            CREATE_ONLY,
            allow_checks=allow_checks,
        )
        register_cad_review_tools(
            server,
            root,
            operation,
            EXECUTION,
            CREATE_ONLY,
            allow_checks=allow_checks,
            allow_downloads=allow_downloads,
        )
        register_supplier_handoff_prepare_tool(server, root, operation, CREATE_ONLY)

    if allow_edits:
        register_part_selection_apply_tool(server, root, operation, EDIT)
        register_cad_apply_tools(
            server,
            root,
            operation,
            EDIT,
            EXECUTION,
            allow_downloads=allow_downloads,
        )

    if allow_supplier_submissions:
        register_supplier_handoff_submission_tool(server, root, operation, EXECUTION)

    return server
