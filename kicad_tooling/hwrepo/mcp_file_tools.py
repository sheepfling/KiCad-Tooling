"""Register MCP tools for retained artifacts and authored project files."""

from __future__ import annotations

from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_files as files
from .file_access_models import McpEditPreview, McpEditResult, McpFileContent
from .mcp_response_models import McpArtifactList
from .mcp_server_guardrails import service_operation


def register_file_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
    edit: ToolAnnotations,
    *,
    allow_edits: bool,
) -> None:
    """Bind bounded artifact/source access and separately gated source edits."""

    def list_artifacts(
        directory: str = "build", offset: int = 0, limit: int = 100
    ) -> McpArtifactList:
        """List a bounded page of retained artifacts in a repository-relative build directory."""
        with service_operation(operation):
            return files.list_artifacts(root, directory, offset, limit)

    server.tool(annotations=read_only)(list_artifacts)

    def read_artifact(path: str, offset: int = 0, limit: int = 20000) -> McpFileContent:
        """Read a bounded text chunk or binary metadata from an ignored build artifact.

        Use repository-relative paths from list_artifacts. Logs, reports, BOM CSVs and
        SVG source are available; this never executes or renders embedded content.
        """
        with service_operation(operation):
            return files.read_artifact(root, path, offset, limit)

    server.tool(annotations=read_only)(read_artifact)

    def read_project_file(
        project_id: str,
        path: str,
        offset: int = 0,
        limit: int = 20000,
    ) -> McpFileContent:
        """Read an authored text file relative to a registered project island for repair."""
        with service_operation(operation):
            return files.read_project_file(root, project_id, path, offset, limit)

    server.tool(annotations=read_only)(read_project_file)

    def preview_project_edit(
        project_id: str,
        path: str,
        expected_sha256: str,
        old_text: str,
        new_text: str,
    ) -> McpEditPreview:
        """Preview one exact reviewed source replacement against the last-read SHA256.

        Close KiCad, read the source, and inspect this diff before applying. This does
        not infer a circuit repair or validate electrical correctness. Match exactly once.
        """
        with service_operation(operation):
            return files.preview_project_edit(
                root,
                project_id,
                path,
                expected_sha256,
                old_text,
                new_text,
            )

    server.tool(annotations=read_only)(preview_project_edit)

    if allow_edits:

        def apply_project_edit(
            project_id: str,
            path: str,
            expected_sha256: str,
            old_text: str,
            new_text: str,
        ) -> McpEditResult:
            """Apply a reviewed preview's exact source replacement; reject stale or ambiguous input.

            Requires the same SHA256 and replacement as the reviewed preview. Close KiCad
            first. Re-diagnose/check afterward, including native checks after CAD changes.
            This is an explicit source edit and does not approve the electrical decision.
            """
            with service_operation(operation):
                return files.apply_project_edit(
                    root,
                    project_id,
                    path,
                    expected_sha256,
                    old_text,
                    new_text,
                )

        server.tool(annotations=edit)(apply_project_edit)
