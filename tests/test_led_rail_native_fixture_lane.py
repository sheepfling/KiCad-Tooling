"""Digest-pinned native acceptance for LED rail and output-path heuristics."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.electrical import selected_config

pytestmark = [
    pytest.mark.component_lint,
    pytest.mark.design_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_LED_RAIL_FIXTURES") != "1",
    reason="native LED rail fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
@pytest.mark.design_lint_rule(rule_id="component.led_directly_across_supply_and_return")
@pytest.mark.design_lint_rule(rule_id="component.led_directly_driven_from_output")
def test_direct_rail_and_output_driven_led_faults_with_series_controls(
    hosted_reference_root: Path, project: str, version: str
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, led_rail_fixture_lane

    root = hosted_reference_root
    expected_images = {
        "controller": "ghcr.io/kicad/kicad:10.0.0@sha256:"
        "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3",
        "raspberry-pi-status-led": "ghcr.io/kicad/kicad:10.0.5@sha256:"
        "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c",
    }
    expected_source_hashes = {
        "direct-rails": "998164b255a1ec4c71a1faf1681366ea0bf3e253cc1a9833d3a6c85b838816b8",
        "series-control": "00d7ab8dc51351f400f5599526304ab4576ced2d9cd9f583f093cb37705456c3",
        "parallel-resistor": "b5fef4b342eccddf9b582ad725ee69aa910b595c92f44042e999c6810459cffd",
        "direct-output": "a71215195b1273c29ebbe318d52d32ba7db568a8cb49476ed34bea0252fbdfb2",
        "series-return-control": "d64eac25b88d7d355e81f8f05001976f15ea989d9b518086499e30e7ef48ba2c",
        "parallel-output-resistor": "1c37d1e6c7a70f460f4525f25c1d0ebe89dd8db0cbe8e17b415a15827a9422a0",
        "custom-direct-output": "2e2d6909d49c5815c5254aea14125ac6243fba0d45307d875c2563d657bc4f7b",
        "custom-series-return-control": "c5a254ead0887da399cd2ace46db4fde8231711abdb602304eac7e1be68ff047",
        "current-sink-output": "86affad528ccdb8019d7f88b0c89abc1583be353f6834e6ff01c0beb2d5f3d17",
        "current-sink-two-channel": "43531d103ffc0b8c905626b879e065ee12fb5a2078aca8fa2cfa67fbe7677f77",
        "current-sink-two-channel-partial-map": "43531d103ffc0b8c905626b879e065ee12fb5a2078aca8fa2cfa67fbe7677f77",
    }
    expected_findings: dict[str, set[str]] = {
        "direct-rails": {"D1: LED directly spans supply and return"},
        "series-control": set(),
        "parallel-resistor": {"D1: LED directly spans supply and return"},
        "direct-output": set(),
        "series-return-control": set(),
        "parallel-output-resistor": set(),
        "custom-direct-output": set(),
        "custom-series-return-control": set(),
        "current-sink-output": set(),
        "current-sink-two-channel": set(),
        "current-sink-two-channel-partial-map": set(),
    }
    expected_output_findings: dict[str, set[str]] = {
        "direct-rails": set(),
        "series-control": set(),
        "parallel-resistor": set(),
        "direct-output": {"D1: LED directly shares an output net and a rail"},
        "series-return-control": set(),
        "parallel-output-resistor": {"D1: LED directly shares an output net and a rail"},
        "custom-direct-output": {"D1: LED directly shares an output net and a rail"},
        "custom-series-return-control": set(),
        "current-sink-output": set(),
        "current-sink-two-channel": set(),
        "current-sink-two-channel-partial-map": {
            "D2: LED directly shares an output net and a rail"
        },
    }
    expected_erc_warning_types = {
        "direct-rails": ("isolated_pin_label", "isolated_pin_label", "lib_symbol_issues"),
        "series-control": (
            "isolated_pin_label",
            "isolated_pin_label",
            "lib_symbol_issues",
            "lib_symbol_issues",
        ),
        "parallel-resistor": ("lib_symbol_issues", "lib_symbol_issues"),
        "direct-output": ("isolated_pin_label", "lib_symbol_issues", "lib_symbol_issues"),
        "series-return-control": (
            "isolated_pin_label",
            "lib_symbol_issues",
            "lib_symbol_issues",
            "lib_symbol_issues",
        ),
        "parallel-output-resistor": (
            "lib_symbol_issues",
            "lib_symbol_issues",
            "lib_symbol_issues",
        ),
    }
    expected_erc_hashes = {
        "10.0.0": {
            "direct-rails": "5e73e5cb0fb526d3a779b80df98577720ac8066313bfb606724abcf8df17645a",
            "series-control": "bc53d468a9d13079eff595159b27ad9cfdf44cbf1cbce8e12bab89af0b4b4609",
            "parallel-resistor": "77e4ac8f43689513667b91dbfcfbfbc386e8eabd35aa60a25220b86db295a2f1",
            "direct-output": "b16b010572e3b1135f48bba0eeb4977707c53822039e9d59e49286353bd6f282",
            "series-return-control": "f18c5e748a8576d0bb7c76bd6d5adbbaf8cc788e443e68686571314202d91e72",
            "parallel-output-resistor": "e518c80d425455998be2c96e4a136fe9d3a5a8dae3132ba3b7ff855b3a1eab34",
        },
        "10.0.5": {
            "direct-rails": "e0bd7bbb682ae8ac7a33212fbdf9dd7b22e4c3746348aa9f19c91021a642c2be",
            "series-control": "d0e32ead20348aa49fb720887726803319597849950017e06dff728f061721b7",
            "parallel-resistor": "d25645031b42133275c4e6c69b03ae7a7bc3a329efa306f5af000418a6539fcf",
            "direct-output": "3924499a73c8af1863255312046afd14249f2e6d6dac0c09c46fadbddec507d6",
            "series-return-control": "bad8c7b45c7ce5d7f977938babafbf2b1c41a4f8926eb2e53fb32d4fa57c3b2d",
            "parallel-output-resistor": "738042afb6084a8d9e2dca979fa19f0e28bd4f631e6a3f3e1375259283a4fc12",
        },
    }
    config = selected_config(root, project)
    assert config.kicad_version == version
    assert config.image == expected_images[project]
    log = HostedLog(root, f"native-led-rail-{project}")
    led_rail_fixture_lane(
        root,
        project=project,
        image=config.image,
        log=log,
    )
    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("led-rail-fixture/")
    }
    assert set(results) == {
        "led-rail-fixture/native-export",
        "led-rail-fixture/direct-rails",
        "led-rail-fixture/series-control",
        "led-rail-fixture/parallel-resistor",
        "led-rail-fixture/direct-output",
        "led-rail-fixture/series-return-control",
        "led-rail-fixture/parallel-output-resistor",
        "led-rail-fixture/custom-direct-output",
        "led-rail-fixture/custom-series-return-control",
        "led-rail-fixture/current-sink-output",
        "led-rail-fixture/current-sink-two-channel",
        "led-rail-fixture/current-sink-two-channel-partial-map",
    }
    assert results["led-rail-fixture/native-export"]["status"] == "PASS"
    for case, warning_types in expected_erc_warning_types.items():
        erc = results[f"led-rail-fixture/{case}"]
        assert erc["erc_status"] == "captured"
        assert erc["erc_error_types"] == "none"
        assert tuple(erc["erc_warning_types"].split(";")) == warning_types
        assert erc["erc_warning_count"] == str(len(warning_types))
        assert erc["erc_normalized_sha256"] == expected_erc_hashes[version][case]
        assert erc["erc_normalized_sha256"] == erc["repeat_erc_normalized_sha256"]
    for case, expected in expected_findings.items():
        result = results[f"led-rail-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == expected_images[project]
        assert (
            set(result["led_rule_findings"].split(";"))
            if result["led_rule_findings"] != "none"
            else set()
        ) == expected
        assert (
            set(result["led_output_rule_findings"].split(";"))
            if result["led_output_rule_findings"] != "none"
            else set()
        ) == expected_output_findings[case]
        assert result["repeatable"] == "true"
        assert result["source_sha256"] == expected_source_hashes[case]
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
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
