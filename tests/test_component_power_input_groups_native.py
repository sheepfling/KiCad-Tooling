"""Native source and power-input-only net controls."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_power_input_groups import power_input_only_nets
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

ROOT = Path(__file__).parent / "fixtures/design_lint"
SOURCES = {
    "fault": (
        "same-voltage-power-input-split/control.kicad_sch",
        "3b9f69a92e9e46a574c3b4a54ec801995bd82867e24e706400021944deae69a3",
    ),
    "control": (
        "power-input-only-net-native/control.kicad_sch",
        "f4379e31416b5e755ffce2e564c6d8876ae7fadcdb90286bebcdb54d1e05c1f7",
    ),
}
RULE_ID = "component.power_inputs_without_source_peer"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_input_group_native_sources_are_pinned():
    for name, expected in SOURCES.values():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_PATH_FIXTURES") != "1",
    reason="native power fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_power_input_group_fault_and_control(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"input-group-version-{version}"
    )
    assert command.returncode == 0
    assert command.stdout.strip() == version
    results = {}
    for case, (name, expected) in SOURCES.items():
        content = (ROOT / name).read_bytes()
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
                home_directory=f"input-group-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        results[case] = power_input_only_nets(exports[0])
    assert len(results["fault"]) == 1
    assert results["fault"][0].inputs == ("U1.1", "U1.2")
    assert results["control"] == ()
