"""Check passive island evidence against pinned native netlist exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.two_pin_passive_island import isolated_passive_net_pairs
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.two_pin_passive_island"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PASSIVE_ISLAND") != "1",
        reason="Requires pinned native KiCad images",
    ),
]
FIXTURE = Path(__file__).parent / "fixtures/design_lint/two-pin-components/distinct-nets.kicad_sch"


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_passive_island(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = FIXTURE.read_text()
    for case in ("island", "connected"):
        case_dir = tmp_path / case
        case_dir.mkdir()
        schematic = case_dir / "root.kicad_sch"
        if case == "island":
            start = source.index("  (wire (pts (xy 58.42")
            end = source.index("  (sheet_instances", start)
            labels = (
                '  (label "ISLAND_A" (at 58.42 63.50 0) (effects (font (size 1.27 1.27))) '
                '(uuid "52000000-0000-4000-8000-000000000131"))\n'
                '  (label "ISLAND_B" (at 68.58 63.50 0) (effects (font (size 1.27 1.27))) '
                '(uuid "52000000-0000-4000-8000-000000000132"))\n'
            )
            schematic.write_text(source[:start] + labels + source[end:])
        else:
            schematic.write_text(source.replace('(label "OUTPUT"', '(label "INPUT"'))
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
        findings = isolated_passive_net_pairs(read_netlist(output))
        assert len(findings) == (1 if case == "island" else 0)
        if findings:
            assert findings[0].pins == ("R1.1", "R1.2")
