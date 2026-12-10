"""Synthetic orchestration checks for pinned connector-inventory netlist exports."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from kicad_tooling.ci_hosted import HostedLog, connector_inventory_fixture_lane
from kicad_tooling.ci_hosted_connector_inventory import (
    _CONNECTOR_INVENTORY_FIXTURE_SOURCE_HASHES,
)
from kicad_tooling.hwrepo.models import CommandEvidence, ComponentContract, NetlistContract

pytestmark = [
    pytest.mark.connector_lint,
    pytest.mark.design_lint,
]


def test_connector_inventory_fixture_sources_match_reviewed_hashes() -> None:
    fixture_root = (
        Path(__file__).resolve().parent / "fixtures/design_lint/connector-inventory-native"
    )
    actual = {
        case: hashlib.sha256((fixture_root / f"{case}.kicad_sch").read_bytes()).hexdigest()
        for case in ("fault", "control")
    }

    assert actual == dict(_CONNECTOR_INVENTORY_FIXTURE_SOURCE_HASHES)


def test_pinned_export_detects_footprint_candidates_and_explicit_contact_controls(
    tmp_path: Path,
) -> None:
    root = tmp_path
    image = "fixture.invalid/kicad@sha256:" + "b" * 64
    config = SimpleNamespace(image=image, kicad_version="10.0.0")
    observed = {
        "fault": NetlistContract(
            components={
                "A7": ComponentContract(
                    value="Synthetic external port",
                    footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
                ),
                "A8": ComponentContract(
                    value="Synthetic terminal block",
                    footprint=(
                        "TerminalBlock_Phoenix:"
                        "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"
                    ),
                ),
                "A9": ComponentContract(
                    value="Synthetic directional port",
                    footprint=("Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"),
                ),
                "BAT1": ComponentContract(
                    value="Synthetic battery holder",
                    footprint="Battery:BatteryHolder_Keystone_3034_1x20mm",
                ),
                "DS1": ComponentContract(value="Synthetic display", footprint="Display:AG12864E"),
                "JP1": ComponentContract(
                    value="Synthetic jumper",
                    footprint="Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm",
                ),
                "U9": ComponentContract(
                    value="Synthetic socket",
                    footprint=(
                        "Socket:DIP_Socket-14_W4.3mm_W5.08mm_W7.62mm_W10.16mm_"
                        "W10.9mm_3M_214-3339-00-0602J"
                    ),
                ),
                "U7": ComponentContract(value="Conn_01x02", footprint=""),
                "U8": ComponentContract(
                    value="TestPoint_Alt",
                    footprint="TestPoint:TestPoint_Pad_D1.0mm",
                ),
            },
            nets={"SYNTHETIC_CONTROL": ("A8.1",)},
            component_symbols={
                "U7": "Connector_Generic:Conn_01x02",
                "U8": "Connector:TestPoint_Alt",
                "A7": "Vendor:ExternalPort",
                "A8": "Vendor:ExternalPort",
                "A9": "Vendor:DirectionalPort",
                "BAT1": "Vendor:ExternalPort",
                "DS1": "Vendor:ExternalPort",
                "JP1": "Vendor:ExternalPort",
                "U9": "Vendor:ExternalPort",
            },
            pin_functions={
                "U7.1": "Pin_1",
                "U7.2": "Pin_2",
                "A7.1": "Pin_1",
                "A7.2": "Pin_2",
                "A8.1": "Pin_1",
                "A9.1": "Pin_1",
                "A9.2": "Pin_2",
                "A9.3": "Pin_3",
            },
            pin_electrical_types={
                "U7.1": "passive",
                "U7.2": "passive",
                "A7.1": "power_in",
                "A7.2": "power_out",
                "A8.1": "power_in",
                "A9.1": "input",
                "A9.2": "bidirectional",
                "A9.3": "passive",
            },
            component_pin_numbers={
                "U7": ("1", "2"),
                "A7": ("1", "2"),
                "A8": ("1", "2"),
                "A9": ("1", "2", "3"),
                "BAT1": ("1", "2"),
                "DS1": ("1", "2"),
                "JP1": ("1", "2"),
                "U9": ("1", "2"),
            },
        ),
        "control": NetlistContract(
            components={
                "U8": ComponentContract(
                    value="TestPoint_Alt",
                    footprint="TestPoint:TestPoint_Pad_D1.0mm",
                ),
                "BAT1": ComponentContract(
                    value="Synthetic battery holder",
                    footprint="Battery:BatteryHolder_Keystone_3034_1x20mm",
                ),
                "DS1": ComponentContract(value="Synthetic display", footprint="Display:AG12864E"),
                "JP1": ComponentContract(
                    value="Synthetic jumper",
                    footprint="Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm",
                ),
                "U9": ComponentContract(
                    value="Synthetic socket",
                    footprint=(
                        "Socket:DIP_Socket-14_W4.3mm_W5.08mm_W7.62mm_W10.16mm_"
                        "W10.9mm_3M_214-3339-00-0602J"
                    ),
                ),
            },
            nets={},
            component_symbols={
                "U8": "Connector:TestPoint_Alt",
                "BAT1": "Vendor:ExternalPort",
                "DS1": "Vendor:ExternalPort",
                "JP1": "Vendor:ExternalPort",
                "U9": "Vendor:ExternalPort",
            },
            component_pin_numbers={
                reference: ("1", "2") for reference in ("BAT1", "DS1", "JP1", "U9")
            },
        ),
    }

    def fake_run_command(root: Path, argv: tuple[str, ...], timeout: int) -> CommandEvidence:
        assert root == tmp_path.resolve()
        assert timeout == 600
        assert "--network" in argv
        assert argv[argv.index("--network") + 1] == "none"
        assert "--read-only" in argv
        assert argv[argv.index("--entrypoint") + 1] == "/bin/sh"
        assert argv[argv.index("--platform") + 1] == "linux/amd64"
        assert image in argv
        script = argv[-1]
        assert 'test "$actual" = "10.0.0"' in script
        assert "kicad-cli sch export netlist" in script
        assert "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal.kicad_mod" in script
        assert "BatteryHolder_Keystone_3034_1x20mm.kicad_mod" in script
        assert "Display.pretty/AG12864E.kicad_mod" in script
        assert "SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm.kicad_mod" in script
        assert "DIP_Socket-14_W4.3mm_W5.08mm_W7.62mm_W10.16mm_W10.9mm_" in script

        mounts = tuple(argv[index + 1] for index, item in enumerate(argv[:-1]) if item == "-v")
        assert len(mounts) == 2
        source_mount = next(item for item in mounts if item.endswith(":/fixtures:ro"))
        output_mount = next(item for item in mounts if item.endswith(":/output:rw"))
        source_directory = Path(source_mount.removesuffix(":/fixtures:ro"))
        output_directory = Path(output_mount.removesuffix(":/output:rw"))
        assert {item.name for item in source_directory.iterdir()} == {
            "fault.kicad_sch",
            "control.kicad_sch",
        }
        for case in ("fault", "control"):
            for run in ("first", "repeat"):
                (output_directory / f"{case}.{run}.netlist.xml").write_text(
                    f"synthetic {case} netlist export {run}\n",
                    encoding="utf-8",
                )
        return CommandEvidence(
            argv=argv,
            started_utc="2026-09-30T00:00:00+00:00",
            returncode=0,
            stdout="kicad_version=10.0.0\n",
        )

    def fake_read_netlist(path: Path) -> NetlistContract:
        case = path.name.split(".", 1)[0]
        return observed[case]

    log = HostedLog(root, "connector-inventory")
    with (
        patch("kicad_tooling.ci_hosted_connector_inventory.selected_config", return_value=config),
        patch(
            "kicad_tooling.ci_hosted_connector_inventory.run_command", side_effect=fake_run_command
        ),
        patch(
            "kicad_tooling.ci_hosted_connector_inventory.read_netlist",
            side_effect=fake_read_netlist,
        ),
    ):
        connector_inventory_fixture_lane(
            root,
            project="synthetic-project",
            image=image,
            log=log,
        )

    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("connector-inventory-fixture/")
    }
    fault = results["connector-inventory-fixture/fault"]
    control = results["connector-inventory-fixture/control"]
    assert fault["status"] == "PASS"
    assert fault["coverage_status"] == "UNDECLARED"
    assert fault["candidate_references"] == "A7,A8,A9,BAT1,DS1,JP1,U7,U9"
    assert fault["footprint_only_power_input_candidate_pins"] == "A7.1"
    assert fault["footprint_only_power_input_footprint"] == (
        "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
    )
    assert fault["footprint_only_power_output_candidate_pins"] == "A7.2"
    assert fault["footprint_only_power_output_footprint"] == (
        "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
    )
    assert fault["footprint_only_directional_signal_candidate_pins"] == "A9.1,A9.2"
    assert fault["footprint_only_directional_signal_footprint"] == (
        "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
    )
    assert fault["footprint_only_passive_candidate_pins"] == "A9.3"
    assert fault["footprint_only_passive_footprint"] == (
        "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
    )
    assert control["status"] == "PASS"
    assert control["coverage_status"] == "COMPLETE"
    assert control["candidate_references"] == "BAT1,DS1,JP1,U9"
    assert control["footprint_only_power_output_candidate_pins"] == "none"
    assert control["footprint_only_directional_signal_candidate_pins"] == "none"
    assert control["footprint_only_passive_candidate_pins"] == "none"
    assert fault["normalized_netlist_sha256"] == fault["repeat_normalized_netlist_sha256"]
    assert control["normalized_netlist_sha256"] == control["repeat_normalized_netlist_sha256"]
    assert (root / fault["command_receipt"]).is_file()
    export = results["connector-inventory-fixture/native-export"]
    assert export["status"] == "PASS"
    assert export["kicad_version"] == "10.0.0"
