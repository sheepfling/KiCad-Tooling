"""Retain and replay source inputs for netlist-backed return-domain findings."""

from __future__ import annotations

import hashlib
import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_return_domain_validation import (
    validate_return_domain_candidate_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
)
from kicad_tooling.hwrepo.design_lint_return_report_sources import (
    RETURN_NETLIST_CANDIDATE_RULE_IDS,
)
from kicad_tooling.hwrepo.netlist_candidate_report_source_models import (
    NetlistCandidateReportSourceScan,
)
from tests.design_lint_fixtures import coach, four_db9_return_domains, multiconductor_connector
from tests.design_lint_fixtures.component_return_domains import component_return_pin_domains
from tests.design_lint_fixtures.connector_return_supply import return_pin_positive_rail_netlist
from tests.design_lint_fixtures.named_component_power_pins import named_component_return_pin_cases

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]


def _report(netlist):
    digest = hashlib.sha256(netlist.model_dump_json().encode("utf-8")).hexdigest()
    return evaluate(
        "synthetic-return-report-source",
        coach(netlist, digest, project_id="synthetic-return-report-source"),
        DesignLintPolicy(),
    )


def _unroled_return_labels_netlist():
    observed = four_db9_return_domains()
    return observed.model_copy(
        update={
            "nets": {"RETURN_A": ("J1.7",), "RETURN_B": ("J2.7",)},
        }
    )


def test_active_return_rules_have_a_saved_report_route() -> None:
    active_rule_ids = {
        rule.rule_id for rule in rule_catalog(theme="returns", status="active").rules
    }

    assert active_rule_ids - {"connector.return_distribution"} == RETURN_NETLIST_CANDIDATE_RULE_IDS
    assert "connector.return_distribution" in active_rule_ids


@pytest.mark.parametrize(
    ("netlist", "rule_id"),
    [
        pytest.param(
            component_return_pin_domains(),
            "component.repeated_return_pin_function",
            id="repeated-component-returns",
        ),
        pytest.param(
            named_component_return_pin_cases()["unconnected-named-component-return-fault"],
            "component.unconnected_return_pin",
            id="unconnected-component-return",
        ),
        pytest.param(
            multiconductor_connector(return_named=False),
            "connector.no_connected_return",
            id="connector-without-return-role",
        ),
        pytest.param(
            multiconductor_connector(),
            "connector.unconnected_return_pin",
            id="unconnected-connector-return",
        ),
        pytest.param(
            return_pin_positive_rail_netlist(),
            "connector.return_pin_on_positive_rail",
            id="return-pin-on-positive-rail",
        ),
        pytest.param(
            four_db9_return_domains(),
            "net.numbered_returns",
            id="numbered-return-nets",
        ),
        pytest.param(
            _unroled_return_labels_netlist(),
            "net.return_labels_without_pin_roles",
            id="unroled-return-labels",
        ),
    ],
)
def test_schema59_retains_and_replays_return_netlist_inputs(netlist, rule_id: str) -> None:
    report = _report(netlist)

    assert report.schema_version == CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"
    assert rule_id in {finding.rule_id for finding in report.findings}
    assert report.netlist_candidate_source_scan is not None
    assert report.netlist_candidate_source_scan.observed_netlist == netlist
    assert report.netlist_candidate_source_scan.netlist_sha256 == report.netlist_sha256
    assert "return_domain_candidate_source_scan" not in report.model_dump()
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_schema59_requires_shared_netlist_source_rows_even_for_an_empty_scan() -> None:
    payload = json.loads(_report(multiconductor_connector(return_connected=True)).model_dump_json())
    payload.pop("protocol_candidate_source_scan")

    with pytest.raises(ValueError, match="schema v58 requires protocol candidate source rows"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema59_rejects_return_source_edit_that_changes_findings() -> None:
    payload = json.loads(_report(four_db9_return_domains()).model_dump_json())
    nets = payload["protocol_candidate_source_scan"]["observed_netlist"]["nets"]
    del nets["RETURN_PORT_4"]
    nets["COMMON_RETURN"] = ["J4.7", "J4.9"]

    with pytest.raises(ValueError, match="Return findings must match retained source inputs"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema59_rejects_return_source_with_a_different_netlist_digest() -> None:
    report = _report(four_db9_return_domains())
    source_scan = NetlistCandidateReportSourceScan(
        netlist_sha256="b" * 64,
        observed_netlist=four_db9_return_domains(),
    )

    with pytest.raises(
        ValueError, match="Return-domain source rows must match this report's netlist"
    ):
        validate_return_domain_candidate_report_sources(
            findings=report.findings,
            source_scan=source_scan,
            connector_coverage=report.connector_coverage,
            report_netlist_sha256=report.netlist_sha256,
            schema_version=report.schema_version,
            findings_complete=True,
        )


def test_schema58_return_report_remains_readable_without_a_separate_return_route() -> None:
    payload = json.loads(_report(four_db9_return_domains()).model_dump_json())
    payload["schema_version"] = "58"

    restored = DesignLintReport.model_validate_json(json.dumps(payload))

    assert restored.schema_version == "58"
