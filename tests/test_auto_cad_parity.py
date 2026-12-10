"""CLI/MCP parity for synthetic paired footprint and model imports."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo import mcp_parts_extensions
from kicad_tooling.hwrepo.auto_cad_models import AutoCadPlan, AutoCadReport
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from tests.parts_extensions_test_support import PartsExtensionsSupport
from tests.test_cad_assets import FOOTPRINT, TRANSFORM, board

_REVIEW_URL = "https://www.digikey.com/short/abc1234"


class AutoCadParityTests(PartsExtensionsSupport):
    @pytest.mark.parity_lint
    async def test_auto_cad_cli_protocol_parity(self) -> None:
        member = self.base / "installed/footprints/Paired.pretty/TwoPin.kicad_mod"
        member.parent.mkdir(parents=True)
        member.write_text(FOOTPRINT, encoding="utf-8")
        model = self.base / "installed/3dmodels/Paired.3dshapes/TwoPin.step"
        model.parent.mkdir(parents=True)
        model.write_bytes(b"ISO-10303-21;\nSYNTHETIC ONLY\nEND-ISO-10303-21;\n")
        pcb = self.root / "examples/projects/controller/kicad/controller.kicad_pcb"
        pcb.write_text(board(90, True), encoding="utf-8")
        before = self.sources()
        with patch.dict(
            os.environ,
            {
                "KICAD10_FOOTPRINT_DIR": str(member.parent.parent),
                "KICAD10_3DMODEL_DIR": str(model.parent.parent),
            },
        ):
            cli_preview = await self.cli(
                AutoCadReport, "--auto-models", "--output", "build/parts/cli-cad"
            )
            async with Client(
                create_server(self.root, allow_exports=True, allow_edits=True)
            ) as client:
                preview = await self.call(
                    client,
                    "preview_auto_cad",
                    AutoCadReport,
                    project_id="controller",
                    view_id="mcp-cad",
                )
                self.assertEqual(preview.status, "PLAN", preview.issues)
                self.assertEqual(
                    self.semantic(cli_preview, cli_preview.receipt_directory),
                    self.semantic(preview, preview.receipt_directory),
                )
                self.assertEqual(self.sources(), before)
                assert cli_preview.plan_path is not None and preview.plan_path is not None
                cli_applied = await self.cli(
                    AutoCadReport,
                    "--cad-plan",
                    cli_preview.plan_path,
                    "--apply",
                    "--output",
                    "build/parts/cli-cad-apply",
                )
                expected = self.sources()
                self.restore_sources(before)
                reviewed_path = Path(preview.plan_path)
                reviewed_sha = digest(reviewed_path)
                invalid_map = read_model(reviewed_path, AutoCadPlan).model_copy(
                    update={"after_hashes": {"README.md": "0" * 64}}
                )
                original_output = mcp_parts_extensions._output

                def replace_after_hash(root, view_id):
                    write_model(reviewed_path, invalid_map)
                    return original_output(root, view_id)

                with patch(
                    "kicad_tooling.hwrepo.mcp_parts_extensions._output",
                    side_effect=replace_after_hash,
                ):
                    applied = await self.call(
                        client,
                        "apply_auto_cad",
                        AutoCadReport,
                        project_id="controller",
                        view_id="mcp-cad-apply",
                        plan=reviewed_path.relative_to(self.root).as_posix(),
                        expected_sha256=reviewed_sha,
                    )
                self.assertEqual(applied.status, "APPLIED", applied.issues)
                self.assertEqual(
                    self.semantic(cli_applied, cli_applied.receipt_directory),
                    self.semantic(applied, applied.receipt_directory),
                )
                self.assertEqual(self.sources(), expected)
                self.assertIn(TRANSFORM, pcb.read_text())
                stale = await client.call_tool(
                    "apply_auto_cad",
                    {
                        "project_id": "controller",
                        "view_id": "bad-digest",
                        "plan": Path(preview.plan_path).relative_to(self.root).as_posix(),
                        "expected_sha256": "0" * 64,
                    },
                )
                self.assertTrue(stale.is_error)
