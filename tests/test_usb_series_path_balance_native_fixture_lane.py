"""Digest-pinned KiCad acceptance for USB series-path asymmetry."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog, usb_series_path_balance_fixture_lane
from kicad_tooling.hwrepo.electrical import selected_config

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]

_RULE_ID = "bus.usb_data_pair_series_path_asymmetry"


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES") != "1",
    reason="native USB path fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
@pytest.mark.design_lint_rule(rule_id=_RULE_ID)
def test_native_usb_series_path_asymmetry_fault_and_control_repeatably(
    hosted_reference_root: Path,
    project: str,
    version: str,
) -> None:
    expected_images = {
        "controller": "ghcr.io/kicad/kicad:10.0.0@sha256:"
        "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3",
        "raspberry-pi-status-led": "ghcr.io/kicad/kicad:10.0.5@sha256:"
        "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c",
    }
    root = hosted_reference_root
    config = selected_config(root, project)
    assert config.kicad_version == version
    assert config.image == expected_images[project]
    log = HostedLog(root, f"native-usb-series-path-{project}")
    usb_series_path_balance_fixture_lane(root, project=project, image=config.image, log=log)

    events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
    result = next(item for item in events if item.get("stage") == "usb-series-path/fault-control")
    assert result["status"] == "PASS"
    summaries = json.loads(result["findings"])
    fault = json.loads(summaries["one-sided-series-fault"])
    assert fault["subject"] == "J1 / U1: USB 2.0 D+/D- series paths differ (port 1)"
    assert fault["evidence"]["asymmetry_kind"] == ["series_topology"]
    assert summaries["two-sided-series-control"] == "none"
    normalized = json.loads(result["normalized_hashes"])
    assert set(normalized) == {"one-sided-series-fault", "two-sided-series-control"}
