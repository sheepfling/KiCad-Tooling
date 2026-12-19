"""Check parallel fuse topology against pinned native exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_parallel_fuses import parallel_fuses
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.parallel_fuses"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PARALLEL_FUSES") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_parallel_fuses(tmp_path: Path, version: str) -> None:
    fixture = (
        Path(__file__).parent / "fixtures/design_lint/resistor-parallel-native/fault.kicad_sch"
    )
    source = fixture.read_text()
    library_end = source.index("\n  )\n  (symbol (lib_id")
    library = source[source.index('    (symbol "Device:R"') : library_end]
    fuse_library = (
        library.replace('"Device:R"', '"Device:Fuse"')
        .replace('"R_0_1"', '"Fuse_0_1"')
        .replace('"R_1_1"', '"Fuse_1_1"')
    )
    source = source[:library_end] + "\n" + fuse_library + source[library_end:]
    first_symbol = source.index("  (symbol (lib_id")
    fuse_start = source.index('  (symbol (lib_id "Device:R") (at 80 110')
    link_start = source.index('  (symbol (lib_id "Device:R") (at 110 110')
    prefix = source[:first_symbol]
    fuse = (
        source[fuse_start:link_start].replace('"Device:R"', '"Device:Fuse"').replace('"R3"', '"F1"')
    )
    fuse = fuse.replace('(label "Y"', '(label "B"')
    suffix = source[link_start:].replace('(property "Value" "0R8"', '(property "Value" "0R"')
    suffix = suffix.replace('"Device:R"', '"Device:Fuse"').replace('"R4"', '"F2"')
    suffix = suffix.replace('(label "Y"', '(label "A"')
    for case in ("bypass", "control"):
        directory = tmp_path / case
        directory.mkdir()
        schematic = directory / "root.kicad_sch"
        schematic.write_text(
            prefix
            + fuse
            + (suffix if case == "bypass" else suffix.replace('(label "B"', '(label "Z"'))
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
        findings = parallel_fuses(read_netlist(output))
        assert len(findings) == (1 if case == "bypass" else 0)
        if findings:
            assert findings[0].references == ("F1", "F2")
