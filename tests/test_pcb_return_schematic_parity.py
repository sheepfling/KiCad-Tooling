"""Exercise mapped return evidence through both electrical interfaces."""

import asyncio
import os
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from tests.contract_coach_support import fake_executable
from tests.electrical_parity_support import (  # noqa: F401  # pyright: ignore[reportUnusedImport]
    ElectricalParityHarness,
    parity_harness,  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_simulation_support import PROJECT

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_mapped_return_schematic_cli_mcp(parity: ElectricalParityHarness) -> None:
    parity.configured()
    config = selected_config(parity.root, PROJECT)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic pinout",
                topology="direct",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=f"J{n}.1",
                        schematic_pin=f"J{n}.2",
                        net="RETURN",
                        footprint="Synthetic:Port",
                        schematic_identity=PcbReturnSchematicIdentity(
                            symbol=f"Synthetic:Port{n}",
                            part_id="PORT-A",
                            basis="Synthetic pinout",
                            pin_function="RETURN",
                            pin_electrical_type="passive",
                        ),
                    )
                    for n in (1, 2)
                ),
            ),
        ),
    )
    directory = parity.root.parent / "mapped-return-docker"
    directory.mkdir()
    fake = fake_executable(
        directory / "docker",
        "import hashlib, json, sys\n"
        "from pathlib import Path\n"
        "args = sys.argv[1:]\n"
        "work = Path(next(a[:-len(':/work:ro')] for a in args if a.endswith(':/work:ro')))\n"
        "out = Path(next(a[:-len(':/output:rw')] for a in args if a.endswith(':/output:rw')))\n"
        "board = work / args[-2].removeprefix('/work/')\n"
        "pads = [dict(pad=f'J{n}.1', net='RETURN', footprint='Synthetic:Port', dnp=False, "
        "connected_pads=['J1.1','J2.1'], connected_zones=[], connected_islands=[], "
        "connected_vias=[], physical_count=1, positions_nm=[[n,0]]) for n in (1,2)]\n"
        f"data = dict(schema_version='3', board_sha256=hashlib.sha256(board.read_bytes()).hexdigest(), "
        f"kicad_version={config.kicad_version!r}, zones_refilled=True, pads=pads, net_ties=[], zones=[], vias=[])\n"
        "(out / args[-1].removeprefix('/output/')).write_text(json.dumps(data))\n",
    )
    for fault in ("control", "identity", "net"):
        observed = NetlistContract(
            components={
                f"J{n}": ComponentContract(
                    value="Port",
                    footprint="Synthetic:Port",
                    part_id="PORT-B" if fault == "identity" and n == 2 else "PORT-A",
                )
                for n in (1, 2)
            },
            component_symbols={"J1": "Synthetic:Port1", "J2": "Synthetic:Port2"},
            component_pin_numbers={"J1": ("2",), "J2": ("2",)},
            pin_functions={"J1.2": "RETURN", "J2.2": "SUPPLY" if fault == "identity" else "RETURN"},
            pin_electrical_types={"J1.2": "passive", "J2.2": "passive"},
            nets={"RETURN": ("J1.2",), "OTHER": ("J2.2",)}
            if fault == "net"
            else {"RETURN": ("J1.2", "J2.2")},
        )
        parity.install_netlist_contract(observed, {"pcb_return_paths": requirement})

        async def compare(fault: str = fault) -> None:
            with patch.dict(
                os.environ, {"PATH": str(fake.parent) + os.pathsep + os.environ["PATH"]}
            ):
                cli, _, code = await parity.analyze_electrical(f"mapped-return-{fault}")
            checks = {check.id: check.status for check in cli.checks}
            assert checks["pcb-return-paths/return/schematic/J1.1"] == "PASS"
            assert checks["pcb-return-paths/return/schematic/J2.1"] == (
                "FAIL" if fault == "net" else "NOT_RUN" if fault == "identity" else "PASS"
            )
            assert checks["pcb-return-paths/return/schematic-identity/J2.1"] == (
                "FAIL" if fault == "identity" else "PASS"
            )
            assert code == (0 if fault == "control" else 1)

        asyncio.run(compare())
