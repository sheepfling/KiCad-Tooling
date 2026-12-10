"""Digest-pinned native connector inventory acceptance."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.electrical import selected_config
from tests.support import reference_root

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.slow
@pytest.mark.design_lint_rule(rule_id="connector.footprint_only_unconnected_power_input")
@pytest.mark.design_lint_rule(rule_id="connector.footprint_only_unconnected_power_output")
@pytest.mark.design_lint_rule(rule_id="connector.footprint_only_unconnected_signal_pin")
@pytest.mark.design_lint_rule(rule_id="connector.footprint_only_unconnected_passive_pin")
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="native connector fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_netlist_connector_inventory_candidates_and_explicit_contact_dispositions(
    tmp_path: Path, project: str, version: str
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, connector_inventory_fixture_lane

    root = tmp_path / "acceptance-checkout"
    shutil.copytree(
        reference_root(),
        root,
        ignore=shutil.ignore_patterns(".git", "build", "__pycache__"),
    )
    config = selected_config(root, project)
    assert config.kicad_version == version
    log = HostedLog(root, f"native-connector-inventory-{project}")
    connector_inventory_fixture_lane(root, project=project, image=config.image, log=log)
    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("connector-inventory-fixture/")
    }
    assert set(results) == {
        "connector-inventory-fixture/native-export",
        "connector-inventory-fixture/fault",
        "connector-inventory-fixture/control",
    }
    fault = results["connector-inventory-fixture/fault"]
    control = results["connector-inventory-fixture/control"]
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
    assert fault["recognized_connector_open_passive_inventory_pins"] == "U7.1,U7.2"
    assert control["coverage_status"] == "COMPLETE"
    assert control["candidate_references"] == "BAT1,DS1,JP1,U9"
    assert control["footprint_only_power_input_candidate_pins"] == "none"
    assert control["footprint_only_power_input_footprint"] == "none"
    assert control["footprint_only_power_output_candidate_pins"] == "none"
    assert control["footprint_only_power_output_footprint"] == "none"
    assert control["footprint_only_directional_signal_candidate_pins"] == "none"
    assert control["footprint_only_directional_signal_footprint"] == "none"
    assert control["footprint_only_passive_candidate_pins"] == "none"
    assert control["footprint_only_passive_footprint"] == "none"
    assert control["recognized_connector_open_passive_inventory_pins"] == "none"
    for result in (fault, control):
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert result["coverage_netlist_sha256"] == result["normalized_netlist_sha256"]
        assert re.fullmatch(r"[0-9a-f]{64}", result["coverage_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", result["source_sha256"])
        receipt = root / result["command_receipt"]
        assert receipt.is_file()
        command = json.loads(receipt.read_text())
        mounts = tuple(
            command["argv"][index + 1]
            for index, item in enumerate(command["argv"][:-1])
            if item == "-v"
        )
        assert len(mounts) == 2
        assert sum(item.endswith(":/fixtures:ro") for item in mounts) == 1
        assert sum(item.endswith(":/output:rw") for item in mounts) == 1
