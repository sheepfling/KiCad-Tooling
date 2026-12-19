"""Validate native connector supply/return sharing with pinned KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_native_power_return import native_power_return_sharing
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="connector.native_supply_return_share_net"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_POWER_RETURN") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_supply_return_collision(tmp_path: Path, version: str) -> None:
    fixture = (
        Path(__file__).parent
        / "fixtures/design_lint/connector-return-domains-native/cross-interface-fault.kicad_sch"
    )
    assert hashlib.sha256(fixture.read_bytes()).hexdigest() == (
        "3eb67ef6754b73b23d6ddaddbce13b4a3c174f5d2ae7cc37a143628dbe68c089"
    )
    source = fixture.read_text()
    for case in ("collision", "separate"):
        directory = tmp_path / case
        directory.mkdir()
        schematic = directory / "root.kicad_sch"
        schematic.write_text(
            source.replace('"USB_VBUS_IN"', '"USB_GND"') if case == "collision" else source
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
        findings = native_power_return_sharing(read_netlist(output))
        assert len(findings) == (1 if case == "collision" else 0)
        if findings:
            assert findings[0].net == "USB_GND"
