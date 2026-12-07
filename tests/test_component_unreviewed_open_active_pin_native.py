"""Exact-version KiCad lane for open named active IC-pin review."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_component_unreviewed_open_active_pin import (
    component_unreviewed_open_active_pin_fixture_lane,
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
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_COMPONENT_PEER_PIN_FIXTURES") != "1",
    reason="pinned native component fixtures run in scoped acceptance",
)
def test_native_fault_and_control_repeat_on_exact_kicad_versions(tmp_path: Path) -> None:
    fixture_root = (
        Path(__file__).resolve().parent / "fixtures/design_lint/component-open-active-pin-native"
    )
    assert digest(fixture_root / "control.kicad_sch") == (
        "7bffa34d78b42b9a033633ef6a789a990b9b14cde155397778a2d699203205d3"
    )
    assert digest(fixture_root / "fault.kicad_sch") == (
        "67a14c4df0f547b196b89891d0ae15ef01c9f5bd065fc972a3a84e8cc7fce3f1"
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
        log = HostedLog(root, f"native-open-active-pin-{project}")
        component_unreviewed_open_active_pin_fixture_lane(
            root, project=project, image=config.image, log=log
        )

        events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
        lane = "component-unreviewed-open-active-pin-fixture"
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
            assert result["native_erc_pin_not_connected"] == str(case == "fault").lower()
            assert result["native_erc_repeatable"] == "true"
            assert result["incremental_detection_over_erc"] == "false"
