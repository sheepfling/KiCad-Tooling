"""Reviewed exact supply-contact assignments, including all-open ports."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionEntry,
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures.connector_return_distribution import distribution_map, observed_link
from tests.test_connector_return_distribution import lint_report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.parametrize("fault", ("none", "wrong-net", "all-open", "wrong-role"))
def test_required_supply_pin_assignments(fault):
    roles = ("signal", "supply", "supply", "return")
    mapping = distribution_map(minimum_signal_pin_count=4)
    requirement = mapping.requirements[0].model_copy(
        update={"required_supply_pin_nets": {"2": "NET_02", "3": "NET_03"}}
    )
    observed = observed_link(roles)
    nets = dict(observed.nets)
    if fault == "wrong-net":
        nets["WRONG"] = nets.pop("NET_03")
    elif fault == "all-open":
        nets.pop("NET_02")
        nets.pop("NET_03")
    elif fault == "wrong-role":
        requirement = requirement.model_copy(update={"required_supply_pin_nets": {"4": "NET_04"}})
    report = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=mapping.model_copy(
                update={"requirements": (requirement,)}
            )
        ),
        observed_override=observed.model_copy(update={"nets": nets}),
    )
    (entry,) = report.connector_return_distribution.entries
    assert entry.status == (
        "BELOW_SCOPE"
        if fault == "none"
        else "INCOMPLETE"
        if fault == "wrong-role"
        else "OUT_OF_RANGE"
    )
    assert ConnectorReturnDistributionEntry.model_validate(entry.model_dump()) == entry
    findings = [f for f in report.findings if f.rule_id == "connector.return_distribution"]
    assert len(findings) == int(fault != "none")
    if fault in ("wrong-net", "all-open"):
        assert entry.supply_pin_net_mismatches
        assert findings[0].evidence["supply_pin_net_mismatches"] == entry.supply_pin_net_mismatches
        with pytest.raises(ValidationError, match="mismatches must match"):
            ConnectorReturnDistributionEntry.model_validate(
                {**entry.model_dump(), "supply_pin_net_mismatches": ()}
            )


def test_supply_and_return_requirements_cannot_share_a_pin():
    with pytest.raises(ValidationError, match="must be disjoint"):
        ConnectorReturnDistributionRequirement(
            id="port",
            interface_id="port",
            minimum_signal_pin_count=1,
            maximum_signal_to_return_ratio=2,
            basis="Synthetic pinout",
            required_supply_pin_nets={"2": "VIO"},
            required_return_pin_nets={"2": "GND"},
        )
