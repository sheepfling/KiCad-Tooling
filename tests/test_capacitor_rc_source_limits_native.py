"""Verify source delivery checks with pinned native charge-path exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.capacitor_rc_source_limits import CapacitorChargeSourceLimits
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]
FIXTURE = (
    Path(__file__).parents[1]
    / "tests/fixtures/design_lint/component-voltage-ratings/charge-bypass.kicad_sch"
)


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_rc_source_delivery(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    output = tmp_path / "charge.xml"
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    command = execute_kicad_cli(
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
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(output)
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={"expected_footprint": "Synthetic:0603", "expected_part_id": "CAP-0603-16V"}
    )
    resistor = charge_resistor().model_copy(
        update={"expected_footprint": "Synthetic:R", "expected_part_id": "RES-SYNTHETIC"}
    )
    for limit, expected in ((0.144, "PASS"), (0.143, "FAIL")):
        charge = charge_envelope().model_copy(
            update={
                "resistor": resistor,
                "source_limits": CapacitorChargeSourceLimits(
                    maximum_delivered_energy_j=limit, energy_basis="Synthetic"
                ),
            }
        )
        checks = component_voltage_rating_checks(
            spec.model_copy(
                update={"requirements": (entry.model_copy(update={"rc_charge": charge}),)}
            ),
            observed,
        )
        assert (
            next(c for c in checks if c.id.endswith("/rc-source-delivery-energy")).status
            == expected
        )
