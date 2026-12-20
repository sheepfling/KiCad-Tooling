"""Exercise leakage hold-up calculations on pinned native capacitor exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Requires pinned native KiCad images",
    ),
]
FIXTURE = (
    Path(__file__).parent
    / "fixtures/design_lint/component-voltage-ratings/discharge-bypass.kicad_sch"
)


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_hold_up_leakage(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    result = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert result.returncode == 0 and result.stdout.strip() == version
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    output = tmp_path / "netlist.xml"
    result = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "-o",
            str(output),
            str(source),
        ),
        tmp_path,
        home_directory="export",
    )
    assert result.returncode == 0, result.model_dump_json(indent=2)
    observed = read_netlist(output)
    spec = requirement()
    leakage = {"maximum_leakage_conductance_s": 0.01, "leakage_conductance_basis": "Synthetic"}
    entry = spec.requirements[0].model_copy(
        update={
            "expected_footprint": "Synthetic:0603",
            "hold_up_envelope": hold_up(0.0106).model_copy(update=leakage),
            "constant_power_hold_up": constant_power(0.0072).model_copy(update=leakage),
        }
    )
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    for suffix in ("/hold-up-duration", "/constant-power-hold-up"):
        assert next(check for check in checks if check.id.endswith(suffix)).status == "FAIL"
