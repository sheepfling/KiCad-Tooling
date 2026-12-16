"""Validate return-distribution findings against their retained coverage."""

import json

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_fixtures.connector_return_distribution import distribution_map
from tests.test_connector_return_distribution import lint_report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("fault", (False, True), ids=("control", "fault"))
def test_return_distribution_findings_match_coverage_on_reload(fault: bool) -> None:
    roles = ("signal", "signal", "return") if fault else ("signal", "return")
    report = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=distribution_map(
                minimum_signal_pin_count=1, maximum_signal_to_return_ratio=1
            )
        ),
    )
    payload = json.loads(report.model_dump_json())
    assert DesignLintReport.model_validate_json(json.dumps(payload)) == report
    if fault:
        assert any(item.rule_id == "connector.return_distribution" for item in report.findings)
        payload["findings"] = [
            item
            for item in payload["findings"]
            if item["rule_id"] != "connector.return_distribution"
        ]
        with pytest.raises(ValidationError, match="Connector return-distribution findings"):
            DesignLintReport.model_validate_json(json.dumps(payload))

        original = json.loads(report.model_dump_json())
        finding = next(
            item
            for item in original["findings"]
            if item["rule_id"] == "connector.return_distribution"
        )
        finding["evidence"]["profile"] = ["different-profile"]
        with pytest.raises(ValidationError, match="Connector return-distribution findings"):
            DesignLintReport.model_validate_json(json.dumps(original))
