"""Native rendering boundary for stored and resolved schematic references."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.usefixtures("native_schematic_geometry_lane_enabled"),
]

_FIXTURES = Path(__file__).parents[1] / "tests/fixtures/design_lint/reference-display-boundary"
_SOURCE_HASHES = {
    "source-mismatch": "65944d06ad516126cb9e23f182dcc687921bf2d8cdb0f9b2b40433d5a44789b3",
    "matching-control": "3b9b2e45ed147f07d5287b7a542888d10ef725047061c549b3434fcb014b9491",
    "hidden-source-mismatch": "9b6f67fbdd08b7be11db3ecd795e428e5d8dd48f0885905a43f3b96a16d01268",
}


def _visible_reference_labels(svg_path: Path) -> tuple[str, ...]:
    svg = ET.parse(svg_path).getroot()
    return tuple(
        child.text or ""
        for node in svg.iter()
        if node.tag.endswith("}g") and node.attrib.get("class") == "stroked-text"
        for child in node
        if child.tag.endswith("}desc")
    )


def test_native_svg_renders_instance_reference_over_stale_source_property(
    native_schematic_geometry_toolchain: tuple[Path, str], tmp_path: Path
) -> None:
    cli, version = native_schematic_geometry_toolchain
    assert version in {"10.0.5", "10.0.6"}
    rendered_labels: dict[str, tuple[str, ...]] = {}

    for name in ("source-mismatch", "matching-control", "hidden-source-mismatch"):
        source = _FIXTURES / f"{name}.kicad_sch"
        assert hashlib.sha256(source.read_bytes()).hexdigest() == _SOURCE_HASHES[name]
        schematic = tmp_path / source.name
        shutil.copyfile(source, schematic)
        source_text = schematic.read_text(encoding="utf-8")
        if name in {"source-mismatch", "hidden-source-mismatch"}:
            assert '(property "Reference" "U2"' in source_text
        else:
            assert '(property "Reference" "U1"' in source_text

        netlist = tmp_path / f"{name}.xml"
        netlist_result = subprocess.run(
            (
                str(cli),
                "sch",
                "export",
                "netlist",
                "--format",
                "kicadxml",
                "--output",
                str(netlist),
                str(schematic),
            ),
            capture_output=True,
            text=True,
            check=False,
        )
        assert netlist_result.returncode == 0, netlist_result.stderr or netlist_result.stdout
        assert tuple(read_netlist(netlist).components) == ("U1",)

        svg_output = tmp_path / f"{name}-svg"
        svg_result = subprocess.run(
            (
                str(cli),
                "sch",
                "export",
                "svg",
                str(schematic),
                "--output",
                str(svg_output),
            ),
            capture_output=True,
            text=True,
            check=False,
        )
        assert svg_result.returncode == 0, svg_result.stderr or svg_result.stdout
        rendered_labels[name] = _visible_reference_labels(
            svg_output / f"{schematic.stem}.svg"
        )

    assert "U1" in rendered_labels["source-mismatch"]
    assert "U2" not in rendered_labels["source-mismatch"]
    assert "U1" in rendered_labels["matching-control"]
    assert "U2" not in rendered_labels["hidden-source-mismatch"]
