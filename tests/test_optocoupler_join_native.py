"""Native optocoupler side-join fault and separate-side control."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_optocoupler_isolation import optocoupler_side_joins
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

ROOT = Path(__file__).parent / "fixtures/design_lint/optocoupler-join-native"
HASHES = {
    "fault": "38fd8ec8542baf2c2f25a950a8dac812d22e751b73d0899385d6d3ad17babdcd",
    "control": "bec5b6e80c3dfc67a992094936e3ae94491d758815bd354e9c369ae869df16e8",
}
RULE_ID = "component.optocoupler_sides_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_optocoupler_native_sources_are_pinned():
    for case, expected in HASHES.items():
        assert hashlib.sha256((ROOT / f"{case}.kicad_sch").read_bytes()).hexdigest() == expected


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_OPTOCOUPLER_FIXTURES") != "1",
    reason="native power fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_optocoupler_fault_and_control(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"optocoupler-version-{version}"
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
                home_directory=f"optocoupler-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        assert exports[0].component_symbols["U1"] == "Isolator:PC817"
        results[case] = optocoupler_side_joins(exports[0])
    assert len(results["fault"]) == 1
    assert results["fault"][0].led_pins == ("U1.2",)
    assert results["fault"][0].transistor_pins == ("U1.3",)
    assert results["control"] == ()
