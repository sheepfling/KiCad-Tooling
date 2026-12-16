"""Native acceptance of assigned power-input singleton review."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_power_singleton import power_input_singletons
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "component.power_input_without_physical_peer"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/power-reference-input-native"
HASHES = {
    "fault": "20a04fc6c541ed1ffdb91ae2521734adc1bc6a11d7525070506fdef2277d470b",
    "control": "77796fc1b67d85c9a301b3cb06cc659f8e69bd5e4ca737340b054efa8adef594",
}
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_singleton_native_sources_are_pinned() -> None:
    for case, expected in HASHES.items():
        assert hashlib.sha256((FIXTURES / f"{case}.kicad_sch").read_bytes()).hexdigest() == expected


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_PATH_FIXTURES") != "1",
    reason="native power-path fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_singleton_fault_and_control(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"singleton-version-{version}"
    )
    assert command.returncode == 0
    assert command.stdout.strip() == version
    results = {}
    for case, expected in HASHES.items():
        content = (FIXTURES / f"{case}.kicad_sch").read_bytes()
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
                home_directory=f"singleton-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        assert exports[0].pin_electrical_types["U1.2"] == "power_in"
        results[case] = power_input_singletons(exports[0])
    assert [(item.pin, item.net) for item in results["fault"]] == [("U1.2", "VREF")]
    assert results["control"] == ()
