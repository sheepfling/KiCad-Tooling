"""Required connector return paths cannot rely on unpopulated hardware."""

import pytest

from kicad_tooling.hwrepo.connector_return_distribution import (
    scan_connector_return_distribution_map,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    distribution_map,
    observed_link,
)
from tests.test_connector_return_distribution import lint_report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("dnp", (False, True), ids=("fitted", "dnp"))
def test_required_connector_population_controls_return_coverage(dnp: bool) -> None:
    roles = ("signal", "return")
    observed = observed_link(roles).model_copy(update={"dnp_components": ("J1",) if dnp else ()})
    coverage = connector_coverage(roles, observed=observed)
    scan = scan_connector_return_distribution_map(
        distribution_map(minimum_signal_pin_count=1), coverage, "e" * 64, observed
    )
    (entry,) = scan.entries
    assert entry.status == ("INCOMPLETE" if dnp else "COMPLETE")
    assert entry.connected_return_pins == (() if dnp else ("J1.2",))
    if dnp:
        assert "DNP" in entry.issues[0]
    report = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=distribution_map(minimum_signal_pin_count=1)
        ),
        observed_override=observed,
    )
    assert any(item.rule_id == "connector.return_distribution" for item in report.findings) == dnp


def test_stale_connector_map_cannot_satisfy_return_requirement() -> None:
    roles = ("signal", "return")
    observed = observed_link(roles)
    coverage = connector_coverage(roles, observed=observed)
    changed = observed.model_copy(update={"nets": {"NET_01": ("J1.1",), "NEW": ("J1.2",)}})
    scan = scan_connector_return_distribution_map(
        distribution_map(minimum_signal_pin_count=1), coverage, "e" * 64, changed
    )
    (entry,) = scan.entries
    assert entry.status == "INCOMPLETE"
    assert "current native netlist" in entry.issues[0]
    assert not entry.connected_return_pins


def test_return_only_interface_is_below_signal_scope() -> None:
    roles = ("return", "return")
    observed = observed_link(roles)
    coverage = connector_coverage(roles, observed=observed)
    scan = scan_connector_return_distribution_map(
        distribution_map(minimum_signal_pin_count=1), coverage, "e" * 64, observed
    )
    (entry,) = scan.entries
    assert entry.status == "BELOW_SCOPE"
    assert entry.signal_to_return_ratio == 0
    report = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=distribution_map(minimum_signal_pin_count=1)
        ),
    )
    assert not any(item.rule_id == "connector.return_distribution" for item in report.findings)
