"""Exercise MCP workflow policy with real fixtures and explicitly synthetic native evidence."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo import mcp_workflow as workflow
from kicad_tooling.hwrepo.models import (
    DEFAULT_THREE_D_VIEWS,
)
from tests import test_visualize
from tests.mcp_workflow_support import McpWorkflowFixture

pytestmark = pytest.mark.slow


class McpVisualizationWorkflowTests(McpWorkflowFixture):
    def test_3d_export_rejects_linked_output_before_native_dispatch(self) -> None:
        external = self.root.parent / "external-3d"
        external.mkdir()
        (self.root / "build").mkdir()
        try:
            (self.root / "build/3d").symlink_to(external, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable")
        with (
            patch("kicad_tooling.hwrepo.three_d.generate") as generate,
            self.assertRaisesRegex(ValueError, "Linked"),
        ):
            workflow.export_3d(self.root, "arduino-uno-status-led", "escaped")
        generate.assert_not_called()
        self.assertEqual(list(external.iterdir()), [])

    def test_3d_export_source_mutation_keeps_failure_and_receipt(self) -> None:
        board = self.root / test_visualize.BOARD
        original = board.read_bytes()
        payloads = {f"{name}.png": test_visualize.PNG for name in DEFAULT_THREE_D_VIEWS}
        payloads.update({"board.step": test_visualize.STEP, "board.glb": test_visualize.GLB})

        def native(_root, output, _config, _selected, _cli, args, timeout=300):
            if args == ("version",):
                return test_visualize.evidence(args, stdout="10.0.5\n")
            filename = Path(args[args.index("-o") + 1]).name
            (output / filename).write_bytes(payloads[filename])
            if filename == "top.png":
                board.write_bytes(original + b"\n")
            return test_visualize.evidence(args)

        with (
            patch(
                "kicad_tooling.hwrepo.three_d.doctor", return_value=test_visualize.passing_doctor()
            ),
            patch("kicad_tooling.hwrepo.three_d._run_kicad", side_effect=native),
        ):
            report = workflow.export_3d(self.root, test_visualize.PROJECT, "stale-source", "local")
        self.assertEqual(report.status, "FAIL")
        self.assertIn("source changed", report.error)
        self.assertFalse(report.build_authorized)
        self.assertTrue((Path(report.run_directory) / "visualization.json").is_file())

    def test_generate_product_views_include_bom_and_refuse_reuse(self) -> None:
        result = workflow.generate_views(
            self.root,
            "product-review",
            product_ids=("status-indicator-system",),
        )
        self.assertEqual(result.status, "PASS")
        self.assertFalse(result.build_authorized)
        self.assertEqual(result.directory, "build/views/product-review")
        self.assertTrue(any("bom" in name.lower() for name in result.files), result.files)
        self.assertTrue(all((self.root / name).is_file() for name in result.files))
        with self.assertRaisesRegex(ValueError, "already exists"):
            workflow.generate_views(self.root, "product-review")
