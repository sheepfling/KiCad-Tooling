"""Saved mapped USB reports retain and replay their exact rule inputs."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_mapped_topology_models import (
    DesignLintMappedCheckRun,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.usb_data_path_models import (
    UsbDataPathMap,
    usb_data_path_map_sha256,
)
from kicad_tooling.hwrepo.usb_data_path_report_source_models import (
    UsbDataPathCandidateReportSourceScan,
)
from tests.usb_data_path_support import (
    usb_inline_component_map,
    usb_inline_component_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.usb_data_path_mismatch"


def _report(
    *,
    fault: str | None = None,
    include_digest: bool = True,
    configured: bool = True,
) -> DesignLintReport:
    observed = usb_inline_component_netlist(fault=fault)
    digest = hashlib.sha256(observed.model_dump_json().encode()).hexdigest()
    project_id = "synthetic-usb-data-path-report-route"
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id=project_id,
        observed=observed,
        netlist_sha256=digest if include_digest else None,
    )
    policy = (
        DesignLintPolicy(usb_data_path_map=usb_inline_component_map())
        if configured
        else DesignLintPolicy()
    )
    return evaluate(project_id, coach, policy)


def _usb_run(report: DesignLintReport) -> DesignLintMappedCheckRun:
    return next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_report_retains_map_and_netlist_and_replays_the_same_candidates() -> None:
    report = _report(fault="wrong-positive-input-net")
    run = _usb_run(report)
    source_scan = run.usb_data_path_candidate_source_scan

    assert run.status == "EVALUATED"
    assert isinstance(source_scan, UsbDataPathCandidateReportSourceScan)
    assert source_scan.authored_map == usb_inline_component_map()
    assert source_scan.observed_netlist == usb_inline_component_netlist(
        fault="wrong-positive-input-net"
    )
    assert source_scan.map_sha256 == run.map_sha256
    assert source_scan.netlist_sha256 == report.netlist_sha256
    assert source_scan.requirement_count == run.requirement_count
    assert run.finding_count == sum(item.rule_id == RULE_ID for item in report.findings)

    restored = DesignLintReport.model_validate_json(report.model_dump_json())
    assert restored == report
    assert restored.schema_version == "60"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_configured_empty_and_unconfigured_usb_scans_remain_distinct() -> None:
    configured = _report()
    configured_run = _usb_run(configured)
    configured_scan = configured_run.usb_data_path_candidate_source_scan
    assert configured_run.status == "EVALUATED"
    assert isinstance(configured_scan, UsbDataPathCandidateReportSourceScan)
    assert not any(item.rule_id == RULE_ID for item in configured.findings)
    assert configured_scan.authored_map == usb_inline_component_map()

    unconfigured = _report(configured=False)
    unconfigured_run = _usb_run(unconfigured)
    assert unconfigured_run.status == "NOT_CONFIGURED"
    assert unconfigured_run.usb_data_path_candidate_source_scan is None


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_blocked_usb_run_keeps_available_observation() -> None:
    report = _report(fault="wrong-positive-input-net", include_digest=False)
    run = _usb_run(report)
    source_scan = run.usb_data_path_candidate_source_scan

    assert report.status == "BLOCKED"
    assert run.status == "BLOCKED"
    assert isinstance(source_scan, UsbDataPathCandidateReportSourceScan)
    assert source_scan.observed_netlist == usb_inline_component_netlist(
        fault="wrong-positive-input-net"
    )
    assert source_scan.netlist_sha256 is None


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_schema_54_requires_usb_source_and_schema_53_remains_readable() -> None:
    report = _report(fault="wrong-positive-input-net")
    payload = report.model_dump(mode="python")
    run = next(item for item in payload["mapped_check_runs"] if item["rule_id"] == RULE_ID)
    run["usb_data_path_candidate_source_scan"] = None
    with pytest.raises(ValueError, match="schema v54 requires USB data-path source rows"):
        DesignLintReport.model_validate(payload)

    payload["schema_version"] = "53"
    payload.pop("protocol_candidate_source_scan", None)
    run.pop("usb_data_path_candidate_source_scan")
    restored = DesignLintReport.model_validate(payload)
    assert restored.schema_version == "53"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_same_count_map_tampering_cannot_preserve_saved_findings() -> None:
    report = _report(fault="wrong-positive-input-net")
    payload = report.model_dump(mode="python")
    run = next(item for item in payload["mapped_check_runs"] if item["rule_id"] == RULE_ID)
    source_scan = run["usb_data_path_candidate_source_scan"]
    count = run["finding_count"]

    source_scan["authored_map"]["basis"] += " Changed after evaluation."
    changed_map = UsbDataPathMap.model_validate(source_scan["authored_map"])
    changed_digest = usb_data_path_map_sha256(changed_map)
    assert changed_digest is not None
    source_scan["map_sha256"] = changed_digest
    run["map_sha256"] = changed_digest
    assert run["finding_count"] == count

    with pytest.raises(ValueError, match="USB data-path findings must match retained source rows"):
        DesignLintReport.model_validate(payload)
