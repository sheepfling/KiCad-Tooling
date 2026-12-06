"""Shared CLI/MCP setup for connector power-pin coverage parity fixtures."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import ConnectorInventoryReview, ProjectManifest


def install_connector_inventory_review(root: Path) -> None:
    """Author a complete synthetic connector-inventory review in the fixture project."""
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic review checked the complete connector inventory"
                )
            }
        ),
    )


def inspect_design_lint_mcp(root: Path, native: Path) -> DesignLintReport:
    """Run the same source-bound lint through the MCP surface and return its typed report."""

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    return asyncio.run(inspect())
