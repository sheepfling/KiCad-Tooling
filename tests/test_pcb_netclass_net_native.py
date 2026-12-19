"""Verify exact net-class assignment names against pinned KiCad exports."""

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_pcb_netclass_net import pcb_netclass_net_native_lane
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_assignment_net_unobserved"),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_PCB_NETCLASS_NET") != "1",
    reason="Pinned native net-class acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_netclass_net_fault_and_control(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), kicad_version=version, image=image
    )
    log = HostedLog(root, f"netclass-net-{version}")
    pcb_netclass_net_native_lane(root, project="controller", image=image, log=log)
    events = [json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()]
    results = {event["stage"]: event for event in events}
    for case, count in (("control", 0), ("fault", 1)):
        result = results[f"netclass-net/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["finding_count"] == count
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert_native_fixture_mounts(root, result["command_receipt"])
