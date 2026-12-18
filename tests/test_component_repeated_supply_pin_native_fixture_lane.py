"""Run source-bound native exports for the repeated supply-pin heuristic."""

from __future__ import annotations

import os
from pathlib import Path
from typing import cast

import pytest

from kicad_tooling.ci_hosted_component_repeated_supply_pin import (
    REPEATED_SUPPLY_PIN_CASES,
    RULE_ID,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.component_power_pin_native_support import component_power_pin_lane_results
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_COMPONENT_REPEATED_SUPPLY_PIN_FIXTURES") != "1",
    reason="native fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_repeated_supply_pin_fault_and_control_are_focused_and_repeatable(
    tmp_path: Path, project: str, version: str
) -> None:
    from kicad_tooling.ci_hosted_component_repeated_supply_pin_lane import (
        repeated_supply_pin_fixture_lane,
    )

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert config.kicad_version == version
    assert config.image == image

    log = HostedLog(root, f"native-repeated-supply-pin-{project}")
    repeated_supply_pin_fixture_lane(root, project=project, image=config.image, log=log)
    results = component_power_pin_lane_results(log, stage_prefix="repeated-supply-pin-fixture")
    native_export = results["repeated-supply-pin-fixture/native-export"]
    assert native_export["status"] == "PASS"
    assert native_export["kicad_version"] == version
    source_hashes = cast(str, native_export["source_hashes"])
    assert tuple(source_hash.split(":", 1)[0] for source_hash in source_hashes.split(",")) == (
        REPEATED_SUPPLY_PIN_CASES
    )
    assert_native_fixture_mounts(root, cast(str, native_export["command_receipt"]))

    fault = results[f"repeated-supply-pin-fixture/{REPEATED_SUPPLY_PIN_CASES[0]}"]
    assert fault["status"] == "PASS"
    assert fault["lint_status"] == "REVIEW"
    assert RULE_ID in cast(str, fault["findings"]).split(",")
    assert fault["kicad_version"] == version
    assert fault["repeatable"] == "true"
    assert fault["normalized_netlist_sha256"] == fault["repeat_normalized_netlist_sha256"]

    control = results[f"repeated-supply-pin-fixture/{REPEATED_SUPPLY_PIN_CASES[1]}"]
    assert control["status"] == "PASS"
    # The fixture explicitly disables unrelated decoupling review.
    assert control["lint_status"] == "PASS"
    assert control["findings"] == "none"
    assert RULE_ID not in cast(str, control["findings"]).split(",")
    assert control["kicad_version"] == version
    assert control["repeatable"] == "true"
    assert control["normalized_netlist_sha256"] == control["repeat_normalized_netlist_sha256"]
