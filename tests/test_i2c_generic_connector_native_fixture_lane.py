"""Digest-pinned native exports for generic I2C connector review."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_generic_connector_pair_lane import (
    GENERIC_CONNECTOR_PAIR_TOOLCHAINS,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config

RULE_ID = "bus.i2c_generic_connector_pair_review"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]

PROJECT_TOOLCHAINS = tuple(
    pytest.param(project, version, image, id=f"{project}-kicad-{version}")
    for project, version, image in GENERIC_CONNECTOR_PAIR_TOOLCHAINS
)


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_I2C_GENERIC_CONNECTOR_FIXTURES") != "1",
    reason="native I2C generic-connector fixtures run in the digest-pinned interface lane",
)
@pytest.mark.parametrize(("project", "version", "image"), PROJECT_TOOLCHAINS)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_generic_connector_fault_and_named_control(
    hosted_reference_root: Path, project: str, version: str, image: str
) -> None:
    from kicad_tooling.ci_hosted_i2c_generic_connector_lane import (
        i2c_generic_connector_fixture_lane,
    )

    root = hosted_reference_root
    config = selected_config(root, project)
    assert (config.kicad_version, config.image) == (version, image)
    log = HostedLog(root, f"native-i2c-generic-connector-{project}")
    i2c_generic_connector_fixture_lane(root, project=project, image=config.image, log=log)
    results = {
        item["stage"]: item
        for item in (
            json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
        )
        if item.get("stage", "").startswith("i2c-generic-connector-fixture/")
    }

    assert set(results) == {
        "i2c-generic-connector-fixture/fault",
        "i2c-generic-connector-fixture/control",
    }
    assert results["i2c-generic-connector-fixture/fault"]["finding_count"] == 1
    assert results["i2c-generic-connector-fixture/control"]["finding_count"] == 0
    for result in results.values():
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
