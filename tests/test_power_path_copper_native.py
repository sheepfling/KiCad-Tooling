"""Exercise mapped copper spans with exact pinned native KiCad images."""

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity_result,
    expected_probe_sha256,
)
from kicad_tooling.hwrepo.power_path_copper import power_path_copper_checks
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist
from tests.support import reference_root

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.pcb_lint]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_COPPER") != "1",
    reason="requires digest-pinned native KiCad Docker images",
)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.parametrize(
    "project,version", [("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")]
)
@pytest.mark.parametrize(
    "case,expected", [("control", ["PASS", "PASS"]), ("open", ["PASS", "FAIL"])]
)
def test_native_power_copper(
    tmp_path: Path, project: str, version: str, case: str, expected: list[str]
) -> None:
    config = selected_config(reference_root(), project)
    assert config.kicad_version == version
    config = config.model_copy(update={"project": "board.kicad_pro"})
    fixture = Path(__file__).parent / "fixtures/power-path-copper" / f"{case}.kicad_pcb"
    board = tmp_path / "board.kicad_pcb"
    shutil.copyfile(fixture, board)
    capture = capture_native_pcb_connectivity_result(tmp_path, config, tmp_path / "capture")
    assert capture.snapshot is not None, capture.command
    mapping = power_path_map()
    mapping = mapping.model_copy(
        update={"paths": (mapping.paths[0].model_copy(update={"require_pcb_copper": True}),)}
    )
    rows = power_path_copper_checks(
        mapping,
        power_path_netlist(),
        capture.snapshot,
        board_sha256=digest(board),
        kicad_version=version,
        image=config.image,
        probe_sha256=expected_probe_sha256(),
    )
    assert [row.status for row in rows] == expected


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_COPPER") != "1",
    reason="requires digest-pinned native KiCad Docker images",
)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.parametrize(
    "project,version", [("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")]
)
@pytest.mark.parametrize("case,expected", [("control", "PASS"), ("open", "FAIL")])
def test_native_direct_power_copper(
    tmp_path: Path, project: str, version: str, case: str, expected: str
) -> None:
    from kicad_tooling.hwrepo.native_report_parsing import read_netlist
    from kicad_tooling.hwrepo.power_connectivity_copper import direct_power_copper_checks
    from kicad_tooling.hwrepo.power_connectivity_models import (
        PowerConnectivityAnalysis,
        PowerConnectivityRailRequirement,
        PowerLoadConnectivityRequirement,
        PowerPinEndpointRequirement,
        PowerSourceGroupRequirement,
    )

    config = selected_config(reference_root(), project)
    assert config.kicad_version == version
    config = config.model_copy(update={"project": "board.kicad_pro"})
    fixtures = Path(__file__).parent / "fixtures/power-path-copper"
    board = tmp_path / "board.kicad_pcb"
    shutil.copyfile(fixtures / f"{case}.kicad_pcb", board)
    capture = capture_native_pcb_connectivity_result(tmp_path, config, tmp_path / "capture")
    assert capture.snapshot is not None, capture.command
    spec = PowerConnectivityAnalysis(
        basis="Synthetic direct output rail",
        rails=(
            PowerConnectivityRailRequirement(
                id="output",
                basis="Synthetic output copper",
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
    rows = direct_power_copper_checks(
        spec,
        read_netlist(fixtures / "netlist.xml"),
        capture.snapshot,
        evidence_valid=True,
    )
    assert [row.status for row in rows] == [expected]
