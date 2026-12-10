"""Register MCP tools for source-scoped project import, triage and conversion."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import import_inventory, import_review, importing
from . import mcp_conversion as conversion
from . import mcp_workflow as workflow
from .contracts import repo_path
from .diagnostics_models import DiagnosticReport
from .doctor import NativeRunner
from .foreign_pcb_models import ForeignFormat, ForeignPcbReport
from .mcp_server_guardrails import import_path, service_operation
from .project_models import ImportInventoryReport, ProjectImportReport


def register_import_triage_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
    create_only: ToolAnnotations,
    permitted_sources: tuple[Path, ...],
) -> None:
    """Bind read-only import preview and scan plus receipt-producing diagnosis."""

    def preview_import(source: str, project_id: str, toolchain_id: str) -> ProjectImportReport:
        """Preview one .kicad_pro import without writing. Relative sources use the checkout.

        Sources must be inside the checkout or an enabled import root. The importer
        inventories the source directory's siblings too. Review hashes and exclusions;
        a PASS preview does not validate the electrical design.
        """
        with service_operation(operation):
            path = import_path(root, source, permitted_sources)
            return importing.import_project(root, path, project_id, toolchain_id, dry_run=True)

    server.tool(annotations=read_only)(preview_import)

    def scan_imports(source_directory: str, toolchain_id: str) -> ImportInventoryReport:
        """Triage a permitted source directory into individual import previews; no files copied."""
        with service_operation(operation):
            path = import_path(root, source_directory, permitted_sources, directory=True)
            # The directory scanner must not resolve linked candidates before authorization.
            for candidate in path.rglob("*.kicad_pro"):
                repo_path(path, candidate.relative_to(path).as_posix())
            return import_inventory.scan_imports(root, path, toolchain_id)

    server.tool(annotations=read_only)(scan_imports)

    def diagnose_import(source: str, project_id: str, toolchain_id: str) -> DiagnosticReport:
        """Triage one import into blockers, exclusions and repair guidance; save an ignored receipt."""
        with service_operation(operation):
            path = import_path(root, source, permitted_sources)
            return workflow.diagnose_import(root, path, project_id, toolchain_id)

    server.tool(annotations=create_only)(diagnose_import)


def register_project_import_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    create_only: ToolAnnotations,
    permitted_sources: tuple[Path, ...],
) -> None:
    """Bind project import after the host enables project writes."""

    def import_project(
        source: str,
        project_id: str,
        toolchain_id: str,
        review_receipt: str | None = None,
    ) -> ProjectImportReport:
        """Copy a previously reviewed import into a new project; preserve original source.

        Call preview_import first and review every exclusion. Source directory scope
        matches preview_import. This does not author electrical test expectations.
        """
        with service_operation(operation):
            path = import_path(root, source, permitted_sources)
            if review_receipt is not None:
                return import_review.apply_reviewed_import(
                    root, path, project_id, toolchain_id, Path(review_receipt)
                )
            return importing.import_project(root, path, project_id, toolchain_id)

    server.tool(annotations=create_only)(import_project)


def register_foreign_pcb_conversion_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
    permitted_sources: tuple[Path, ...],
) -> None:
    """Bind foreign-board conversion to the checkout's authorized source roots."""

    def convert_pcb(
        source: str,
        project_id: str,
        toolchain_id: str,
        input_format: ForeignFormat = "auto",
        runner: NativeRunner = "auto",
    ) -> ForeignPcbReport:
        """Stage foreign PCB conversion with hashes, native findings and import preview.

        Source must be inside this checkout or a configured import root. Review
        converted geometry and warnings before the separate project import.
        Conversion does not modify the original or register a design.
        """
        with service_operation(operation):
            return conversion.convert_pcb(
                root,
                source,
                project_id,
                toolchain_id,
                input_format,
                runner,
                import_roots=permitted_sources,
            )

    server.tool(annotations=execution)(convert_pcb)
