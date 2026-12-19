"""Exercise passive compound supply opens with pinned native KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_return_pins import unconnected_named_connector_pins
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="connector.unconnected_supply_pin"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Requires pinned native KiCad images",
    ),
]

_ROOT = (
    Path(__file__).parent / "fixtures/design_lint/connector-unconnected-named-power-input-native"
)
_HASHES = {
    "fault": "3de183b920219bd04c59871b3c28b02be5375ed9e124bba6bc135e7a4d4a562a",
    "control": "e8af50813f72d4352121824072bb248bc3405916f149bf8abc51c8756a0c1b43",
}


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize("electrical_type", ("passive", "power_out"))
def test_compound_supply_fault_and_assigned_control(
    tmp_path: Path, version: str, electrical_type: str
) -> None:
    for case, expected_hash in _HASHES.items():
        original = (_ROOT / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(original).hexdigest() == expected_hash
        source = original.decode().replace("(pin power_in line", f"(pin {electrical_type} line")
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
            home_directory=f"compound-open-{case}",
        )
        assert result.returncode == 0, result.model_dump_json(indent=2)
        observed = read_netlist(output)
        assert observed.pin_electrical_types["J1.1"] == electrical_type
        pins = unconnected_named_connector_pins(observed)
        assert {pin.pin for pin in pins if pin.category == "supply"} == (
            {"J1.1"} if case == "fault" else set()
        )
