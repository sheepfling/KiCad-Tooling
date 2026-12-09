"""Exact-version native regression for I2C address-pin map coverage."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog, i2c_address_pin_coverage_fixture_lane
from kicad_tooling.hwrepo.electrical import selected_config
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.support import reference_root

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="bus.i2c_unmapped_address_pin"),
]

PROJECT_TOOLCHAINS = (
    pytest.param(
        "controller",
        "10.0.0",
        "ghcr.io/kicad/kicad:10.0.0@sha256:"
        "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3",
        id="controller-kicad-10.0.0",
    ),
    pytest.param(
        "raspberry-pi-status-led",
        "10.0.5",
        "ghcr.io/kicad/kicad:10.0.5@sha256:"
        "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c",
        id="raspberry-pi-status-led-kicad-10.0.5",
    ),
)


@pytest.fixture
def native_project_root(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    shutil.copytree(
        reference_root(),
        root,
        ignore=shutil.ignore_patterns(".git", "build", "__pycache__"),
    )
    return root


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_I2C_ADDRESS_PIN_COVERAGE_FIXTURES") != "1",
    reason="native I2C address-pin fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(("project", "version", "image"), PROJECT_TOOLCHAINS)
def test_native_i2c_partial_and_complete_address_pin_maps_repeat(
    native_project_root: Path,
    project: str,
    version: str,
    image: str,
) -> None:
    config = selected_config(native_project_root, project)
    assert (config.kicad_version, config.image) == (version, image)
    log = HostedLog(native_project_root, f"native-i2c-address-pins-{project}")
    i2c_address_pin_coverage_fixture_lane(
        native_project_root,
        project=project,
        image=image,
        log=log,
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("i2c-address-pin-fixture/")
    }
    assert set(results) == {
        "i2c-address-pin-fixture/native-export",
        "i2c-address-pin-fixture/partial-map",
        "i2c-address-pin-fixture/complete-map",
    }
    for case, expected_findings in (("partial-map", "1"), ("complete-map", "0")):
        result = results[f"i2c-address-pin-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["coverage"] == "COMPLETE"
        assert result["findings"] == expected_findings
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert_native_fixture_mounts(native_project_root, result["command_receipt"])
    assert (
        results["i2c-address-pin-fixture/partial-map"]["source_sha256"]
        == results["i2c-address-pin-fixture/complete-map"]["source_sha256"]
    )
