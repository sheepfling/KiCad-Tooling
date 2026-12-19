"""Check open passive evidence against pinned native netlist exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.two_pin_passive_open import open_two_pin_passives
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.two_pin_passive_open"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_OPEN_PASSIVE") != "1",
        reason="Requires pinned native KiCad images",
    ),
]
FIXTURE = Path(__file__).parent / "fixtures/design_lint/two-pin-components/distinct-nets.kicad_sch"


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_open_passive(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = FIXTURE.read_text()
    for case in ("open", "connected"):
        case_dir = tmp_path / case
        case_dir.mkdir()
        schematic = case_dir / "root.kicad_sch"
        if case == "open":
            start = source.index("  (wire (pts (xy 68.58")
            end = source.index("  (sheet_instances", start)
            schematic.write_text(source[:start] + source[end:])
        else:
            schematic.write_text(source)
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
        findings = open_two_pin_passives(read_netlist(output))
        assert len(findings) == (1 if case == "open" else 0)
        if findings:
            assert findings[0].open_pin == "R1.2"
