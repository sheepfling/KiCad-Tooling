"""Exercise voltage label comparisons with pinned native KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.design_lint_fixtures import coach
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="power.named_supply_voltage_label_mismatch"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_SUPPLY_VOLTAGE_LABELS") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_voltage_label_fault_and_control(tmp_path: Path, version: str) -> None:
    root = Path(__file__).parent / "fixtures/design_lint/power-pin-net-role-native"
    original = (root / "control.kicad_sch").read_bytes()
    assert hashlib.sha256(original).hexdigest() == (
        "b62f8049a7e7b9d271073694f521715c94fedf77cb9fff7b38256b5705cab225"
    )
    for index, (function, label, mismatch) in enumerate(
        (
            ("1V1", "+1.2V", True),
            ("1V1", "+1.1V", False),
            ("3V3", "+3V3", False),
            ("3V3", "+5V", True),
            ("-5V", "-5V", False),
            ("-5V", "-12V", True),
            ("-5V", "+5V", True),
            ("-5V", "0V", True),
            ("USB_3V3", "+5V", True),
            ("USB_3V3", "+3.3V", False),
        )
    ):
        source = original.decode().replace('"VDD"', f'"{function}"').replace('"+3V3"', f'"{label}"')
        reference = "J1" if function.startswith("USB_") else "U1"
        source = source.replace('"U1"', f'"{reference}"')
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
            home_directory=f"voltage-label-{index}",
        )
        assert result.returncode == 0, result.model_dump_json(indent=2)
        observed = read_netlist(output)
        assert observed.pin_functions[f"{reference}.1"] == function
        report = evaluate(
            "synthetic",
            coach(observed, hashlib.sha256(output.read_bytes()).hexdigest()),
            DesignLintPolicy(),
        )
        findings = [
            item
            for item in report.findings
            if item.rule_id == "power.named_supply_voltage_label_mismatch"
        ]
        assert len(findings) == int(mismatch)
