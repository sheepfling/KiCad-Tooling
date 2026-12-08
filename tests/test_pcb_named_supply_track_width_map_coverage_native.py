"""Digest-pinned native netlists for named-supply width-map coverage."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.pcb_named_return_track_width_coverage import (
    named_return_net_track_width_map_candidates,
)
from kicad_tooling.hwrepo.pcb_named_supply_track_width_coverage import (
    RULE_ID,
    named_supply_net_track_width_map_candidates,
)
from kicad_tooling.hwrepo.pcb_power_pin_track_width_coverage import (
    power_pin_net_track_width_map_candidates,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.design_lint_fixtures.pcb_power_pin_track_width import power_track_width_map
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.design_lint_rule(rule_id="pcb.named_return_net_track_width_map_coverage"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_NAMED_SUPPLY_WIDTH_MAP_FIXTURES") != "1"
        and os.environ.get("KICAD_RUN_NATIVE_NAMED_RETURN_WIDTH_MAP_FIXTURES") != "1",
        reason="named-rail width-map fixtures use digest-pinned KiCad 10 images",
    ),
]

FIXTURE_DIR = (
    Path(__file__).resolve().parent / "fixtures/design_lint/generic-connector-passive-supply"
)
FIXTURE = FIXTURE_DIR / "fault.kicad_sch"
EXPECTED_SOURCE_SHA256 = "c08e9d0d85f63e02cc7850fe428ebf29b700469abfe508d417dadbd338ccc245"


def test_passive_connector_supply_net_needs_width_map_review(tmp_path: Path) -> None:
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == EXPECTED_SOURCE_SHA256
    fixture_dir = tmp_path / "fixtures"
    output_dir = tmp_path / "outputs"
    fixture_dir.mkdir()
    output_dir.mkdir()
    source = fixture_dir / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())

    for version, image in PINNED_NATIVE_KICAD_IMAGES.items():
        first = output_dir / f"{version}.first.netlist.xml"
        repeat = output_dir / f"{version}.repeat.netlist.xml"
        for output in (first, repeat):
            command = execute_kicad_cli(
                image,
                (
                    "kicad-cli",
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadxml",
                    "--output",
                    str(output),
                    str(source),
                ),
                tmp_path,
                home_directory=f"named-supply-width-{version}-{output.stem}",
                fixture_directory=fixture_dir,
                output_directory=output_dir,
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            assert output.is_file()

        observed = read_netlist(first)
        assert observed == read_netlist(repeat)
        assert observed.nets["+5V"] == ("J1.1", "J2.1")
        assert observed.pin_electrical_types["J1.1"] == "passive"
        assert all(
            pin_type not in {"power_in", "power_out"}
            for pin_type in observed.pin_electrical_types.values()
        )

        fault = named_supply_net_track_width_map_candidates(
            observed, ProjectKind.PCB, None, "b" * 64
        )
        mapped_control = named_supply_net_track_width_map_candidates(
            observed, ProjectKind.PCB, power_track_width_map("+5V"), "b" * 64
        )
        return_fault = named_return_net_track_width_map_candidates(
            observed, ProjectKind.PCB, None, "b" * 64
        )
        return_mapped_control = named_return_net_track_width_map_candidates(
            observed, ProjectKind.PCB, power_track_width_map("GND"), "b" * 64
        )
        return_board_control = named_return_net_track_width_map_candidates(
            observed, ProjectKind.PCB, power_track_width_map("*"), "b" * 64
        )
        assert tuple(item.evidence["net"] for item in fault) == (("+5V",),)
        assert (
            power_pin_net_track_width_map_candidates(observed, ProjectKind.PCB, None, "b" * 64)
            == ()
        )
        assert mapped_control == ()
        assert tuple(item.evidence["net"] for item in return_fault) == (("GND",),)
        assert return_fault[0].evidence["assigned_pins"] == ("J1.2", "J2.2")
        assert return_mapped_control == ()
        assert return_board_control == ()
