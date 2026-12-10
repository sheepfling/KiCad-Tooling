"""Actual CLI/protocol parity and authority guards for reviewed parts extensions.

Native evidence and external HTTP replies are synthetic. No supplier submission
or CAD download reaches the network, and none of these fixtures approves hardware.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    PartPickerReport,
    PartSelectionReport,
)
from tests.parts_extensions_test_support import PartsExtensionsSupport

_REVIEW_URL = "https://www.digikey.com/short/abc1234"


class PartsExtensionsTests(PartsExtensionsSupport):
    @pytest.mark.parity_lint
    async def test_picker_selection_and_sync_cli_protocol_parity(self) -> None:
        self.use_picker()
        summary = "build/native/controller/summary.json"
        cli_picker = await self.cli(
            PartPickerReport,
            "--picker",
            "--native-summary",
            summary,
            "--output",
            "build/parts/cli-picker",
        )
        server = create_server(self.root, allow_exports=True, allow_edits=True)
        async with Client(server) as client:
            picker = await self.call(
                client,
                "prepare_part_picker",
                PartPickerReport,
                project_id="controller",
                view_id="mcp-picker",
                native_summary=summary,
            )
            self.assertEqual(picker.status, "READY", picker.issues)
            self.assertEqual(
                self.semantic(cli_picker, cli_picker.receipt_dir),
                self.semantic(picker, picker.receipt_dir),
            )
            assert picker.evidence is not None
            self.assertEqual(picker.evidence.native_status, "FAIL")
            draft = self.picker_fixture.draft(cli_picker)
            before = self.sources()
            cli_preview = await self.cli(
                PartSelectionReport,
                "--selection",
                str(draft),
                "--output",
                "build/parts/cli-selection",
            )
            preview = await self.call(
                client,
                "preview_part_selection",
                PartSelectionReport,
                project_id="controller",
                view_id="mcp-selection",
                picker_report="build/parts/mcp-picker/report.json",
                assignments=[{"reference": "R1", "part_id": "test-r1"}],
            )
            self.assertEqual(preview.status, "PLAN", preview.issues)
            self.assertEqual(
                self.semantic(cli_preview, cli_preview.receipt_dir),
                self.semantic(preview, preview.receipt_dir),
            )
            self.assertEqual(self.sources(), before)
            preferences_edit = next(
                item for item in preview.edits if item.path.endswith("purchasing.json")
            )
            self.assertIsNone(preferences_edit.before)
            assert cli_preview.locked_map is not None and preview.locked_map is not None
            cli_applied = await self.cli(
                PartSelectionReport,
                "--selection",
                cli_preview.locked_map,
                "--apply",
                "--output",
                "build/parts/cli-apply",
            )
            cli_sources = self.sources()
            self.restore_sources(before)
            applied = await self.call(
                client,
                "apply_part_selection",
                PartSelectionReport,
                project_id="controller",
                view_id="mcp-apply",
                selection_map=Path(preview.locked_map).relative_to(self.root).as_posix(),
                expected_sha256=digest(Path(preview.locked_map)),
            )
            self.assertEqual(applied.status, "APPLIED", applied.issues)
            self.assertEqual(
                self.semantic(cli_applied, cli_applied.receipt_dir),
                self.semantic(applied, applied.receipt_dir),
            )
            self.assertEqual(self.sources(), cli_sources)
            cli_sync = await self.cli(
                PartSelectionReport, "--sync-models", "--output", "build/parts/cli-sync"
            )
            sync = await self.call(
                client,
                "preview_model_sync",
                PartSelectionReport,
                project_id="controller",
                view_id="mcp-sync",
            )
            self.assertEqual(
                self.semantic(cli_sync, cli_sync.receipt_dir), self.semantic(sync, sync.receipt_dir)
            )

    async def test_picker_and_edit_capabilities_and_stale_evidence(self) -> None:
        self.use_picker()
        async with Client(create_server(self.root)) as client:
            names = {tool.name for tool in (await client.list_tools()).tools}
            self.assertFalse(
                {"prepare_part_picker", "apply_part_selection", "submit_supplier_handoff"} & names
            )
        async with Client(create_server(self.root, allow_exports=True)) as client:
            with patch("kicad_tooling.hwrepo.contract_coach.capture") as capture:
                refused = await client.call_tool(
                    "prepare_part_picker", {"project_id": "controller", "view_id": "no-native"}
                )
            self.assertTrue(refused.is_error)
            capture.assert_not_called()
            self.picker_fixture.schematic.write_bytes(
                self.picker_fixture.schematic.read_bytes() + b"\n"
            )
            cli = await self.cli(
                PartPickerReport,
                "--picker",
                "--native-summary",
                "build/native/controller/summary.json",
                "--output",
                "build/parts/cli-stale",
                expected_exit=1,
            )
            stale = await self.call(
                client,
                "prepare_part_picker",
                PartPickerReport,
                project_id="controller",
                view_id="mcp-stale",
                native_summary="build/native/controller/summary.json",
            )
            self.assertEqual(stale.status, "BLOCKED")
            self.assertEqual(
                self.semantic(cli, cli.receipt_dir), self.semantic(stale, stale.receipt_dir)
            )
            escaped = await client.call_tool(
                "prepare_part_picker",
                {
                    "project_id": "controller",
                    "view_id": "escape",
                    "native_summary": str(self.root / "build/native/controller/summary.json"),
                },
            )
            self.assertTrue(escaped.is_error)
