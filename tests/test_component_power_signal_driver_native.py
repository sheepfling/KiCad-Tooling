"""Check native power-output grouping with pinned KiCad exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_power_signal_driver import (
    SupplySignalDriver,
    supply_signal_drivers,
)
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE = "component.power_input_on_signal_driver"
FIXTURE = Path(__file__).parent / "fixtures/design_lint/supply-signal-driver/control.kicad_sch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_SUPPLY_SIGNAL_DRIVER") != "1",
        reason="requires pinned KiCad Docker images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_supply_signal_drivers(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    results: dict[str, tuple[SupplySignalDriver, ...]] = {}
    for case in ("shared", "separate"):
        source = tmp_path / f"{case}.kicad_sch"
        text = FIXTURE.read_text()
        if case == "separate":
            text = text.replace('(label "+3V3"', '(label "OTHER"', 2)
        source.write_text(text)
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
            home_directory=case,
        )
        assert command.returncode == 0, command.model_dump_json(indent=2)
        results[case] = supply_signal_drivers(read_netlist(output))
    assert len(results["shared"]) == 1
    assert not results["separate"]
