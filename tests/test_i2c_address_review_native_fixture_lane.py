"""Exact-version native regressions for I2C address review heuristics."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog, i2c_address_review_fixture_lane
from kicad_tooling.hwrepo.electrical import selected_config
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.support import reference_root

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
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
    os.environ.get("KICAD_RUN_NATIVE_I2C_ADDRESS_REVIEW_FIXTURES") != "1",
    reason="native I2C address review fixtures run in the digest-pinned package lane",
)
@pytest.mark.design_lint_rule(rule_id="bus.i2c_address_mismatch")
@pytest.mark.design_lint_rule(rule_id="bus.i2c_address_collision")
@pytest.mark.parametrize(("project", "version", "image"), PROJECT_TOOLCHAINS)
def test_native_i2c_address_faults_and_controls_repeat(
    native_project_root: Path,
    project: str,
    version: str,
    image: str,
) -> None:
    config = selected_config(native_project_root, project)
    assert (config.kicad_version, config.image) == (version, image)
    log = HostedLog(native_project_root, f"native-i2c-address-review-{project}")
    i2c_address_review_fixture_lane(
        native_project_root,
        project=project,
        image=image,
        log=log,
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("i2c-address-review/")
    }
    assert set(results) == {
        "i2c-address-review/native-export",
        "i2c-address-review/collision-fault",
        "i2c-address-review/collision-control",
        "i2c-address-review/mismatch-fault",
        "i2c-address-review/mismatch-control",
    }
    expected = {
        "collision-fault": ("bus.i2c_address_collision", "MAIN: U1, U2 at 0x50"),
        "collision-control": ("none", "none"),
        "mismatch-fault": ("bus.i2c_address_mismatch", "U1 on MAIN: 0x50"),
        "mismatch-control": ("none", "none"),
    }
    for case, (findings, subjects) in expected.items():
        result = results[f"i2c-address-review/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["coverage"] == "COMPLETE"
        assert result["findings"] == findings
        assert result["subjects"] == subjects
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert_native_fixture_mounts(native_project_root, result["command_receipt"])
