"""Project gates preserve the connected-return ratio policy."""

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
@pytest.mark.parametrize("connected_only", (False, True))
def test_connected_ratio_reaches_project_gates(tmp_path, gate: str, connected_only: bool) -> None:
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=2.0,
        split_return=False,
        open_return=True,
        count_connected_returns_for_ratio=connected_only,
    )
    report = gate_report(gate, root, f"connected-ratio-{gate}-{connected_only}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == int(connected_only)
    if connected_only:
        assert findings[0].subject.startswith("J3:")
        assert findings[0].evidence["count_connected_returns_for_ratio"] == ("true",)
        assert findings[0].evidence["connected_return_pins"] == ()
