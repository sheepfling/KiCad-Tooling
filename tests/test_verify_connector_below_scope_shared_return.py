"""Shared return review can include below-signal-scope connectors in project gates."""

import pytest

from tests.verify_connector_return_distribution_support import create_project, gate_report

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("include_below", (False, True))
@pytest.mark.parametrize("split", (False, True))
def test_below_scope_shared_return_reaches_project_gates(tmp_path, gate, include_below, split):
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=2,
        split_return=split,
        minimum_signal_pin_count=3,
        minimum_connected_return_pins=1,
        require_common_return_net=True,
        require_shared_return_net=True,
        include_below_scope_in_shared_return=include_below,
    )
    report = gate_report(gate, root, f"below-{gate}-{include_below}-{split}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == (3 if include_below and split else 0)
    for finding in findings:
        assert finding.evidence["include_below_scope_in_shared_return"] == ("true",)
