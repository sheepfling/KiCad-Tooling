"""Check forward diode evidence against pinned native netlist exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_diode_forward_rail_bridges import diode_forward_rail_bridges
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.diode_forward_rail_bridge"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_DIODE_FORWARD_RAIL_BRIDGE") != "1",
        reason="Requires pinned native KiCad images",
    ),
]
FIXTURE = (
    Path(__file__).parent / "fixtures/design_lint/diode-rail-orientation-native/fault.kicad_sch"
)


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_diode_forward_rail_bridge(tmp_path: Path, version: str) -> None:
    source = FIXTURE.read_text()
    for case in ("reverse", "forward"):
        folder = tmp_path / case
        folder.mkdir()
        schematic = folder / "root.kicad_sch"
        content = source
        if case == "forward":
            content = content.replace('"+5V"', '"+3V3"').replace(
                '(label "+3V3" (at 76.20', '(label "+5V" (at 76.20'
            )
        schematic.write_text(content)
        output = folder / "netlist.xml"
        command = execute_kicad_cli(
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
            home_directory=case,
        )
        assert command.returncode == 0, command.model_dump_json(indent=2)
        findings = diode_forward_rail_bridges(read_netlist(output))
        assert len(findings) == (1 if case == "forward" else 0)
