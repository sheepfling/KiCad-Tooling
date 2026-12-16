"""Native IC decoupling coverage on pinned multi-supply fixtures."""

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_component_same_voltage_power_inputs_lane import (
    same_voltage_power_input_fixture_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="power.ic_decoupling_pin_unreviewed"),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_COMPONENT_SAME_VOLTAGE_POWER_INPUT_FIXTURES") != "1",
    reason="Runs in the pinned native multi-supply fixture lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_ic_decoupling_coverage(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    project = "controller" if version == "10.0.0" else "raspberry-pi-status-led"
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    config = selected_config(root, project)
    assert config.image == image
    same_voltage_power_input_fixture_lane(
        root, project=project, image=image, log=HostedLog(root, "native-ic-coverage")
    )
