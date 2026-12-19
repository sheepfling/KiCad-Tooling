"""Exercise shared native voltage labels using pinned KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.power_shared_voltage_labels import shared_supply_voltage_labels
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="power.shared_net_distinct_voltage_labels"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_SHARED_VOLTAGE_LABELS") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_shared_voltage_labels(tmp_path: Path, version: str) -> None:
    original = (
        Path(__file__).parent / "fixtures/design_lint/power-pin-net-role-native/fault.kicad_sch"
    ).read_bytes()
    assert hashlib.sha256(original).hexdigest() == (
        "ece15d4d36c6a9b72f7bda032736301e03f221e00f8b47c9e1542e01fd0b503e"
    )
    for index, (first, second, expected) in enumerate(
        (
            ("3V3", "5V", True),
            ("3V3", "3.3V", False),
            ("-5V", "GND", True),
            ("3V3", "GND", False),
        )
    ):
        source = original.decode().replace('"VDD"', f'"{first}"').replace('"GND"', f'"{second}"', 1)
        source = source.replace('(name "GND"', f'(name "{second}"')
        source = source.replace('(label "GND"', '(label "RAIL"')
        source = source.replace("(pin passive line", "(pin power_in line")
        schematic = tmp_path / f"case-{index}.kicad_sch"
        schematic.write_text(source)
        output = tmp_path / f"case-{index}.xml"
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
            home_directory=f"shared-voltage-{index}",
        )
        assert result.returncode == 0, result.model_dump_json(indent=2)
        findings = shared_supply_voltage_labels(read_netlist(output))
        assert len(findings) == int(expected)
        if findings:
            assert findings[0].net == "RAIL"
