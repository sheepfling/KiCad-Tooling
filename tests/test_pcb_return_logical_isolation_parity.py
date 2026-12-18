"""CLI and MCP report logical return isolation independently of copper."""

import asyncio
import json
import os
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ElectricalAnalysisContract,
    ElectricalAnalysisReport,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from tests.contract_coach_support import fake_executable
from tests.electrical_parity_support import (  # noqa: F401  # pyright: ignore[reportUnusedImport]
    ElectricalParityHarness,
    parity_harness,  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_simulation_support import ISLAND, PROJECT

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_logical_return_isolation_cli_mcp(parity: ElectricalParityHarness) -> None:
    parity.configured()
    config = selected_config(parity.root, PROJECT)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic separate return domains",
        domains=tuple(
            PcbReturnDomainRequirement(
                id=id_,
                basis="Synthetic domain",
                topology="direct",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=pin, net="RETURN", footprint="Synthetic:TestPad"
                    )
                    for pin in pins
                ),
            )
            for id_, pins in (("a", ("J1.1", "J2.1")), ("b", ("J3.1", "J4.1")))
        ),
    )
    for root in (parity.root, parity.mcp_root):
        path = root / ISLAND / "tests/electrical.json"
        write_model(
            path,
            read_model(path, ElectricalAnalysisContract).model_copy(
                update={"pcb_return_paths": requirement}
            ),
        )
        board = repo_path(root, config.project).with_suffix(".kicad_pcb")
        board.write_text("(kicad_pcb (version 20250114))", encoding="utf-8")
    (parity.root.parent / "return-docker").mkdir()
    fake = fake_executable(
        parity.root.parent / "return-docker" / "docker",
        "import hashlib, json, sys\n"
        "from pathlib import Path\n"
        "args = sys.argv[1:]\n"
        "work = Path(next(a[:-len(':/work:ro')] for a in args if a.endswith(':/work:ro')))\n"
        "out = Path(next(a[:-len(':/output:rw')] for a in args if a.endswith(':/output:rw')))\n"
        "board = work / args[-2].removeprefix('/work/')\n"
        "pads = []\n"
        "for group in (('J1.1','J2.1'), ('J3.1','J4.1')):\n"
        "    for pin in group:\n"
        "        pads.append(dict(pad=pin, net='RETURN', footprint='Synthetic:TestPad', dnp=False, "
        "connected_pads=group, connected_zones=[], connected_islands=[], connected_vias=[], physical_count=1, positions_nm=[[0,0]]))\n"
        "data = dict(schema_version='3', board_sha256=hashlib.sha256(board.read_bytes()).hexdigest(), "
        f"kicad_version={config.kicad_version!r}, zones_refilled=True, pads=pads, net_ties=[], zones=[], vias=[])\n"
        "(out / args[-1].removeprefix('/output/')).write_text(json.dumps(data))\n",
    )

    async def compare() -> None:
        with patch.dict(os.environ, {"PATH": str(fake.parent) + os.pathsep + os.environ["PATH"]}):
            process = await parity.cli(
                "kicad_tooling.electrical",
                "--project",
                PROJECT,
                "--output",
                "build/electrical/logical-isolation",
            )
            assert process.returncode == 1, process.stderr + process.stdout
            cli = ElectricalAnalysisReport.model_validate_json(process.stdout)
            async with Client(
                create_server(parity.mcp_root, allow_checks=True), mode="legacy"
            ) as client:
                result = await client.call_tool(
                    "analyze_electrical", {"project_id": PROJECT, "view_id": "logical-isolation"}
                )
            assert not result.is_error, result.content
            mcp = ElectricalAnalysisReport.model_validate_json(
                json.dumps(result.structured_content)
            )
        assert cli.checks == mcp.checks
        checks = {check.id: check.status for check in cli.checks}
        assert checks["pcb-return-paths/isolation/a/b"] == "PASS"
        assert checks["pcb-return-paths/logical-isolation/a/b"] == "FAIL"

    asyncio.run(compare())
