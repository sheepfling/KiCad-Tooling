"""Review equal-labelled inputs across unlike connector identities."""

import pytest

from kicad_tooling.hwrepo.connector_cross_voltage_inputs import cross_connector_voltage_inputs
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_return_domains import connector_return_domains

RULE = "connector.cross_interface_equal_voltage_inputs"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def voltage_fixture() -> NetlistContract:
    source = connector_return_domains()
    return source.model_copy(
        update={
            "pin_functions": {**source.pin_functions, "J1.2": "VBUS", "J2.2": "VCC", "J3.2": "VCC"},
            "pin_electrical_types": {
                **source.pin_electrical_types,
                "J1.2": "power_in",
                "J2.2": "power_in",
                "J3.2": "power_in",
            },
            "complete_symbol_inventories": ("J1", "J2", "J3"),
            "nets": {
                "USB_GND": ("J1.1",),
                "UART_0V": ("J2.1",),
                "RS485_RETURN": ("J3.1",),
                "+3V3": ("J1.2",),
                "3.3V": ("J2.2",),
                "+5V": ("J3.2",),
            },
        }
    )


def test_equal_voltage_unlike_connectors_are_reviewed() -> None:
    source = voltage_fixture()
    (item,) = cross_connector_voltage_inputs(source)
    assert {pin for pin, _, _ in item.contacts} == {"J1.2", "J2.2"}
    policy = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE, mode="review", reason="Synthetic review"),)
    )
    assert any(f.rule_id == RULE for f in evaluate("synthetic", coach(source), policy).findings)
    assert not any(
        f.rule_id == RULE for f in evaluate("synthetic", coach(source), DesignLintPolicy()).findings
    )


@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_pin_function_cannot_establish_cross_connector_evidence(reverse: bool) -> None:
    source = voltage_fixture()
    entries = (("J1.2", "VBUS"), ("j1.2", "GND"))
    source = source.model_copy(
        update={
            "pin_functions": {
                **{key: value for key, value in source.pin_functions.items() if key != "J1.2"},
                **dict(reversed(entries) if reverse else entries),
            }
        }
    )
    assert not cross_connector_voltage_inputs(source)


@pytest.mark.parametrize(
    "case", ("common", "different_voltage", "dnp", "same_identity", "ambiguous", "signal")
)
def test_cross_connector_voltage_controls(case: str) -> None:
    source = voltage_fixture()
    if case == "common":
        source = source.model_copy(
            update={
                "nets": {
                    **{k: v for k, v in source.nets.items() if k != "3.3V"},
                    "+3V3": ("J1.2", "J2.2"),
                }
            }
        )
    elif case == "different_voltage":
        source = source.model_copy(
            update={
                "nets": {**{k: v for k, v in source.nets.items() if k != "3.3V"}, "+1V8": ("J2.2",)}
            }
        )
    elif case == "dnp":
        source = source.model_copy(update={"dnp_components": ("J2",)})
    elif case == "same_identity":
        source = connector_return_domains(shared_identity=True).model_copy(
            update={
                "nets": source.nets,
                "pin_functions": source.pin_functions,
                "pin_electrical_types": source.pin_electrical_types,
                "complete_symbol_inventories": source.complete_symbol_inventories,
            }
        )
    elif case == "signal":
        source = source.model_copy(
            update={"pin_electrical_types": {**source.pin_electrical_types, "J2.2": "input"}}
        )
    else:
        source = source.model_copy(update={"unconnected_nets": {"open": ("J2.2",)}})
    assert not cross_connector_voltage_inputs(source)


def test_named_passive_power_contacts_are_reviewed() -> None:
    source = voltage_fixture()
    source = source.model_copy(
        update={
            "pin_electrical_types": {
                **source.pin_electrical_types,
                "J1.2": "passive",
                "J2.2": "passive",
            }
        }
    )
    (item,) = cross_connector_voltage_inputs(source)
    assert {pin for pin, _, _ in item.contacts} == {"J1.2", "J2.2"}
