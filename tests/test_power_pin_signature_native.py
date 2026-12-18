"""Check reviewed power signatures against pinned native KiCad exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.power_connectivity import power_endpoint_issue_checker
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerPinEndpointRequirement,
    PowerPinSignatureRequirement,
)
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_POWER_PATH_FIXTURES") != "1",
        reason="requires pinned native KiCad",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_power_pin_signatures(tmp_path: Path, version: str) -> None:
    source = (
        Path(__file__).parent
        / "fixtures/design_lint/power-reference-input-native/control.kicad_sch"
    )
    schematic = tmp_path / "control.kicad_sch"
    schematic.write_bytes(source.read_bytes())
    output = tmp_path / "netlist.xml"
    command = execute_kicad_cli(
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
            str(schematic),
        ),
        tmp_path,
        home_directory=f"power-signatures-{version}",
    )
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(output)
    assert observed.pin_electrical_types["U1.2"] == "power_in"
    endpoint = PowerPinEndpointRequirement(
        id="input",
        reference="U1",
        symbol=observed.component_symbols["U1"],
        footprint=observed.components["U1"].footprint,
        pins=("U1.2",),
        pin_signatures=(
            PowerPinSignatureRequirement(
                pin="U1.2",
                function=observed.pin_functions["U1.2"],
                electrical_type="power_in",
            ),
        ),
    )
    check = power_endpoint_issue_checker(observed)
    assert not check(endpoint, "VREF")
    wrong = endpoint.model_copy(
        update={
            "pin_signatures": (PowerPinSignatureRequirement(pin="U1.2", electrical_type="output"),)
        }
    )
    assert any("electrical type" in issue for issue in check(wrong, "VREF"))
