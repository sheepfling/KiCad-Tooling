"""Mapped bond identity has the same electrical result on CLI and MCP."""

import asyncio
import os
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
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


def test_mapped_bond_identity_cli_mcp(parity: ElectricalParityHarness) -> None:
    parity.configured()
    config = selected_config(parity.root, PROJECT)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic",
                topology="bonded",
                endpoints=(
                    PcbReturnEndpointRequirement(pad="J1.1", net="A", footprint="Synthetic:Port"),
                    PcbReturnEndpointRequirement(pad="J2.1", net="B", footprint="Synthetic:Port"),
                ),
                bonds=(
                    PcbReturnBondRequirement(
                        reference="NT1",
                        footprint="Synthetic:Tie",
                        pad_groups=(("NT1.1", "NT1.2"),),
                        schematic_nets={"NT1.1": "A", "NT1.2": "B"},
                        schematic_identity=PcbReturnSchematicIdentity(
                            symbol="Synthetic:Tie", part_id="TIE-A", basis="Synthetic"
                        ),
                    ),
                ),
            ),
        ),
    )
    directory = parity.root.parent / "bond-identity-docker"
    directory.mkdir()
    fake = fake_executable(
        directory / "docker",
        "import hashlib, json, sys\n"
        "from pathlib import Path\n"
        "args = sys.argv[1:]\n"
        "work = Path(next(a[:-len(':/work:ro')] for a in args if a.endswith(':/work:ro')))\n"
        "out = Path(next(a[:-len(':/output:rw')] for a in args if a.endswith(':/output:rw')))\n"
        "board = work / args[-2].removeprefix('/work/')\n"
        "pads = [dict(pad=f'J{n}.1', net=net, footprint='Synthetic:Port', dnp=False, "
        "connected_pads=[f'J{n}.1'], connected_zones=[], connected_islands=[], "
        "connected_vias=[], physical_count=1, positions_nm=[[n,0]]) for n, net in ((1,'A'),(2,'B'))]\n"
        "data = dict(schema_version='3', board_sha256=hashlib.sha256(board.read_bytes()).hexdigest(), "
        f"kicad_version={config.kicad_version!r}, zones_refilled=True, pads=pads, net_ties=[], zones=[], vias=[])\n"
        "(out / args[-1].removeprefix('/output/')).write_text(json.dumps(data))\n",
    )
    for part in ("TIE-A", "TIE-B"):
        observed = NetlistContract(
            components={
                "NT1": ComponentContract(value="Tie", footprint="Synthetic:Tie", part_id=part)
            },
            component_symbols={"NT1": "Synthetic:Tie"},
            component_pin_numbers={"NT1": ("1", "2")},
            complete_symbol_inventories=("NT1",),
            nets={"A": ("NT1.1",), "B": ("NT1.2",)},
        )
        parity.install_netlist_contract(observed, {"pcb_return_paths": requirement})

        async def compare(part: str = part) -> None:
            with patch.dict(
                os.environ, {"PATH": str(fake.parent) + os.pathsep + os.environ["PATH"]}
            ):
                cli, _, _ = await parity.analyze_electrical(f"bond-identity-{part}")
            checks = {check.id: check.status for check in cli.checks}
            assert checks["pcb-return-paths/return/bond-schematic-identity/NT1"] == (
                "PASS" if part == "TIE-A" else "FAIL"
            )
            assert checks["pcb-return-paths/return/bond-schematic/NT1.1"] == (
                "PASS" if part == "TIE-A" else "NOT_RUN"
            )

        asyncio.run(compare())
