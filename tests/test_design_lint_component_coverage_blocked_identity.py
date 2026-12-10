"""Blocked lint reports retain the stale source identity they were given."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.i2c_address_models import I2cAddressCoverageReport
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]

_REPORT_NETLIST_HASH = "a" * 64
_STALE_NETLIST_HASH = "b" * 64


def test_blocked_component_coverage_retains_its_original_netlist_identity() -> None:
    blocked = I2cAddressCoverageReport(
        status="BLOCKED",
        netlist_sha256=_STALE_NETLIST_HASH,
        issue="The supplied coverage uses an earlier native netlist",
    )

    report = DesignLintReport.model_validate(
        {
            "status": "BLOCKED",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "i2c_address_coverage": blocked,
            "issues": (blocked.issue,),
        }
    )

    assert report.i2c_address_coverage.status == "BLOCKED"
    assert report.i2c_address_coverage.netlist_sha256 == _STALE_NETLIST_HASH


def test_blocked_heuristic_coverage_retains_stale_netlist_identity() -> None:
    issue = "Coverage was produced from an earlier native netlist"
    report = DesignLintReport.model_validate(
        {
            "status": "BLOCKED",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "control_input_bias_coverage": ControlInputBiasHeuristicCoverage(
                status="BLOCKED", netlist_sha256=_STALE_NETLIST_HASH, issue=issue
            ),
            "i2c_pullup_heuristic_coverage": I2cPullupHeuristicCoverage(
                status="BLOCKED", netlist_sha256=_STALE_NETLIST_HASH, issue=issue
            ),
            "issues": (issue,),
        }
    )

    assert report.control_input_bias_coverage.netlist_sha256 == _STALE_NETLIST_HASH
    assert report.i2c_pullup_heuristic_coverage.netlist_sha256 == _STALE_NETLIST_HASH
