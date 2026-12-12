"""Exact-version native acceptance for duplicate standard-property fixtures."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.design_lint_schematic_property_candidates import (
    schematic_duplicate_footprint_property_candidates,
    schematic_duplicate_value_property_candidates,
    schematic_property_integrity_candidates,
)
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY") != "1",
        reason="set KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY=1 for native geometry tests",
    ),
]

_FIXTURES = Path(__file__).parents[1] / "tests/fixtures/design_lint/duplicate-value-property"
_FOOTPRINT_FIXTURES = (
    Path(__file__).parents[1] / "tests/fixtures/design_lint/duplicate-footprint-property"
)
_METADATA_FIXTURES = (
    Path(__file__).parents[1] / "tests/fixtures/design_lint/duplicate-metadata-property"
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
        reports: list[NetlistContract] = []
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


@pytest.mark.parametrize(
    (
        "property_name",
        "fixture_directory",
        "alternate_text",
        "rule_id",
        "property_text_key",
        "native_property_key",
        "native_matches_key",
    ),
    (
        pytest.param(
            "Value",
            _FIXTURES,
            "Conflicting alternate value",
            "schematic.duplicate_value_property_conflict",
            "value_property_texts",
            "native_netlist_value",
            "native_value_matches_last_property",
            id="value",
        ),
        pytest.param(
            "Footprint",
            _FOOTPRINT_FIXTURES,
            "Synthetic:Alternate_Module",
            "schematic.duplicate_footprint_property_conflict",
            "footprint_property_texts",
            "native_netlist_footprint",
            "native_footprint_matches_last_property",
            id="footprint",
        ),
    ),
)
def test_case_variant_property_name_is_bound_to_repeated_native_export(
    native_schematic_geometry_toolchain: tuple[Path, str],
    tmp_path: Path,
    property_name: str,
    fixture_directory: Path,
    alternate_text: str,
    rule_id: DesignLintRuleId,
    property_text_key: str,
    native_property_key: str,
    native_matches_key: str,
) -> None:
    cli, version = native_schematic_geometry_toolchain
    assert version in {"10.0.5", "10.0.6"}
    fixture = fixture_directory / "fault.kicad_sch"
    original = fixture.read_bytes()
    exact = f'(property "{property_name}" "{alternate_text}"'.encode()
    variant = f'(property "{property_name.lower()}" "{alternate_text}"'.encode()
    assert original.count(exact) == 1
    source = original.replace(exact, variant, 1)

    source_root = tmp_path / "source"
    source_root.mkdir()
    schematic = source_root / "fault.kicad_sch"
    schematic.write_bytes(source)
    relative_source = schematic.relative_to(tmp_path).as_posix()
    source_sha256 = hashlib.sha256(source).hexdigest()
    netlist_paths = (tmp_path / "first.xml", tmp_path / "second.xml")
    reports: list[NetlistContract] = []
    exported_properties: list[str] = []
    for netlist in netlist_paths:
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
        component = ET.parse(netlist).getroot().find("./components/comp")
        assert component is not None
        tag = "value" if property_name == "Value" else "footprint"
        exported_properties.append(component.findtext(tag, default=""))

    assert reports[0] == reports[1]
    assert exported_properties == [alternate_text, alternate_text]
    rule = rule_catalog(rule_id=rule_id).rules[0]
    project_name = "fault" if property_name == "Value" else "footprint-fault"
    if property_name == "Value":
        candidates = schematic_duplicate_value_property_candidates(
            tmp_path,
            relative_source,
            "source",
            project_name,
            {relative_source: source_sha256},
            hashlib.sha256(netlist_paths[0].read_bytes()).hexdigest(),
            version,
            rule.supported_kicad_versions,
            reports[0],
        )
        original_text = "Synthetic identity probe"
    else:
        candidates = schematic_duplicate_footprint_property_candidates(
            tmp_path,
            relative_source,
            "source",
            project_name,
            {relative_source: source_sha256},
            hashlib.sha256(netlist_paths[0].read_bytes()).hexdigest(),
            version,
            rule.supported_kicad_versions,
            reports[0],
        )
        original_text = "Synthetic:Probe_Module"

    assert len(candidates) == 1
    assert candidates[0].evidence[property_text_key] == (original_text, alternate_text)
    assert candidates[0].evidence[native_property_key] == (alternate_text,)
    assert candidates[0].evidence[native_matches_key] == ("true",)


@pytest.mark.parametrize(
    ("rule_id", "property_name", "property_text_key", "alternate_text"),
    (
        pytest.param(
            "schematic.duplicate_datasheet_property_conflict",
            "Datasheet",
            "datasheet_property_texts",
            "https://example.invalid/alternate.pdf",
            marks=pytest.mark.design_lint_rule(
                rule_id="schematic.duplicate_datasheet_property_conflict"
            ),
            id="datasheet",
        ),
        pytest.param(
            "schematic.duplicate_description_property_conflict",
            "Description",
            "description_property_texts",
            "Conflicting alternate description",
            marks=pytest.mark.design_lint_rule(
                rule_id="schematic.duplicate_description_property_conflict"
            ),
            id="description",
        ),
    ),
)
def test_metadata_property_conflicts_and_controls_export_repeatedly(
    native_schematic_geometry_toolchain: tuple[Path, str],
    tmp_path: Path,
    rule_id: DesignLintRuleId,
    property_name: str,
    property_text_key: str,
    alternate_text: str,
) -> None:
    cli, version = native_schematic_geometry_toolchain
    assert version in {"10.0.5", "10.0.6"}

    for fixture_name in ("fault", "control"):
        fixture = _METADATA_FIXTURES / f"{fixture_name}.kicad_sch"
        schematic = tmp_path / f"{fixture_name}.kicad_sch"
        shutil.copyfile(fixture, schematic)
        relative_source = schematic.relative_to(tmp_path).as_posix()
        netlists = (tmp_path / f"{fixture_name}-first.xml", tmp_path / f"{fixture_name}-second.xml")
        reports: list[NetlistContract] = []
        for netlist in netlists:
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
        assert reports[0] == reports[1]

        source_sha256 = hashlib.sha256(schematic.read_bytes()).hexdigest()
        candidates = schematic_property_integrity_candidates(
            tmp_path,
            relative_source,
            ".",
            fixture_name,
            {relative_source: source_sha256},
            hashlib.sha256(netlists[0].read_bytes()).hexdigest(),
            version,
            (),
            reports[0],
        )
        selected = tuple(item for item in candidates if item.rule_id == rule_id)
        if fixture_name == "fault":
            assert len(selected) == 1
            first_text = (
                "https://example.invalid/primary.pdf"
                if property_name == "Datasheet"
                else "Synthetic metadata probe"
            )
            assert selected[0].evidence[property_text_key] == (first_text, alternate_text)
            assert selected[0].evidence[f"native_netlist_{property_name.lower()}"] == (
                "<unavailable>",
            )
        else:
            assert selected == ()
