"""Review bounded compound connector supplies on explicit negative rails."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.compound_connector_supply import compound_connector_supply

RULE = "power.named_supply_pin_on_negative_rail"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def test_compound_supply_on_negative_rail_requests_review() -> None:
    source = compound_connector_supply().model_copy(
        update={"nets": {"-5V": ("J1.1",), "GND": ("J1.2",)}}
    )
    findings = evaluate("synthetic", coach(source), DesignLintPolicy()).findings
    finding = next(item for item in findings if item.rule_id == RULE)
    assert finding.evidence["J1.1"] == ("native_function=USB_VBUS", "supply_function_key=vbus")
    assert finding.evidence["negative_rail_key"] == ("5V",)


@pytest.mark.parametrize("rail", ("+5V", "-5V_AUX", "GND"))
def test_nonnegative_labels_do_not_trigger_negative_rail_rule(rail: str) -> None:
    source = compound_connector_supply().model_copy(
        update={"nets": {rail: ("J1.1",), "RETURN": ("J1.2",)}}
    )
    assert not any(
        item.rule_id == RULE
        for item in evaluate("synthetic", coach(source), DesignLintPolicy()).findings
    )
