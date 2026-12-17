"""Pinned native exports for reviewed RS-485 split termination."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.rs485_heuristics import rs485_checks
from kicad_tooling.hwrepo.rs485_models import Rs485Analysis
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint/rs485-split-midpoint-native"
HASHES = {
    "control.kicad_sch": "64855f36d30a8dd8ee2178e8a7d8bb61634077e43b7e01bca015587ecaea3d9f",
    "fault.kicad_sch": "55784d6729e80f54499bc7ac76980fcf15da1898fe92e9dd8dcab234d2d457d1",
    "control.json": "8d662124ff0fe59fd54a9d02604ec1b2068d895a05b2af68885f05e2c8af11a1",
    "fault.json": "8d662124ff0fe59fd54a9d02604ec1b2068d895a05b2af68885f05e2c8af11a1",
}

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_RS485_SPLIT_FIXTURES") != "1",
    reason="requires pinned native KiCad Docker images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_rs485_midpoint_capacitor_control_and_fault(tmp_path: Path, version: str) -> None:
    for name, expected in HASHES.items():
        assert hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() == expected
    for case in ("control", "fault"):
        spec = Rs485Analysis.model_validate_json((FIXTURES / f"{case}.json").read_text())
        source = tmp_path / f"{case}.kicad_sch"
        source.write_bytes((FIXTURES / source.name).read_bytes())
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
                "--output",
                str(output),
                str(source),
            ),
            tmp_path,
            home_directory=f"rs485-split-{version}-{case}",
        )
        assert result.returncode == 0, result.model_dump_json(indent=2)
        observed = read_netlist(output)
        assert observed.component_symbols["C1"] == "Synthetic:Rs485MidpointCapacitor"
        assert observed.component_pin_numbers["C1"] == ("1", "2")
        checks = {item.id: item for item in rs485_checks(spec, observed)}
        cap = checks["rs485/field-bus/pair/pair-a/termination/local-end/midpoint-capacitor"]
        assert cap.status == ("PASS" if case == "control" else "FAIL"), cap.detail
        assert all(
            check.status in {"PASS", "NOT_APPLICABLE"}
            for key, check in checks.items()
            if key != cap.id
        ), checks
