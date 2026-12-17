"""Connector rating evidence and decimal boundaries."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "field", ("components", "component_symbols", "component_pin_numbers", "pin_functions", "nets")
)
def test_ambiguous_contact_evidence_cannot_pass(field: str) -> None:
    observed = netlist()
    values = getattr(observed, field)
    key = "J1" if field in {"components", "component_symbols", "component_pin_numbers"} else "J1.1"
    if field == "nets":
        values = {**values, "VBUS": ("J1.1", "J1.1")}
    else:
        values = {**values, key.lower(): values[key]}
    observed = observed.model_copy(update={field: values})
    checks = connector_contact_rating_checks(requirement(), observed)
    assert any(check.status == "FAIL" for check in checks)
    assert checks[-1].status == "NOT_APPLICABLE"


@pytest.mark.parametrize("pin,expected", (("J1.1", "FAIL"), ("J1.2", "PASS")))
def test_explicit_native_open_cannot_pass_contact_assignment(pin: str, expected: str) -> None:
    observed = netlist().model_copy(update={"unconnected_nets": {"open": (pin,)}})
    checks = connector_contact_rating_checks(requirement(), observed)
    assert checks[1].status == expected
    assert checks[2].status == ("NOT_APPLICABLE" if expected == "FAIL" else "PASS")


@pytest.mark.parametrize("current,expected", ((0.07, "PASS"), (0.07000000000000002, "FAIL")))
def test_contact_current_uses_inclusive_decimal_limit(current: float, expected: str) -> None:
    item = contact(maximum_expected_current_a=current).model_copy(
        update={
            "rated_current_a": 0.1,
            "derated_allowable_current_a": 0.1,
            "maximum_utilization_fraction": 0.7,
        }
    )
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert checks[-1].status == expected


def test_unrepresentable_contact_utilization_still_fails() -> None:
    item = contact(maximum_expected_current_a=1e308).model_copy(
        update={"rated_current_a": 1e-308, "derated_allowable_current_a": 1e-308}
    )
    check = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())[-1]
    assert check.status == "FAIL"
    assert check.observed is None
