"""Fault-state contact heating uses the reviewed surviving current."""

import pytest

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_current_derating import derating
from tests.test_connector_multiple_open_checks import scenario as multiple_scenario
from tests.test_connector_open_contact_checks import scenario
from tests.test_connector_parallel_current import (
    _requirement,  # pyright: ignore[reportPrivateUsage]
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("ceiling", "status"), ((50.64, "PASS"), (50.63, "FAIL")))
def test_open_contact_uses_scenario_current_for_temperature(ceiling: float, status: str) -> None:
    entry = _requirement(0.8)
    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=ceiling,
        thermal_resistance_c_per_w=10,
        basis="Synthetic installed thermal resistance",
    )
    contacts = tuple(
        contact.model_copy(update={"loss_limit": _limit(), "thermal_limit": thermal})
        for contact in entry.contacts
    )
    group = entry.current_groups[0].model_copy(
        update={"open_contact_scenarios": (scenario("a", "b", 0.8),)}
    )
    entry = entry.model_copy(update={"contacts": contacts, "current_groups": (group,)})
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/open-a/contact-b/temperature"].status == status
    checks = {check.id: check for check in contact_group_checks(entry, {"a"}, "test")}
    assert "test/group-bank/open-a/contact-b/temperature" not in checks


def test_open_contact_links_derating_to_scenario_temperature() -> None:
    entry = _requirement(0.8)
    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=100,
        thermal_resistance_c_per_w=10,
        basis="Synthetic installed thermal resistance",
    )
    curve = derating().model_copy(
        update={"thermal_reference": "contact", "maximum_operating_temperature_c": 50.5}
    )
    contacts = tuple(
        contact.model_copy(
            update={
                "maximum_expected_current_a": 0.1,
                "loss_limit": _limit(),
                "thermal_limit": thermal,
                "current_derating": curve,
            }
        )
        for contact in entry.contacts
    )
    group = entry.current_groups[0].model_copy(
        update={"open_contact_scenarios": (scenario("a", "b", 0.8),)}
    )
    entry = entry.model_copy(update={"contacts": contacts, "current_groups": (group,)})
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert (
        checks["test/group-bank/open-a/contact-b/current-derating/thermal-reference"].status
        == "FAIL"
    )


def test_multiple_open_uses_surviving_contact_temperature() -> None:
    entry = _requirement(0.8)
    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=50.6,
        thermal_resistance_c_per_w=10,
        basis="Synthetic installed thermal resistance",
    )
    third = entry.contacts[0].model_copy(
        update={"id": "c", "pin_number": "3", "loss_limit": _limit(), "thermal_limit": thermal}
    )
    group = entry.current_groups[0].model_copy(
        update={"contact_ids": ("a", "b", "c"), "multiple_open_scenarios": (multiple_scenario(),)}
    )
    entry = entry.model_copy(
        update={"contacts": (*entry.contacts, third), "current_groups": (group,)}
    )
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b", "c"}, "test")}
    assert checks["test/group-bank/multiple-open-a+b/contact-c/temperature"].status == "FAIL"


def test_pulse_fault_state_requires_its_own_envelope() -> None:
    from tests.test_connector_contact_pulse import pulse_limit

    entry = _requirement(0.8)
    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=100,
        thermal_resistance_c_per_w=10,
        basis="Synthetic installed thermal resistance",
    )
    second = entry.contacts[1].model_copy(
        update={"loss_limit": _limit(), "thermal_limit": thermal, "pulse_limit": pulse_limit()}
    )
    group = entry.current_groups[0].model_copy(
        update={"open_contact_scenarios": (scenario("a", "b", 0.8),)}
    )
    entry = entry.model_copy(
        update={"contacts": (entry.contacts[0], second), "current_groups": (group,)}
    )
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/open-a/contact-b/temperature"].status == "NOT_APPLICABLE"


@pytest.mark.parametrize(("current", "status"), ((0.9, "PASS"), (2.01, "FAIL")))
def test_fault_allocation_can_exceed_normal_load_within_rating(current: float, status: str) -> None:
    entry = _requirement(current)
    second = entry.contacts[1].model_copy(
        update={"maximum_expected_current_a": 0.5, "derated_allowable_current_a": 2.0}
    )
    group = entry.current_groups[0].model_copy(
        update={"open_contact_scenarios": (scenario("a", "b", current),)}
    )
    entry = entry.model_copy(
        update={"contacts": (entry.contacts[0], second), "current_groups": (group,)}
    )
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/open-a"].status == status


@pytest.mark.parametrize(("drop", "status"), ((0.08, "PASS"), (0.079, "FAIL")))
def test_fault_contact_drop_uses_allocated_current(drop: float, status: str) -> None:
    entry = _requirement(0.8)
    loss = _limit().model_copy(update={"maximum_drop_v": drop})
    second = entry.contacts[1].model_copy(
        update={"maximum_expected_current_a": 0.1, "loss_limit": loss}
    )
    group = entry.current_groups[0].model_copy(
        update={"open_contact_scenarios": (scenario("a", "b", 0.8),)}
    )
    entry = entry.model_copy(
        update={"contacts": (entry.contacts[0], second), "current_groups": (group,)}
    )
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/open-a/contact-b/resistive-loss"].status == status
