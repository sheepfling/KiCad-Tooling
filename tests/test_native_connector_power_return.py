"""Review named supply and return contacts sharing a native net."""

import pytest

from kicad_tooling.hwrepo.connector_native_power_return import native_power_return_sharing
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures import coach
from tests.test_cross_connector_voltage_inputs import voltage_fixture

RULE = "connector.native_supply_return_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def power_return_fixture() -> NetlistContract:
    source = voltage_fixture()
    return source.model_copy(
        update={
            "nets": {
                **{net: pins for net, pins in source.nets.items() if net != "+3V3"},
                "USB_GND": ("J1.1", "J1.2"),
            }
        }
    )


def test_native_supply_return_collision_is_reviewed() -> None:
    source = power_return_fixture()
    (item,) = native_power_return_sharing(source)
    assert item.net == "USB_GND"
    assert item.supplies == (("J1.2", "VBUS"),)
    assert item.returns == (("J1.1", "GND"),)
    policy = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic review"),)
    )
    assert any(f.rule_id == RULE for f in evaluate("synthetic", coach(source), policy).findings)


@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_function_cannot_establish_power_return_roles(reverse: bool) -> None:
    source = power_return_fixture()
    entries = (("J1.2", "VBUS"), ("j1.2", "GND"))
    source = source.model_copy(
        update={
            "pin_functions": {
                **{key: value for key, value in source.pin_functions.items() if key != "J1.2"},
                **dict(reversed(entries) if reverse else entries),
            }
        }
    )
    assert not native_power_return_sharing(source)


@pytest.mark.parametrize("case", ("separate", "dnp", "open", "ambiguous", "shield"))
def test_native_power_return_controls(case: str) -> None:
    source = power_return_fixture()
    if case == "separate":
        source = voltage_fixture()
    elif case == "dnp":
        source = source.model_copy(update={"dnp_components": ("J1",)})
    elif case == "open":
        source = source.model_copy(update={"unconnected_nets": {"open": ("J1.2",)}})
    elif case == "ambiguous":
        source = source.model_copy(update={"nets": {**source.nets, "other": ("J1.2",)}})
    else:
        source = source.model_copy(
            update={"pin_functions": {**source.pin_functions, "J1.1": "SHIELD"}}
        )
    assert not native_power_return_sharing(source)
