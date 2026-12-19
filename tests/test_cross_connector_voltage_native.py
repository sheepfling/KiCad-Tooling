"""Check cross-interface voltage labels using pinned native KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_cross_voltage_inputs import cross_connector_voltage_inputs
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="connector.cross_interface_equal_voltage_inputs"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CROSS_CONNECTOR_VOLTAGE") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_cross_connector_voltage(tmp_path: Path, version: str) -> None:
    fixture = (
        Path(__file__).parent
        / "fixtures/design_lint/connector-return-domains-native/cross-interface-fault.kicad_sch"
    )
    assert hashlib.sha256(fixture.read_bytes()).hexdigest() == (
        "3eb67ef6754b73b23d6ddaddbce13b4a3c174f5d2ae7cc37a143628dbe68c089"
    )
    source = fixture.read_text()
    for case in ("split", "passive", "common"):
        directory = tmp_path / case
        directory.mkdir()
        schematic = directory / "root.kicad_sch"
        second = "3.3V" if case != "common" else "+3V3"
        schematic.write_text(
            source.replace('"USB_VBUS_IN"', '"+3V3"')
            .replace('"SERIAL_VBUS_IN"', f'"{second}"')
            .replace('"RS485_VBUS_IN"', '"+5V"')
            .replace('"COMMON_VBUS_IN"', '"+3V3"')
        )
        if case == "passive":
            schematic.write_text(
                schematic.read_text().replace("(pin power_in line", "(pin passive line")
            )
        output = directory / "netlist.xml"
        result = execute_kicad_cli(
            PINNED_NATIVE_KICAD_IMAGES[version],
            (
                "kicad-cli",
                "sch",
                "export",
                "netlist",
                "--format",
                "kicadxml",
                "-o",
                str(output),
                str(schematic),
            ),
            tmp_path,
            home_directory=case,
        )
        assert result.returncode == 0, result.model_dump_json(indent=2)
        findings = cross_connector_voltage_inputs(read_netlist(output))
        assert len(findings) == (0 if case == "common" else 1)
        if findings:
            assert {pin for pin, _, _ in findings[0].contacts} == {"J1.1", "J2.1"}
