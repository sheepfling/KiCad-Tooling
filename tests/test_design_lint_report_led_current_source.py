"""Saved mapped LED reports retain and replay their exact rule inputs."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.led_current_range_report_source_models import (
    LedCurrentRangeCandidateReportSourceScan,
)
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.design_lint_fixtures.led_current import led_current_map, led_current_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "component.mapped_led_current_range_mismatch"


def _report(*, resistor_value: str = "470R", include_digest: bool = True) -> DesignLintReport:
    observed = led_current_netlist(resistor_value=resistor_value)
    digest = hashlib.sha256(observed.model_dump_json().encode()).hexdigest()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-led-current-report-route",
        observed=observed,
        netlist_sha256=digest if include_digest else None,
    )
    return evaluate(
        coach.project_id,
        coach,
        DesignLintPolicy(led_current_map=led_current_map()),
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_report_retains_the_authored_map_and_exact_netlist_route() -> None:
    report = _report(resistor_value="100R")
    scan = report.led_current_range_candidate_source_scan

    assert isinstance(scan, LedCurrentRangeCandidateReportSourceScan)
    assert scan.led_map == led_current_map()
    assert scan.observed_netlist == led_current_netlist(resistor_value="100R")
    assert scan.map_sha256
    assert scan.netlist_sha256 == report.netlist_sha256
    assert scan.requirement_count == len(scan.led_map.leds)
    restored = DesignLintReport.model_validate_json(report.model_dump_json())
    assert restored == report
    assert restored.schema_version == "60"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_configured_empty_and_unconfigured_led_scans_keep_distinct_routes() -> None:
    configured = _report()
    scan = configured.led_current_range_candidate_source_scan
    assert isinstance(scan, LedCurrentRangeCandidateReportSourceScan)
    assert scan.observed_netlist is not None
    assert not any(item.rule_id == RULE_ID for item in configured.findings)

    observed = led_current_netlist()
    digest = hashlib.sha256(observed.model_dump_json().encode()).hexdigest()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-led-current-report-route-unconfigured",
        observed=observed,
        netlist_sha256=digest,
    )
    unconfigured = evaluate(coach.project_id, coach, DesignLintPolicy())
    assert unconfigured.led_current_range_candidate_source_scan is None


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_current_schema_requires_the_source_route_and_legacy_schema_remains_readable() -> None:
    report = _report(resistor_value="100R")
    payload = report.model_dump(mode="python")
    payload["led_current_range_candidate_source_scan"] = None
    with pytest.raises(ValueError, match="schema v53 requires LED current source rows"):
        DesignLintReport.model_validate(payload)

    payload["schema_version"] = "52"
    payload.pop("protocol_candidate_source_scan", None)
    del payload["led_current_range_candidate_source_scan"]
    restored = DesignLintReport.model_validate(payload)
    assert restored.schema_version == "52"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_source_netlist_tampering_cannot_preserve_the_saved_candidate_projection() -> None:
    report = _report(resistor_value="100R")
    payload = report.model_dump(mode="python")
    source_scan = payload["led_current_range_candidate_source_scan"]
    source_scan["observed_netlist"]["components"]["R1"]["value"] = "120R"

    with pytest.raises(ValueError, match="LED current findings must match retained source rows"):
        DesignLintReport.model_validate(payload)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_netlist_digest_retains_blocked_observations_for_review() -> None:
    report = _report(resistor_value="100R", include_digest=False)
    scan = report.led_current_range_candidate_source_scan

    assert report.status == "BLOCKED"
    assert isinstance(scan, LedCurrentRangeCandidateReportSourceScan)
    assert scan.netlist_sha256 is None
    assert scan.observed_netlist == led_current_netlist(resistor_value="100R")
