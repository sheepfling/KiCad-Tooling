"""Digest-pinned native receipt acceptance for product harness endpoint review."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport, ElectricalCheck
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.pcb_connectivity_snapshot_io import write_pcb_connectivity_snapshot
from kicad_tooling.hwrepo.pcb_return_path_capture import capture_native_pcb_connectivity_result
from kicad_tooling.hwrepo.product_visual_models import ProductVisualReport
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from kicad_tooling.hwrepo.source_state_models import SourceState
from tests.mcp_parity_support import McpParityHarness
from tests.pcb_native_fixture_support import copy_reference_checkout

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.native_kicad,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_PRODUCT_VISUAL_NATIVE_ACCEPTANCE") != "1",
        reason="native product visual acceptance runs in the digest-pinned KiCad lane",
    ),
]

PRODUCT = "status-indicator-system"
VARIANT = "STANDARD"
BOARD_PROJECTS = ("arduino-uno-status-led", "raspberry-pi-status-led")


def _native_receipt(root: Path, project_id: str) -> Path:
    config = selected_config(root, project_id)
    assert config.kicad_version == "10.0.5"
    receipt = root / "build/electrical/product-visual-native" / project_id
    receipt.mkdir(parents=True)
    contract = ElectricalAnalysisContract(
        project_id=project_id,
        ngspice_version="NOT_RUN",
        grounding=AnalysisNotApplicable(
            mode="not_applicable",
            reason="This native fixture checks product terminal to PCB pad mapping only.",
        ),
        power=AnalysisPending(reason="Electrical acceptance is outside this endpoint fixture."),
        high_frequency=AnalysisPending(
            reason="Simulation acceptance is outside this endpoint fixture."
        ),
    )
    requirements_path = receipt / "requirements.json"
    write_model(requirements_path, contract)

    capture = capture_native_pcb_connectivity_result(root, config, receipt / "pcb-connectivity")
    assert capture.command.returncode == 0, capture.command.stderr
    assert capture.snapshot is not None
    assert capture.snapshot.kicad_version == config.kicad_version
    write_pcb_connectivity_snapshot(receipt / "pcb-connectivity/snapshot.json", capture.snapshot)

    source_hashes = hash_project_sources(root, config.source_roots)
    artifact_paths = (
        "requirements.json",
        "pcb-connectivity/native_pcb_probe.py",
        "pcb-connectivity/native.command.json",
        "pcb-connectivity/snapshot.json",
    )
    report = ElectricalAnalysisReport(
        project_id=project_id,
        source=SourceState(files_sha256=source_hashes),
        status="NOT_CONFIGURED",
        run_directory=str(receipt),
        input_sha256=source_hashes,
        artifacts_sha256={name: digest(receipt / name) for name in artifact_paths},
        commands={"pcb-connectivity": capture.command},
        checks=(
            ElectricalCheck(
                id="configuration",
                status="NOT_CONFIGURED",
                detail="Native pad observation only; no electrical contract was evaluated.",
            ),
        ),
    )
    write_model(receipt / "electrical.json", report)
    return receipt


def test_native_harness_receipts_are_accepted_by_cli_and_mcp(tmp_path: Path) -> None:
    root = copy_reference_checkout(tmp_path / "repository")
    receipts = {project_id: _native_receipt(root, project_id) for project_id in BOARD_PROJECTS}
    relative_receipts = {
        project_id: receipt.relative_to(root).as_posix() for project_id, receipt in receipts.items()
    }

    async def assert_surfaces_match() -> None:
        parity = McpParityHarness()
        parity.base = tmp_path
        parity.root = root
        cli = await parity.cli(
            "kicad_tooling.product_visual",
            ProductVisualReport,
            "--product",
            PRODUCT,
            "--variant",
            VARIANT,
            "--electrical-receipt",
            f"{BOARD_PROJECTS[0]}={relative_receipts[BOARD_PROJECTS[0]]}",
            "--electrical-receipt",
            f"{BOARD_PROJECTS[1]}={relative_receipts[BOARD_PROJECTS[1]]}",
            "--output",
            "build/product-visual/native-cli",
        )
        arguments = {
            "product_id": PRODUCT,
            "variant_id": VARIANT,
            "view_id": "native-mcp",
            "electrical_receipts": relative_receipts,
        }
        async with Client(create_server(root, allow_exports=True), mode="legacy") as client:
            mcp = await parity.call(client, "export_product_visual", ProductVisualReport, arguments)

        parity.receipt_equal(cli, mcp, "output_directory")
        assert cli.status == mcp.status == "CURRENT"
        assert cli.observation_status == mcp.observation_status == "CURRENT"
        assert not cli.observed_wiring and not cli.build_authorized
        board_evidence = {item.project_id: item for item in cli.harness_board_evidence}
        assert {board_evidence[project_id].analysis_status for project_id in BOARD_PROJECTS} == {
            "NOT_CONFIGURED"
        }
        assert all(board_evidence[project_id].status == "CURRENT" for project_id in BOARD_PROJECTS)
        endpoints = {item.terminal_id: item for item in cli.harness_endpoint_observations}
        assert (endpoints["T-UNO-SIGNAL"].status, endpoints["T-UNO-SIGNAL"].pad_reference) == (
            "OBSERVED",
            "J1.1",
        )
        assert endpoints["T-UNO-SIGNAL"].net == "/D13_STATUS"
        assert (endpoints["T-UNO-RETURN"].status, endpoints["T-UNO-RETURN"].pad_reference) == (
            "OBSERVED",
            "J1.2",
        )
        assert endpoints["T-UNO-RETURN"].net == "/GND"
        assert endpoints["T-CABLE-1"].status == endpoints["T-CABLE-2"].status == "EXTERNAL"
        cli_html = Path(cli.output_directory) / "index.html"
        mcp_html = Path(mcp.output_directory) / "index.html"
        assert cli_html.read_bytes() == mcp_html.read_bytes()
        assert "product-level continuity" in cli_html.read_text(encoding="utf-8").casefold()

    asyncio.run(assert_surfaces_match())
