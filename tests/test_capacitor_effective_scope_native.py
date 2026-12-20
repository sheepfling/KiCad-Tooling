"""Check effective-capacitance assumptions against pinned native exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_capacitor_effective_scope import scope
from tests.test_capacitor_stored_energy import stored_energy_limit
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
def test_native_capacitance_scope(version: str, tmp_path: Path) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    original = FIXTURE.read_text(encoding="utf-8")
    assert '(property "Value" "Synthetic"' in original
    for value, expected in (("10uF", "PASS"), ("20uF", "FAIL"), ("unknown", "FAIL")):
        directory = tmp_path / value
        directory.mkdir()
        source = directory / FIXTURE.name
        source.write_text(
            original.replace('(property "Value" "Synthetic"', f'(property "Value" "{value}"', 1),
            encoding="utf-8",
        )
        output = directory / "netlist.xml"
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
            home_directory=f"export-{value}",
        )
        assert command.returncode == 0, command.model_dump_json(indent=2)
        observed = read_netlist(output)
        spec = requirement(maximum_expected_voltage_v=10)
        entry = spec.requirements[0].model_copy(
            update={
                "expected_footprint": "Synthetic:0603",
                "effective_capacitance_scope": scope(),
                "stored_energy_limit": stored_energy_limit().model_copy(
                    update={"maximum_effective_capacitance_f": 11e-6}
                ),
            }
        )
        checks = component_voltage_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), observed
        )
        assert (
            next(c for c in checks if c.id.endswith("/effective-capacitance-scope")).status
            == expected
        )
