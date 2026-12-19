"""Check fuse rail bridge evidence against pinned native netlist exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_series_element_rail_bridges import series_element_rail_bridges
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.series_element_rail_bridge"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_SERIES_ELEMENT_RAIL_BRIDGE") != "1",
        reason="Requires pinned native KiCad images",
    ),
]
FIXTURE = Path(__file__).parent / "fixtures/design_lint/two-pin-components/distinct-nets.kicad_sch"


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_series_element_rail_bridge(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = FIXTURE.read_text()
    for case in ("bridge", "different_rail"):
        case_dir = tmp_path / case
        case_dir.mkdir()
        schematic = case_dir / "root.kicad_sch"
        start = source.index("  (wire (pts (xy 58.42")
        end = source.index("  (sheet_instances", start)
        labels = (
            '  (label "+3V3" (at 58.42 63.50 0) (effects (font (size 1.27 1.27))) '
            '(uuid "52000000-0000-4000-8000-000000000131"))\n'
            '  (label "+5V" (at 68.58 63.50 0) (effects (font (size 1.27 1.27))) '
            '(uuid "52000000-0000-4000-8000-000000000132"))\n'
        )
        if case == "different_rail":
            labels = labels.replace('"+5V"', '"GND"')
        schematic.write_text(
            (source[:start] + labels + source[end:])
            .replace('(lib_id "Device:R")', '(lib_id "Device:Fuse")')
            .replace('(symbol "Device:R"', '(symbol "Device:Fuse"')
            .replace('"R_0_1"', '"Fuse_0_1"')
            .replace('"R_1_1"', '"Fuse_1_1"')
        )
        output = case_dir / "netlist.xml"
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
                str(schematic),
            ),
            tmp_path,
            home_directory=case,
        )
        assert command.returncode == 0, command.model_dump_json(indent=2)
        findings = series_element_rail_bridges(read_netlist(output))
        assert len(findings) == (1 if case == "bridge" else 0)
        if findings:
            assert findings[0].nets == ("+3V3", "+5V")
