"""Names and project-relative paths for MCP workflow guide resources."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from threading import Lock
from types import MappingProxyType
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError
from mcp.types import ToolAnnotations

from .contracts import repo_path
from .layout import workflow_guide

DocumentName = Literal[
    "start-here",
    "first-board",
    "diagnostics",
    "import-workflow",
    "contributor-guide",
    "checks-and-ci",
    "mcp",
    "bom-policy",
    "release-readiness",
    "release-storage",
    "project-kinds",
    "libraries",
    "authority-model",
    "assurance-profiles",
    "three-d-workflow",
    "parts-to-order",
    "tool-surfaces",
    "electrical-analysis",
    "cad-sourcing",
]
DOCUMENTS: Mapping[DocumentName, str] = MappingProxyType(
    {
        "start-here": "docs/workflow/START_HERE.md",
        "first-board": "docs/workflow/FIRST_BOARD.md",
        "diagnostics": "docs/workflow/DIAGNOSTICS.md",
        "import-workflow": "docs/workflow/IMPORT_WORKFLOW.md",
        "contributor-guide": "docs/workflow/CONTRIBUTOR_GUIDE.md",
        "checks-and-ci": "docs/workflow/CHECKS_AND_CI.md",
        "mcp": "docs/workflow/MCP.md",
        "bom-policy": "docs/workflow/BOM_POLICY.md",
        "release-readiness": "docs/workflow/RELEASE_READINESS.md",
        "release-storage": "docs/workflow/RELEASE_STORAGE.md",
        "project-kinds": "docs/workflow/PROJECT_KINDS.md",
        "libraries": "docs/workflow/LIBRARIES.md",
        "authority-model": "docs/workflow/AUTHORITY_MODEL.md",
        "assurance-profiles": "docs/workflow/ASSURANCE_PROFILES.md",
        "three-d-workflow": "docs/workflow/THREE_D_WORKFLOW.md",
        "parts-to-order": "docs/workflow/PARTS_TO_ORDER.md",
        "tool-surfaces": "docs/workflow/TOOL_SURFACES.md",
        "electrical-analysis": "docs/workflow/ELECTRICAL_ANALYSIS.md",
        "cad-sourcing": "docs/workflow/CAD_SOURCING.md",
    }
)


def register_workflow_document_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
) -> None:
    """Register named guide reads and resources against this checkout."""

    def document(name: DocumentName) -> str:
        with operation:
            try:
                return repo_path(root, workflow_guide(root, DOCUMENTS[name])).read_text(
                    encoding="utf-8"
                )
            except (OSError, ValueError) as exc:
                raise ResourceError(str(exc)) from exc

    def read_document(name: DocumentName) -> str:
        """Read a named workflow guide from this checkout, including connection instructions."""
        return document(name)

    server.tool(annotations=read_only)(read_document)

    def resource_reader(name: DocumentName) -> Callable[[], str]:
        def read() -> str:
            return document(name)

        return read

    for name in DOCUMENTS:
        server.resource(
            f"kicad://docs/{name}",
            name=name,
            mime_type="text/markdown",
            description=f"Repository workflow guide: {name}",
        )(resource_reader(name))
