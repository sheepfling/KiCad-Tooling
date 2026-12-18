"""Verify split CAN recognition against pinned native netlist exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.can_termination_heuristics import can_buses_without_local_termination
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "bus.can_missing_termination"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/can-split-midpoint-native"
HASHES = {
    "control": "f69f9084482ce5455740c4ac33628fd226e5243650acd9a2e022984aec830726",
    "fault": "0c84ea82f7ff60be1d8a1ea6f2815fe9e6593ad1e8ae192f362c02af73bb8db6",
}
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CAN_TERMINATION_FIXTURES") != "1",
    reason="requires pinned native CAN termination lane",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_split_path_and_missing_leg_control(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    for case, expected in HASHES.items():
        content = (FIXTURES / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(content).hexdigest() == expected
        source = tmp_path / f"{case}.kicad_sch"
        source.write_bytes(content)
        output = tmp_path / f"{case}.xml"
        command = execute_kicad_cli(
            image,
            (
                "kicad-cli",
                "sch",
                "export",
                "netlist",
                "--format",
                "kicadxml",
                "--output",
                str(output),
                str(source),
            ),
            tmp_path,
            home_directory=f"can-split-{version}-{case}",
        )
        assert command.returncode == 0, command.model_dump_json(indent=2)
        observed = read_netlist(output)
        assert not can_buses_without_local_termination(observed)
        missing = observed.model_copy(update={"dnp_components": ("R5",)})
        assert len(can_buses_without_local_termination(missing)) == 1
