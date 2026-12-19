"""Verify case-sensitive net names with both pinned KiCad exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_schematic_net_name_collision_lane import (
    schematic_net_name_collision_fixture_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_NET_NAME_COLLISION_FIXTURES") != "1",
    reason="Pinned native fixture lane",
)
@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_net_name_collision_fault_and_control(
    tmp_path: Path, project: str, version: str
) -> None:
    from tests.component_power_pin_native_support import component_power_pin_lane_results
    from tests.native_fixture_support import assert_native_fixture_mounts
    from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    config = selected_config(root, project)
    assert config.kicad_version == version
    log = HostedLog(root, f"native-net-name-collision-{project}")
    schematic_net_name_collision_fixture_lane(root, project=project, image=image, log=log)
    results = component_power_pin_lane_results(log, stage_prefix="net-name-collision-fixture")
    export = results["net-name-collision-fixture/native-export"]
    assert export["kicad_version"] == version
    receipt = export["command_receipt"]
    assert isinstance(receipt, str)
    assert_native_fixture_mounts(root, receipt)
    for case in ("net-name-collision-fault", "net-name-collision-control"):
        result = results[f"net-name-collision-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["repeatable"] == "true"
