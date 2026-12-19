"""Verify mapped injection source membership with native KiCad exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.power_path_models import PowerPathEndpointRequirement
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_capacitor_discharge_injected_stress import injected_envelope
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
def test_native_injection_source(tmp_path: Path, version: str) -> None:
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
    envelope = injected_envelope(0.001)
    assert envelope.resistor is not None and envelope.injection is not None
    resistor = envelope.resistor.model_copy(
        update={"expected_footprint": "Synthetic:R", "expected_part_id": "RES-SYNTHETIC"}
    )
    for pin, expected in (("R2.1", "PASS"), ("R2.2", "FAIL")):
        endpoint = PowerPathEndpointRequirement(
            reference="R2", pin=pin, symbol="Device:R", footprint="Synthetic:R", net="VINPUT"
        )
        injection = envelope.injection.model_copy(update={"source_endpoint": endpoint})
        charge = envelope.model_copy(update={"resistor": resistor, "injection": injection})
        checks = component_voltage_rating_checks(
            spec.model_copy(
                update={"requirements": (entry.model_copy(update={"discharge_time": charge}),)}
            ),
            observed,
        )
        assert next(c for c in checks if c.id.endswith("/discharge-path")).status == expected
