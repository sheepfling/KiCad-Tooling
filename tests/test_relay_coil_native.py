"""Native relay_coil side-join fault and separate-side control."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_relay_suppression import relay_coils_without_direct_diode
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

ROOT = Path(__file__).parent / "fixtures/design_lint/relay-coil-native"
HASHES = {
    "fault": "1435bba867f3d08c42a89032f39072b440b425c73ea48667da998f109c65550e",
    "control": "30465b57440cc796c75fee886c353c78187a4692a7bb6ccf56eeb5dffa6717d3",
}
RULE_ID = "component.relay_coil_without_direct_diode"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_relay_coil_native_sources_are_pinned():
    for case, expected in HASHES.items():
        assert hashlib.sha256((ROOT / f"{case}.kicad_sch").read_bytes()).hexdigest() == expected


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_RELAY_COIL_FIXTURES") != "1",
    reason="native power fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_relay_coil_fault_and_control(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"relay_coil-version-{version}"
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
                home_directory=f"relay_coil-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        assert exports[0].component_symbols["K1"] == "Relay:Relay_SPDT"
        results[case] = relay_coils_without_direct_diode(exports[0])
    assert len(results["fault"]) == 1
    assert results["fault"][0].coil_pins == ("K1.A1", "K1.A2")
    assert results["control"] == ()
