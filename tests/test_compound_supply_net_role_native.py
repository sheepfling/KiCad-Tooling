"""Verify compound connector supply role conflicts using pinned KiCad exports."""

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
    pytest.mark.connector_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="power.pin_function_net_role_conflict"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_COMPOUND_SUPPLY_ROLE") != "1",
        reason="Requires pinned native KiCad images",
    ),
]

_SOURCE_HASHES = {
    "fault": "ece15d4d36c6a9b72f7bda032736301e03f221e00f8b47c9e1542e01fd0b503e",
    "control": "b62f8049a7e7b9d271073694f521715c94fedf77cb9fff7b38256b5705cab225",
    "negative-rail-fault": "70aa41e525c95cf9aab3252c71b497fd222d6ee9a0209113f18c08759c1c6141",
}


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_compound_supply_role_fault_and_control(tmp_path: Path, version: str) -> None:
    root = Path(__file__).parent / "fixtures/design_lint/power-pin-net-role-native"
    for case in ("fault", "control", "negative-rail-fault"):
        original = (root / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(original).hexdigest() == _SOURCE_HASHES[case]
        source = original.decode().replace('"U1"', '"J1"').replace('"VDD"', '"USB_VBUS"')
        schematic = tmp_path / f"{case}.kicad_sch"
        schematic.write_text(source)
        output = tmp_path / f"{case}.xml"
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
            home_directory=f"compound-role-{case}",
        )
        assert result.returncode == 0, result.model_dump_json(indent=2)
        observed = read_netlist(output)
        assert observed.pin_functions["J1.1"] == "USB_VBUS"
        report = evaluate(
            "synthetic",
            coach(observed, hashlib.sha256(output.read_bytes()).hexdigest()),
            DesignLintPolicy(),
        )
        matches = [
            f for f in report.findings if f.rule_id == "power.pin_function_net_role_conflict"
        ]
        assert len(matches) == (1 if case == "fault" else 0)
        negative = [
            f for f in report.findings if f.rule_id == "power.named_supply_pin_on_negative_rail"
        ]
        assert len(negative) == (1 if case == "negative-rail-fault" else 0)
