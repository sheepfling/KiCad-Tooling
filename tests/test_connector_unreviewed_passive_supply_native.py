"""Pinned native evidence for passive connector supply pinout coverage."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import (
    HostedLog,
    connector_unreviewed_passive_supply_fixture_lane,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

RULE_ID = "connector.unreviewed_passive_supply_assignment"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned connector native fixtures run in package acceptance",
)
def test_passive_named_supply_fault_and_control_export_on_pinned_native_versions(
    tmp_path: Path,
) -> None:
    for project, version in (
        ("controller", "10.0.0"),
        ("raspberry-pi-status-led", "10.0.5"),
    ):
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
        log = HostedLog(root, f"native-connector-passive-supply-{project}")
        connector_unreviewed_passive_supply_fixture_lane(
            root,
            project=project,
            image=config.image,
            log=log,
        )

        events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
        results = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("connector-passive-supply-fixture/")
        }
        assert set(results) == {
            "connector-passive-supply-fixture/native-export",
            "connector-passive-supply-fixture/fault",
            "connector-passive-supply-fixture/control",
        }
        assert results["connector-passive-supply-fixture/native-export"]["status"] == "PASS"
        for case, finding_count in (("fault", 2), ("control", 0)):
            result = results[f"connector-passive-supply-fixture/{case}"]
            assert result["status"] == "PASS"
            assert result["kicad_version"] == version
            assert result["image"] == PINNED_NATIVE_KICAD_IMAGES[version]
            assert len(result["source_sha256"]) == 64
            assert result["finding_count"] == finding_count
            assert result["repeatable"] == "true"
            assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
