"""Validate return-distribution findings against their retained coverage."""

import json
from typing import Any

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionEntry,
)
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


def test_return_distribution_entry_rejects_inconsistent_inventory() -> None:
    mapping = distribution_map(minimum_signal_pin_count=1, maximum_signal_to_return_ratio=1)
    mapping = mapping.model_copy(
        update={
            "requirements": (
                mapping.requirements[0].model_copy(
                    update={
                        "minimum_connected_return_pins": 1,
                        "require_common_return_net": True,
                    }
                ),
            )
        }
    )
    report = lint_report(
        ("signal", "return"),
        policy=DesignLintPolicy(connector_return_distribution_map=mapping),
    )
    (entry,) = report.connector_return_distribution.entries
    data = entry.model_dump()
    assert ConnectorReturnDistributionEntry.model_validate(data) == entry
    cases: tuple[tuple[dict[str, Any], str], ...] = (
        ({"signal_pin_count": 9}, "counts"),
        ({"return_pin_map": data["signal_pin_map"]}, "counts|disjoint"),
        ({"connected_return_pins": ("J9.1",)}, "memberships"),
        ({"return_net_memberships": {}}, "memberships"),
    )
    for changes, reason in cases:
        with pytest.raises(ValidationError, match=reason):
            ConnectorReturnDistributionEntry.model_validate({**data, **changes})


def test_return_distribution_rejects_altered_ratio_evidence() -> None:
    report = lint_report(
        ("signal", "signal", "return"),
        policy=DesignLintPolicy(
            connector_return_distribution_map=distribution_map(
                minimum_signal_pin_count=1,
                maximum_signal_to_return_ratio=1,
            )
        ),
    )
    (entry,) = report.connector_return_distribution.entries
    assert entry.required_return_pin_count == 2
    assert ConnectorReturnDistributionEntry.model_validate(entry.model_dump()) == entry
    for field, value in (("required_return_pin_count", 1), ("signal_to_return_ratio", 1.0)):
        with pytest.raises(ValidationError, match="ratio must match"):
            ConnectorReturnDistributionEntry.model_validate({**entry.model_dump(), field: value})
    with pytest.raises(ValidationError, match="contact ratio"):
        ConnectorReturnDistributionEntry.model_validate(
            {**entry.model_dump(), "status": "COMPLETE"}
        )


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
