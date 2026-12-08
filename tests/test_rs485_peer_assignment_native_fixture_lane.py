"""Exact-version native acceptance for RS-485 peer A/B assignments."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog, rs485_peer_assignment_native_fixture_lane
from kicad_tooling.hwrepo.electrical import selected_config
from tests.hosted_ci_support import copy_reference_checkout
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.pcb_native_fixture_support import NATIVE_KICAD_PROJECTS, lane_event

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

RULE_ID = "bus.rs485_peer_assignment_divergence"


@pytest.fixture
def native_project_root(tmp_path: Path) -> Path:
    return copy_reference_checkout(tmp_path / "project")


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_RS485_PEER_ASSIGNMENT_FIXTURES") != "1",
    reason="native RS-485 peer assignment fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(("project", "version"), NATIVE_KICAD_PROJECTS)
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_rs485_peer_assignment_fault_and_control(
    native_project_root: Path, project: str, version: str
) -> None:
    config = selected_config(native_project_root, project)
    assert config.kicad_version == version
    log = HostedLog(native_project_root, f"native-rs485-peer-assignment-{project}")
    rs485_peer_assignment_native_fixture_lane(
        native_project_root,
        project=project,
        image=config.image,
        log=log,
    )

    native = lane_event(log, "rs485-peer-assignment-fixture/native-export", status="PASS")
    assert native["kicad_version"] == version
    assert native["repeatable"] == "true"
    expected = {
        "line-control": "0",
        "line-fault": "1",
    }
    for case, candidate_count in expected.items():
        result = lane_event(log, f"rs485-peer-assignment-fixture/{case}", status="PASS")
        assert result["kicad_version"] == version
        assert result["lint_candidate_count"] == candidate_count
        assert result["erc_errors"] == "0"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert result["normalized_erc_sha256"] == result["repeat_normalized_erc_sha256"]
        assert_native_fixture_mounts(native_project_root, result["command_receipt"])
