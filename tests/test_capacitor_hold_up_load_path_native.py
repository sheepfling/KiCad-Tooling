"""Verify mapped hold-up load pins with pinned KiCad exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.power_path_models import PowerPathEndpointRequirement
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
def test_native_hold_up_load_path(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    output = tmp_path / "discharge.xml"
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
    for pin, expected in (("R2.1", "PASS"), ("R2.2", "FAIL")):
        endpoint = PowerPathEndpointRequirement(
            reference="R2", pin=pin, symbol="Device:R", footprint="Synthetic:R", net="VINPUT"
        )
        entry_with_load = entry.model_copy(
            update={
                "hold_up_envelope": hold_up(0.02).model_copy(update={"load_endpoint": endpoint}),
                "constant_power_hold_up": constant_power(0.0072).model_copy(
                    update={"load_endpoint": endpoint}
                ),
            }
        )
        checks = component_voltage_rating_checks(
            spec.model_copy(update={"requirements": (entry_with_load,)}), observed
        )
        for name in ("hold-up-load-path", "constant-power-load-path"):
            assert next(c for c in checks if c.id.endswith("/" + name)).status == expected

    endpoint = PowerPathEndpointRequirement(
        reference="R2", pin="R2.1", symbol="Device:R", footprint="Synthetic:R", net="VINPUT"
    )
    return_pin = endpoint.model_copy(update={"pin": "R2.2", "net": "GND"})
    paired = hold_up(0.02).model_copy(
        update={"load_endpoint": endpoint, "return_endpoint": return_pin}
    )
    checks = component_voltage_rating_checks(
        spec.model_copy(
            update={"requirements": (entry.model_copy(update={"hold_up_envelope": paired}),)}
        ),
        observed,
    )
    assert next(c for c in checks if c.id.endswith("/hold-up-load-path")).status == "PASS"
