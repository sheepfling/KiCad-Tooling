"""Native power input/output same-net fault and separate-net control."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_power_input_output import power_input_output_nets
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

ROOT = Path(__file__).parent / "fixtures/design_lint/power-input-output-native"
HASHES = {
    "fault": "fbfdf587f324f822a9a4fbb1987140495fc4942bad7e0ce0abeea9438620a376",
    "control": "42428a284f557563190797b452f6def97440ce317ef575b366c877700fd2400a",
}
RULE_ID = "component.power_input_output_same_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_input_output_native_sources_are_pinned():
    for case, expected in HASHES.items():
        assert hashlib.sha256((ROOT / f"{case}.kicad_sch").read_bytes()).hexdigest() == expected


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_PATH_FIXTURES") != "1",
    reason="native power fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_input_output_fault_and_control(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"input-output-version-{version}"
    )
    assert command.returncode == 0
    assert command.stdout.strip() == version
    results = {}
    for case, expected in HASHES.items():
        content = (ROOT / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(content).hexdigest() == expected
        source = tmp_path / f"{case}.kicad_sch"
        source.write_bytes(content)
        exports = []
        for run in ("first", "repeat"):
            output = tmp_path / f"{case}-{run}.xml"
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
                home_directory=f"input-output-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        assert exports[0].pin_electrical_types["U1.1"] == "power_in"
        assert exports[0].pin_electrical_types["U1.2"] == "power_out"
        results[case] = power_input_output_nets(exports[0])
    assert len(results["fault"]) == 1
    assert results["fault"][0].inputs == ("U1.1",)
    assert results["fault"][0].outputs == ("U1.2",)
    assert results["control"] == ()
