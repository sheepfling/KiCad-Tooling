"""CLI/MCP parity for the source-bound product visualization service."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.product_visual_models import ProductVisualReport
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity

pytestmark = [pytest.mark.template_checkout, pytest.mark.parity_lint]
PRODUCT = "status-indicator-system"
UNO = "arduino-uno-status-led"


class _ProductVisualParity(McpParityHarness):
    async def _case_test_cli_mcp_product_visual_parity(self) -> None:
        receipt = self.root / "build/electrical/harness-parity"
        receipt.mkdir(parents=True)
        requirements = receipt / "requirements.json"
        write_model(
            requirements,
            ElectricalAnalysisContract(
                project_id=UNO,
                ngspice_version="47",
                grounding=AnalysisNotApplicable(
                    mode="not_applicable",
                    reason="Synthetic parity receipt does not evaluate grounding.",
                ),
                power=AnalysisPending(reason="Synthetic parity receipt is unreviewed."),
                high_frequency=AnalysisPending(reason="Synthetic parity receipt is unreviewed."),
            ),
        )
        write_model(
            receipt / "electrical.json",
            ElectricalAnalysisReport(
                project_id=UNO,
                status="NOT_CONFIGURED",
                run_directory=str(receipt),
                artifacts_sha256={"requirements.json": digest(requirements)},
                checks=(),
            ),
        )
        cli = await self.cli(
            "kicad_tooling.product_visual",
            ProductVisualReport,
            "--product",
            PRODUCT,
            "--variant",
            "STANDARD",
            "--electrical-receipt",
            f"{UNO}=build/electrical/harness-parity",
            "--output",
            "build/product-visual/cli",
        )
        arguments = {
            "product_id": PRODUCT,
            "variant_id": "STANDARD",
            "view_id": "mcp",
            "electrical_receipts": {UNO: "build/electrical/harness-parity"},
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue((await client.call_tool("export_product_visual", arguments)).is_error)
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(client, "export_product_visual", ProductVisualReport, arguments)
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_text(),
            (Path(mcp.output_directory) / "index.html").read_text(),
        )
        self.assertEqual(cli.observation_status, "REVIEW")
        self.assertFalse(cli.observed_board_endpoints)
        self.assertEqual(
            next(item for item in cli.harness_board_evidence if item.project_id == UNO).status,
            "UNKNOWN",
        )


@pytest.mark.parity_lint
def test_cli_mcp_product_visual_parity() -> None:
    run_mcp_parity(_ProductVisualParity, "_case_test_cli_mcp_product_visual_parity")
