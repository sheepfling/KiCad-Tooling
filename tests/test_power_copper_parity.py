"""CLI and MCP agree on direct and series power copper faults."""

import asyncio
import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ElectricalAnalysisContract,
    ElectricalAnalysisReport,
    ValidationSummary,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)
from kicad_tooling.hwrepo.project_models import ProjectTestContract
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.contract_coach_support import fake_executable
from tests.design_lint_fixtures.power_paths import power_path_map
from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_simulation_support import ISLAND, NA, PROJECT
from tests.test_source_parity import source_bytes

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.pcb_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


async def _run(parity: ElectricalParityHarness) -> None:
    parity.configured()
    config = selected_config(parity.root, PROJECT)
    fixtures = Path(__file__).parent / "fixtures/power-path-copper"
    mapping = power_path_map()
    mapping = mapping.model_copy(
        update={"paths": (mapping.paths[0].model_copy(update={"require_pcb_copper": True}),)}
    )
    direct = PowerConnectivityAnalysis(
        basis="Synthetic direct output",
        rails=(
            PowerConnectivityRailRequirement(
                id="output",
                basis="Output rail",
                net="VLOAD",
                require_pcb_copper=True,
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="bead",
                        basis="Bead output",
                        selection="all",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="bead",
                                reference="FB1",
                                symbol="Device:FerriteBead",
                                footprint="Synthetic:0603",
                                pins=("FB1.2",),
                            ),
                        ),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="controller",
                        basis="Controller input",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="controller",
                                reference="U1",
                                symbol="Synthetic:Controller",
                                footprint="Synthetic:QFN",
                                pins=("U1.3",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
    for root in (parity.root, parity.mcp_root):
        checks_path = root / ISLAND / "tests/contract.json"
        checks = read_model(checks_path, ProjectTestContract)
        write_model(
            checks_path,
            checks.model_copy(update={"design_lint": DesignLintPolicy(power_path_map=mapping)}),
        )
        electrical = root / ISLAND / "tests/electrical.json"
        contract = read_model(electrical, ElectricalAnalysisContract)
        write_model(
            electrical,
            contract.model_copy(
                update={
                    "grounding": NA,
                    "power": NA,
                    "high_frequency": NA,
                    "test_access": NA,
                    "power_connectivity": direct,
                }
            ),
        )
        board = repo_path(root, config.project).with_suffix(".kicad_pcb")
        board.write_bytes((fixtures / "control.kicad_pcb").read_bytes())
        native = root / "build/native/controller"
        netlist = native / "netlist.xml"
        netlist.write_bytes((fixtures / "netlist.xml").read_bytes())
        summary_path = native / "summary.json"
        summary = read_model(summary_path, ValidationSummary)
        current = hash_project_sources(root, config.source_roots)
        write_model(
            summary_path,
            summary.model_copy(
                update={
                    "checks": {
                        **summary.checks,
                        **{
                            key: summary.checks[key].model_copy(update={"source_hashes": current})
                            for key in ("source_scope", "source_unchanged")
                        },
                    },
                    "artifacts_sha256": {
                        **summary.artifacts_sha256,
                        "netlist.xml": digest(netlist),
                    },
                }
            ),
        )
    fake_dir = parity.root.parent / "power-copper-docker"
    fake_dir.mkdir()
    docker = fake_executable(
        fake_dir / "docker",
        "import hashlib, json, os, sys\n"
        "from pathlib import Path\n"
        "args = sys.argv[1:]\n"
        "work = Path(next(a[:-len(':/work:ro')] for a in args if a.endswith(':/work:ro')))\n"
        "out = Path(next(a[:-len(':/output:rw')] for a in args if a.endswith(':/output:rw')))\n"
        "board = work / args[-2].removeprefix('/work/')\n"
        "pins = [('J1.1','VIN','Synthetic:Conn2'),('FB1.1','VIN','Synthetic:0603'),"
        "('FB1.2','VLOAD','Synthetic:0603'),('U1.3','VLOAD','Synthetic:QFN')]\n"
        "pads = []\n"
        "for i,(pin,net,fp) in enumerate(pins):\n"
        "    group = [p[0] for p in pins if p[1] == net]\n"
        "    if i >= 2 and os.environ.get('POWER_OPEN'): group = [pin]\n"
        "    pads.append(dict(pad=pin, net=net, footprint=fp, dnp=False, connected_pads=group, "
        "connected_zones=[], connected_islands=[], connected_vias=[], physical_count=1, positions_nm=[[i,0]]))\n"
        f"data = dict(schema_version='18', kicad_version={config.kicad_version!r}, "
        "board_sha256=hashlib.sha256(board.read_bytes()).hexdigest(), zones_refilled=True, "
        "pads=pads, net_ties=[], zones=[], vias=[], access_probe_observations=[], "
        "access_probe_requests_sha256=None, tracks=[], copper_layers=['F.Cu','B.Cu'], "
        "rule_areas=[], footprint_outlines=[], touch_pad_clearance_observations=[], "
        "touch_pad_clearance_requests_sha256=None, footprints=[dict(reference=p.split('.')[0], "
        "footprint=fp,dnp=False,value='Synthetic',position_nm=[0,0],orientation_microdegrees=0,"
        "side='F.Cu') for p,n,fp in {p.split('.')[0]:(p,n,fp) for p,n,fp in pins}.values()])\n"
        "(out / 'snapshot.json').write_text(json.dumps(data))\n",
    )
    before = source_bytes(parity.root)
    for fault in (False, True):
        view = "power-copper-fault" if fault else "power-copper-control"
        with patch.dict(
            os.environ,
            {
                "PATH": str(docker.parent) + os.pathsep + os.environ.get("PATH", ""),
                "POWER_OPEN": "1" if fault else "",
            },
        ):
            process = await parity.cli(
                "kicad_tooling.electrical",
                "--project",
                PROJECT,
                "--native-summary",
                "build/native/controller/summary.json",
                "--output",
                f"build/electrical/{view}",
            )
            assert process.returncode == int(fault), process.stderr + str(
                [
                    (r.id, r.detail)
                    for r in ElectricalAnalysisReport.model_validate_json(process.stdout).checks
                    if r.status != "PASS"
                ]
            )
            cli = ElectricalAnalysisReport.model_validate_json(process.stdout)
            async with Client(
                create_server(parity.mcp_root, allow_checks=True), mode="legacy"
            ) as client:
                result = await client.call_tool(
                    "analyze_electrical",
                    {
                        "project_id": PROJECT,
                        "view_id": view,
                        "native_summary": "build/native/controller/summary.json",
                    },
                )
            assert not result.is_error, result.content
            mcp = ElectricalAnalysisReport.model_validate_json(
                json.dumps(result.structured_content)
            )
        assert cli.checks == mcp.checks
        checks = {row.id: row.status for row in cli.checks}
        assert checks["power-path-copper/input-to-controller/span/1"] == (
            "FAIL" if fault else "PASS"
        )
        assert checks["power-connectivity-copper/output"] == ("FAIL" if fault else "PASS")
    assert source_bytes(parity.root) == before
    assert source_bytes(parity.mcp_root) == before


def test_power_copper_cli_mcp_parity(parity: ElectricalParityHarness) -> None:
    asyncio.run(_run(parity))
