"""Optional connector contact and reference types bind native evidence."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_contact_voltage import ConnectorContactVoltageLimit
from tests.test_connector_contact_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


@pytest.mark.parametrize(
    ("native_type", "status"),
    [
        pytest.param("passive", "PASS", id="matching"),
        pytest.param("output", "FAIL", id="changed"),
        pytest.param(None, "FAIL", id="missing"),
    ],
)
def test_contact_electrical_type_gates_current(native_type: str | None, status: str) -> None:
    spec = requirement()
    device = spec.requirements[0]
    contact = device.contacts[0].model_copy(update={"expected_electrical_type": "passive"})
    spec = spec.model_copy(
        update={"requirements": (device.model_copy(update={"contacts": (contact,)}),)}
    )
    observed = netlist()
    types = dict(observed.pin_electrical_types)
    if native_type is None:
        types.pop("J1.1", None)
    else:
        types["J1.1"] = native_type
    observed = observed.model_copy(update={"pin_electrical_types": types})
    checks = {row.id: row for row in connector_contact_rating_checks(spec, observed)}
    assert (
        checks["connector-contact-rating/host-connector/contact-vbus-contact/assignment"].status
        == status
    )
    assert checks[
        "connector-contact-rating/host-connector/contact-vbus-contact/utilization"
    ].status == ("PASS" if status == "PASS" else "NOT_APPLICABLE")


@pytest.mark.parametrize("native_type,status", [("passive", "PASS"), ("output", "FAIL")])
def test_voltage_reference_type_is_checked(native_type: str, status: str) -> None:
    limit = ConnectorContactVoltageLimit(
        reference_pin_number="2",
        expected_reference_net="GND",
        expected_reference_electrical_type="passive",
        rated_voltage_v=30,
        allowable_voltage_v=20,
        maximum_expected_voltage_v=16,
        maximum_utilization_fraction=0.8,
        rating_basis="Synthetic rating",
        conditions="Synthetic conditions",
        load_basis="Synthetic load",
    )
    spec = requirement()
    device = spec.requirements[0]
    contact = device.contacts[0].model_copy(update={"voltage_limit": limit})
    spec = spec.model_copy(
        update={"requirements": (device.model_copy(update={"contacts": (contact,)}),)}
    )
    observed = netlist().model_copy(update={"pin_electrical_types": {"J1.2": native_type}})
    checks = {row.id: row for row in connector_contact_rating_checks(spec, observed)}
    assert (
        checks["connector-contact-rating/host-connector/contact-vbus-contact/voltage"].status
        == status
    )
