"""Reviewed connector voltage limits require exact contact evidence."""

import math

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_contact_voltage import ConnectorContactVoltageLimit
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def _limit() -> ConnectorContactVoltageLimit:
    return ConnectorContactVoltageLimit(
        reference_pin_number="2",
        expected_reference_net="GND",
        rated_voltage_v=30,
        allowable_voltage_v=20,
        maximum_expected_voltage_v=16,
        maximum_utilization_fraction=0.8,
        rating_basis="Synthetic rating",
        conditions="Synthetic environment",
        load_basis="Synthetic maximum",
    )


@pytest.mark.parametrize("voltage,status", ((16, "PASS"), (math.nextafter(16, math.inf), "FAIL")))
def test_contact_voltage_uses_inclusive_bound(voltage: float, status: str) -> None:
    limit = _limit().model_copy(update={"maximum_expected_voltage_v": voltage})
    item = contact().model_copy(update={"voltage_limit": limit})
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert next(check for check in checks if check.id.endswith("/voltage")).status == status


@pytest.mark.parametrize("fault", ("open", "wrong-net"))
def test_contact_voltage_requires_reference_net(fault: str) -> None:
    observed = netlist()
    changes = (
        {"unconnected_nets": {"open": ("J1.2",)}}
        if fault == "open"
        else {"nets": {"VBUS": ("J1.1",), "OTHER": ("J1.2",)}}
    )
    observed = observed.model_copy(update=changes)
    item = contact().model_copy(update={"voltage_limit": _limit()})
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), observed)
    assert next(check for check in checks if check.id.endswith("/voltage")).status == "FAIL"


def test_voltage_limit_rejects_invalid_rating_and_reference() -> None:
    with pytest.raises(ValidationError):
        ConnectorContactVoltageLimit.model_validate(
            {**_limit().model_dump(), "allowable_voltage_v": 31}
        )
    item = contact().model_copy(
        update={"voltage_limit": _limit().model_copy(update={"reference_pin_number": "1"})}
    )
    with pytest.raises(ValidationError, match="distinct"):
        requirement(contacts=(item,))
    with pytest.raises(ValidationError, match="distinct net"):
        contact().model_validate(
            {
                **contact().model_dump(),
                "voltage_limit": {**_limit().model_dump(), "expected_reference_net": "VBUS"},
            }
        )


@pytest.mark.parametrize("fault", ("wrong-part-id", "wrong-function", "dnp"))
def test_voltage_cannot_pass_without_contact_identity(fault: str) -> None:
    item = contact().model_copy(update={"voltage_limit": _limit()})
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), netlist(fault=fault))
    assert next(check for check in checks if check.id.endswith("/voltage")).status == "FAIL"


@pytest.mark.parametrize("function,status", (("GND", "PASS"), ("CHASSIS", "FAIL")))
def test_voltage_reference_function_must_match_when_reviewed(function, status):
    limit = _limit().model_copy(update={"expected_reference_function": function})
    item = contact().model_copy(update={"voltage_limit": limit})
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    assert next(check for check in checks if check.id.endswith("/voltage")).status == status


def test_unconfigured_reference_function_preserves_serialization():
    assert "expected_reference_function" not in _limit().model_dump()


def test_reference_function_failure_explains_native_mismatch():
    limit = _limit().model_copy(update={"expected_reference_function": "Wrong_Return"})
    item = contact().model_copy(update={"voltage_limit": limit})
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), netlist())
    voltage = next(check for check in checks if check.id.endswith("/voltage"))
    assert voltage.status == "FAIL"
    assert "J1.2 function" in voltage.detail
    assert "Wrong_Return" in voltage.detail


@pytest.mark.parametrize("fault", ("no-connect", "repeated"))
def test_voltage_reference_requires_reliable_native_assignment(fault: str) -> None:
    observed = netlist()
    if fault == "no-connect":
        observed = observed.model_copy(
            update={"pin_electrical_types": {**observed.pin_electrical_types, "J1.2": "no_connect"}}
        )
    else:
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "GND": (*observed.nets["GND"], "J1.2")}}
        )
    item = contact().model_copy(update={"voltage_limit": _limit()})
    checks = connector_contact_rating_checks(requirement(contacts=(item,)), observed)
    assert next(check for check in checks if check.id.endswith("/voltage")).status == "FAIL"
