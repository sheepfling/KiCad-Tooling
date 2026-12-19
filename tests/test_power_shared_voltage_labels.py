"""Review distinct native voltage labels on an opaque shared net."""

import dataclasses

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_shared_voltage_labels import shared_voltage_label_candidates
from kicad_tooling.hwrepo.power_shared_voltage_labels import shared_supply_voltage_labels
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.power_output_groups import power_output_netlist

RULE = "power.shared_net_distinct_voltage_labels"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def shared_voltage_source(second: str = "5V"):
    return power_output_netlist().model_copy(
        update={
            "pin_functions": {"U1.1": "3V3", "U2.1": second},
            "pin_electrical_types": {"U1.1": "power_in", "U2.1": "power_in"},
        }
    )


def test_distinct_labels_on_opaque_net_request_review() -> None:
    report = evaluate("synthetic", coach(shared_voltage_source()), DesignLintPolicy())
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence == {
        "net": ("RAIL",),
        "contacts": ("U1.1: 3V3 = 3.3 V", "U2.1: 5V = 5 V"),
    }


@pytest.mark.parametrize("second", ("3.3V", "VDD", "5V_AUX"))
def test_matching_and_unknown_labels_are_controls(second: str) -> None:
    assert not shared_supply_voltage_labels(shared_voltage_source(second))


def test_separate_unfitted_and_ambiguous_contacts_are_controls() -> None:
    source = shared_voltage_source()
    for changes in (
        {"nets": {"A": ("U1.1",), "B": ("U2.1",)}},
        {"dnp_components": ("U2",)},
        {"unconnected_nets": {"open": ("U2.1",)}},
        {"nets": {"RAIL": ("U1.1", "U2.1"), "OTHER": ("U2.1",)}},
        {"nets": {"+3V3": ("U1.1", "U2.1")}},
    ):
        assert not shared_supply_voltage_labels(source.model_copy(update=changes))


def test_shared_label_source_and_order_are_stable() -> None:
    source = shared_voltage_source()
    reordered = source.model_copy(update={"nets": {"RAIL": ("U2.1", "U1.1")}})
    assert shared_supply_voltage_labels(source) == shared_supply_voltage_labels(reordered)
    candidate = shared_voltage_label_candidates(source)[0]
    with pytest.raises(ValueError, match="must match the native source"):
        dataclasses.replace(candidate, subject="different")


def test_negative_supply_and_reference_on_opaque_net_request_review() -> None:
    source = shared_voltage_source("GND").model_copy(
        update={
            "pin_functions": {"U1.1": "-5V", "U2.1": "GND"},
        }
    )
    (finding,) = shared_supply_voltage_labels(source)
    assert tuple(str(value) for _, _, value in finding.contacts) == ("-5", "0")


@pytest.mark.parametrize("second", ("GND", "0V", "AGND"))
def test_positive_supply_reference_remains_with_role_conflict(second: str) -> None:
    assert not shared_supply_voltage_labels(shared_voltage_source(second))
