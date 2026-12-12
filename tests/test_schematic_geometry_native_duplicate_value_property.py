"""Exact-version native acceptance for duplicate Value-property fixtures."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_schematic_property_candidates import (
    schematic_duplicate_footprint_property_candidates,
    schematic_duplicate_value_property_candidates,
)
from kicad_tooling.hwrepo.native_report_parsing import read_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.usefixtures("native_schematic_geometry_lane_enabled"),
]

_FIXTURES = Path(__file__).parents[1] / "tests/fixtures/design_lint/duplicate-value-property"
_FOOTPRINT_FIXTURES = (
    Path(__file__).parents[1] / "tests/fixtures/design_lint/duplicate-footprint-property"
)


def test_conflict_and_control_open_in_exact_native_kicad(
    native_schematic_geometry_toolchain: tuple[Path, str], tmp_path: Path
) -> None:
    cli, version = native_schematic_geometry_toolchain
    assert version in {"10.0.5", "10.0.6"}
    exported_values: dict[str, str] = {}
    repo_root = Path(__file__).parents[1]

    for name in ("fault", "control"):
        schematic = tmp_path / f"{name}.kicad_sch"
        shutil.copyfile(_FIXTURES / schematic.name, schematic)
        netlist = tmp_path / f"{name}.xml"
        result = subprocess.run(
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

        assert result.returncode == 0, result.stderr or result.stdout
        components = ET.parse(netlist).getroot().findall("./components/comp")
        assert tuple(item.attrib["ref"] for item in components) == ("U1",)
        exported_values[name] = components[0].findtext("value", default="")
        relative_source = (_FIXTURES / schematic.name).relative_to(repo_root).as_posix()
        source_sha256 = hashlib.sha256(schematic.read_bytes()).hexdigest()
        candidates = schematic_duplicate_value_property_candidates(
            repo_root,
            relative_source,
            _FIXTURES.relative_to(repo_root).as_posix(),
            name,
            {relative_source: source_sha256},
            hashlib.sha256(netlist.read_bytes()).hexdigest(),
            version,
            rule_catalog(rule_id="schematic.duplicate_value_property_conflict")
            .rules[0]
            .supported_kicad_versions,
            read_netlist(netlist),
        )
        if name == "fault":
            assert len(candidates) == 1
            assert candidates[0].evidence["native_netlist_value"] == (
                "Conflicting alternate value",
            )
            assert candidates[0].evidence["native_value_matches_last_property"] == ("true",)
        else:
            assert candidates == ()

    assert exported_values == {
        "fault": "Conflicting alternate value",
        "control": "Synthetic identity probe",
    }


def test_footprint_conflict_and_control_open_in_exact_native_kicad(
    native_schematic_geometry_toolchain: tuple[Path, str], tmp_path: Path
) -> None:
    cli, version = native_schematic_geometry_toolchain
    assert version in {"10.0.5", "10.0.6"}
    repo_root = Path(__file__).parents[1]
    native_footprints: dict[str, str] = {}

    for name in ("fault", "control"):
        schematic = tmp_path / f"footprint-{name}.kicad_sch"
        shutil.copyfile(_FOOTPRINT_FIXTURES / f"{name}.kicad_sch", schematic)
        reports = []
        for repetition in range(2):
            netlist = tmp_path / f"footprint-{name}-{repetition}.xml"
            result = subprocess.run(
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
            assert result.returncode == 0, result.stderr or result.stdout
            reports.append(read_netlist(netlist))
            components = ET.parse(netlist).getroot().findall("./components/comp")
            assert tuple(item.attrib["ref"] for item in components) == ("U1",)
            native_footprints[name] = components[0].findtext("footprint", default="")
        assert reports[0] == reports[1]

        relative_source = (
            (_FOOTPRINT_FIXTURES / f"{name}.kicad_sch").relative_to(repo_root).as_posix()
        )
        source_sha256 = hashlib.sha256(schematic.read_bytes()).hexdigest()
        candidates = schematic_duplicate_footprint_property_candidates(
            repo_root,
            relative_source,
            _FOOTPRINT_FIXTURES.relative_to(repo_root).as_posix(),
            f"footprint-{name}",
            {relative_source: source_sha256},
            hashlib.sha256((tmp_path / f"footprint-{name}-0.xml").read_bytes()).hexdigest(),
            version,
            rule_catalog(rule_id="schematic.duplicate_footprint_property_conflict")
            .rules[0]
            .supported_kicad_versions,
            reports[0],
        )
        if name == "fault":
            assert len(candidates) == 1
            assert candidates[0].evidence["footprint_property_texts"] == (
                "Synthetic:Probe_Module",
                "Synthetic:Alternate_Module",
            )
            assert candidates[0].evidence["native_netlist_footprint"] == (
                "Synthetic:Alternate_Module",
            )
            assert candidates[0].evidence["native_footprint_matches_last_property"] == ("true",)
        else:
            assert candidates == ()

    assert native_footprints == {
        "fault": "Synthetic:Alternate_Module",
        "control": "Synthetic:Probe_Module",
    }
