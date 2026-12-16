"""Project gates must not count a DNP connector as a required return."""

import pytest

from tests.verify_connector_return_distribution_support import (
    check_all_project,
    create_project,
    verify_project,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("dnp", (False, True), ids=("fitted", "dnp"))
def test_required_return_connector_population_reaches_gates(tmp_path, gate, dnp):
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=2,
        split_return=False,
        minimum_connected_return_pins=1,
        require_common_return_net=True,
        require_shared_return_net=True,
        dnp_connector=dnp,
    )
    if gate == "verify":
        result = verify_project(root)
        assert result.design_lint is not None
        report = result.design_lint
    else:
        _, report = check_all_project(root, "population")
    entries = report.connector_return_distribution.entries
    (third,) = [entry for entry in entries if entry.connector_reference == "J3"]
    assert third.status == ("INCOMPLETE" if dnp else "COMPLETE")
    if dnp:
        assert "DNP" in third.issues[0]
        assert not third.connected_return_pins
        assert any(item.rule_id == "connector.return_distribution" for item in report.findings)
    else:
        assert third.shared_return_nets == ("BOARD_GND",)
