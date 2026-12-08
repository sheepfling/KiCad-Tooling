"""Exact-version native fixture lane for NC-named pin assignments."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_component_nc_pin_assignment import (
    component_nc_pin_assignment_fixture_lane,
)
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="component.nc_named_pin_assigned"),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_COMPONENT_PEER_PIN_FIXTURES") != "1",
    reason="pinned native component pin fixtures run in scoped acceptance",
)
def test_native_nc_pin_fault_and_control_repeat_on_exact_kicad_versions(tmp_path: Path) -> None:
    fixture_root = (
        Path(__file__).resolve().parent / "fixtures/design_lint/component-nc-pin-assigned-native"
    )
    assert digest(fixture_root / "control.kicad_sch") == (
        "2cfa86e93100508e38c0560313179c5a14170e2642ec7e4317ee75154590deb8"
    )
    assert digest(fixture_root / "fault.kicad_sch") == (
        "81ff9fceeac308fd064248040cadbbbcf551bd8b519644dad4eb310a9a38c486"
    )
    expected_versions = {"controller": "10.0.0", "raspberry-pi-status-led": "10.0.5"}
    for project, version in expected_versions.items():
        root, _ = synthetic_design_lint_project(
            tmp_path / project,
            DesignLintPolicy(),
            project_id=project,
            kicad_version=version,
            image=PINNED_NATIVE_KICAD_IMAGES[version],
        )
        config = selected_config(root, project)
        assert config.kicad_version == version
        assert config.image == PINNED_NATIVE_KICAD_IMAGES[version]
        log = HostedLog(root, f"native-nc-pin-{project}")
        component_nc_pin_assignment_fixture_lane(root, project=project, image=config.image, log=log)

        events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
        lane = "component-nc-pin-assignment-fixture"
        results = {
            item["stage"]: item for item in events if item.get("stage", "").startswith(f"{lane}/")
        }
        assert set(results) == {
            f"{lane}/native-export",
            f"{lane}/fault",
            f"{lane}/control",
        }
        assert results[f"{lane}/native-export"]["status"] == "PASS"
        assert results[f"{lane}/native-export"]["kicad_version"] == version
        for case, count in (("fault", 1), ("control", 0)):
            result = results[f"{lane}/{case}"]
            assert result["status"] == "PASS"
            assert result["finding_count"] == count
            assert result["repeatable"] == "true"
            assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
            assert result["native_erc_nc_pin_violation"] == "false"
            assert result["native_erc_repeatable"] == "true"
            assert result["incremental_detection_over_erc"] == (
                "true" if case == "fault" else "not-applicable"
            )
