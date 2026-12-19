"""Check opposed capacitor topology against pinned native exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_opposed_series_diodes import opposed_series_diodes
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.opposed_series_diodes"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_OPPOSED_SERIES_DIODES") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_opposed_series_diodes(tmp_path: Path, version: str) -> None:
    fixture = (
        Path(__file__).parent / "fixtures/design_lint/resistor-parallel-native/fault.kicad_sch"
    )
    source = fixture.read_text()
    library_end = source.index("\n  )\n  (symbol (lib_id")
    library = source[source.index('    (symbol "Device:R"') : library_end]
    capacitor_library = (
        library.replace('"Device:R"', '"Device:D"')
        .replace('"R_0_1"', '"D_0_1"')
        .replace('"R_1_1"', '"D_1_1"')
    )
    capacitor_library = capacitor_library.replace('(name "~"', '(name "A"', 1)
    pos = capacitor_library.rfind('(name "~"')
    capacitor_library = capacitor_library[:pos] + capacitor_library[pos:].replace(
        '(name "~"', '(name "K"', 1
    )
    reversed_library = (
        capacitor_library.replace('"Device:D"', '"Device:D_Schottky"')
        .replace('"D_0_1"', '"D_Schottky_0_1"')
        .replace('"D_1_1"', '"D_Schottky_1_1"')
        .replace('(name "A"', '(name "TEMP"')
        .replace('(name "K"', '(name "A"')
        .replace('(name "TEMP"', '(name "K"')
    )
    source = (
        source[:library_end]
        + "\n"
        + capacitor_library
        + "\n"
        + reversed_library
        + source[library_end:]
    )
    first_symbol = source.index("  (symbol (lib_id")
    capacitor_start = source.index('  (symbol (lib_id "Device:R") (at 80 110')
    link_start = source.index('  (symbol (lib_id "Device:R") (at 110 110')
    prefix = source[:first_symbol]
    capacitor = (
        source[capacitor_start:link_start]
        .replace('"Device:R"', '"Device:D"')
        .replace('"R3"', '"D1"')
        .replace('(label "Y"', '(label "B"')
    )
    suffix = (
        source[link_start:]
        .replace('"Device:R"', '"Device:D"')
        .replace('"R4"', '"D2"')
        .replace('(label "Y"', '(label "B"')
        .replace('(label "B" (at 115.08', '(label "C" (at 115.08')
    )
    for case in ("opposed", "control"):
        directory = tmp_path / case
        directory.mkdir()
        schematic = directory / "root.kicad_sch"
        schematic.write_text(
            prefix
            + capacitor
            + (suffix.replace('"Device:D"', '"Device:D_Schottky"') if case == "opposed" else suffix)
        )
        output = directory / "netlist.xml"
        result = execute_kicad_cli(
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
        assert result.returncode == 0, result.model_dump_json(indent=2)
        findings = opposed_series_diodes(read_netlist(output))
        assert len(findings) == (1 if case == "opposed" else 0)
        if findings:
            assert findings[0].references == ("D1", "D2")
            assert findings[0].junction_role == "K"
