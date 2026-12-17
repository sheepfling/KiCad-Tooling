"""Exact-version native acceptance for named power-pin net-role review."""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo.electrical import selected_config

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]

_EXPECTED_IMAGES = MappingProxyType(
    {
        "controller": "ghcr.io/kicad/kicad:10.0.0@sha256:"
        "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3",
        "raspberry-pi-status-led": "ghcr.io/kicad/kicad:10.0.5@sha256:"
        "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c",
    }
)


def _selected_image(hosted_reference_root: Path, project: str, version: str) -> str:

    config = selected_config(hosted_reference_root, project)
    assert config.kicad_version == version
    assert config.image == _EXPECTED_IMAGES[project]
    return config.image


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_PIN_NET_ROLE_FIXTURES") != "1",
    reason="native power pin-role fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_named_power_pin_fault_and_control_export_repeatably(
    hosted_reference_root: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, power_pin_net_role_fixture_lane

    root = hosted_reference_root
    expected_image = _selected_image(root, project, version)

    log = HostedLog(root, f"native-power-pin-net-role-{project}")
    power_pin_net_role_fixture_lane(root, project=project, image=expected_image, log=log)
    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    passed = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("power-pin-net-role/") and item.get("status") == "PASS"
    }

    assert set(passed) == {
        "power-pin-net-role/native-export",
        "power-pin-net-role/fault",
        "power-pin-net-role/control",
    }
    assert passed["power-pin-net-role/native-export"]["kicad_version"] == version
    assert passed["power-pin-net-role/native-export"]["image"] == expected_image
    fault = passed["power-pin-net-role/fault"]
    control = passed["power-pin-net-role/control"]
    assert fault["lint_status"] == "REVIEW"
    assert fault["findings"] == "U1.1: VDD pin assigned to GND"
    assert control["lint_status"] == "PASS"
    assert control["findings"] == "none"
    for result in (fault, control):
        assert result["kicad_version"] == version
        assert result["image"] == expected_image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        receipt = root / result["command_receipt"]
        assert receipt.is_file()


@pytest.mark.design_lint_rule(rule_id="power.pin_function_net_role_conflict")
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_PIN_NET_ROLE_FIXTURES") != "1",
    reason="native power pin-role fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_return_pin_on_positive_rail_fault_and_control_export_repeatably(
    hosted_reference_root: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, power_pin_net_role_fixture_lane

    root = hosted_reference_root
    expected_image = _selected_image(root, project, version)
    log = HostedLog(root, f"native-return-pin-positive-rail-{project}")
    power_pin_net_role_fixture_lane(
        root,
        project=project,
        image=expected_image,
        log=log,
        cases=("return-positive-fault", "control"),
    )
    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    passed = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("power-pin-net-role/") and item.get("status") == "PASS"
    }

    assert set(passed) == {
        "power-pin-net-role/native-export",
        "power-pin-net-role/return-positive-fault",
        "power-pin-net-role/control",
    }
    fault = passed["power-pin-net-role/return-positive-fault"]
    control = passed["power-pin-net-role/control"]
    assert fault["lint_status"] == "REVIEW"
    assert fault["findings"] == "U1.2: GND pin assigned to +3V3"
    assert fault["finding_rules"] == "power.pin_function_net_role_conflict"
    assert control["lint_status"] == "PASS"
    assert control["findings"] == "none"
    for result in (fault, control):
        assert result["kicad_version"] == version
        assert result["image"] == expected_image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert (root / result["command_receipt"]).is_file()


@pytest.mark.design_lint_rule(rule_id="power.named_supply_pin_on_negative_rail")
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_PIN_NET_ROLE_FIXTURES") != "1",
    reason="native power pin-role fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_named_supply_pin_on_negative_rail_fault_and_control_export_repeatably(
    hosted_reference_root: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, power_pin_net_role_fixture_lane

    root = hosted_reference_root
    expected_image = _selected_image(root, project, version)
    log = HostedLog(root, f"native-negative-power-pin-rail-{project}")
    power_pin_net_role_fixture_lane(
        root,
        project=project,
        image=expected_image,
        log=log,
        cases=("negative-rail-fault", "vminus-rail-fault", "control"),
    )
    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    passed = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("power-pin-net-role/") and item.get("status") == "PASS"
    }

    assert set(passed) == {
        "power-pin-net-role/native-export",
        "power-pin-net-role/negative-rail-fault",
        "power-pin-net-role/vminus-rail-fault",
        "power-pin-net-role/control",
    }
    fault = passed["power-pin-net-role/negative-rail-fault"]
    vminus_fault = passed["power-pin-net-role/vminus-rail-fault"]
    control = passed["power-pin-net-role/control"]
    assert fault["lint_status"] == "REVIEW"
    assert fault["findings"] == "U1.1: VDD pin assigned to -5V"
    assert fault["finding_rules"] == "power.named_supply_pin_on_negative_rail"
    assert vminus_fault["lint_status"] == "REVIEW"
    assert vminus_fault["findings"] == "U1.1: VDD pin assigned to V-"
    assert vminus_fault["finding_rules"] == "power.named_supply_pin_on_negative_rail"
    assert control["lint_status"] == "PASS"
    assert control["findings"] == "none"
    for result in (fault, vminus_fault, control):
        assert result["kicad_version"] == version
        assert result["image"] == expected_image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert (root / result["command_receipt"]).is_file()


@pytest.mark.design_lint_rule(rule_id="power.return_like_net_has_native_power_output")
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_PIN_NET_ROLE_FIXTURES") != "1",
    reason="native power pin-role fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_return_like_net_power_output_fault_and_control_export_repeatably(
    hosted_reference_root: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, power_pin_net_role_fixture_lane

    root = hosted_reference_root
    expected_image = _selected_image(root, project, version)
    log = HostedLog(root, f"native-return-like-power-output-{project}")
    power_pin_net_role_fixture_lane(
        root,
        project=project,
        image=expected_image,
        log=log,
        cases=("return-source-fault", "return-source-control"),
    )
    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    passed = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("power-pin-net-role/") and item.get("status") == "PASS"
    }

    assert set(passed) == {
        "power-pin-net-role/native-export",
        "power-pin-net-role/return-source-fault",
        "power-pin-net-role/return-source-control",
    }
    fault = passed["power-pin-net-role/return-source-fault"]
    control = passed["power-pin-net-role/return-source-control"]
    assert fault["lint_status"] == "REVIEW"
    singleton = "U1.2: power input has no fitted physical peer on GND"
    assert (
        fault["findings"] == f"{singleton};VSS: fitted power output assigned to return-like label"
    )
    assert fault["finding_rules"] == (
        "component.power_input_without_physical_peer,power.return_like_net_has_native_power_output"
    )
    assert control["lint_status"] == "REVIEW"
    assert control["findings"] == singleton
    assert control["finding_rules"] == "component.power_input_without_physical_peer"
    for result in (fault, control):
        assert result["kicad_version"] == version
        assert result["image"] == expected_image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert (root / result["command_receipt"]).is_file()
