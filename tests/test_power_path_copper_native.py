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
