"""Parallel capacity and allocation respect each reviewed derating curve."""

import pytest

from kicad_tooling.hwrepo.connector_contact_capacity import permitted_contact_current
from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from tests.test_connector_current_allocations import allocation
from tests.test_connector_current_derating import derating
from tests.test_connector_parallel_current import (
    _requirement,  # pyright: ignore[reportPrivateUsage]
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("temperature", "expected"), ((20, 0.8), (100, 0.8), (101, 0)))
def test_contact_capacity_uses_only_in_scope_curve(temperature: float, expected: float) -> None:
    from tests.test_connector_contact_ratings import contact

    item = contact(maximum_expected_current_a=1.5).model_copy(
        update={
            "current_derating": derating().model_copy(
                update={"maximum_operating_temperature_c": temperature}
            )
        }
    )
    if temperature == 20:
        expected = 1.5
    assert float(permitted_contact_current(item)) == expected


def test_parallel_allocation_respects_hot_contact_limit() -> None:
    entry = _requirement(1.4)
    curve = derating().model_copy(update={"maximum_operating_temperature_c": 100})
    contacts = tuple(item.model_copy(update={"current_derating": curve}) for item in entry.contacts)
    group = entry.current_groups[0].model_copy(update={"parallel_allocation": allocation(0.8, 0.6)})
    entry = entry.model_copy(update={"contacts": contacts, "current_groups": (group,)})
    rows = contact_group_checks(entry, {"a", "b"}, "synthetic")
    assert next(row for row in rows if row.id.endswith("/parallel-allocation")).status == "PASS"
    hotter = curve.model_copy(
        update={
            "maximum_operating_temperature_c": 100,
            "points": tuple(
                p.model_copy(update={"allowable_current_a": 0.5}) for p in curve.points
            ),
        }
    )
    contacts = tuple(item.model_copy(update={"current_derating": hotter}) for item in contacts)
    rows = contact_group_checks(
        entry.model_copy(update={"contacts": contacts}), {"a", "b"}, "synthetic"
    )
    assert next(row for row in rows if row.id.endswith("/parallel-allocation")).status == "FAIL"
    assert next(row for row in rows if row.id.endswith("/parallel-demand")).status == "FAIL"


@pytest.mark.parametrize(("temperature", "expected"), ((51, 1.0), (50, 0)))
def test_linked_temperature_must_cover_contact_heating(temperature: float, expected: float) -> None:
    from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
    from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
    from tests.test_connector_contact_ratings import contact

    item = contact().model_copy(
        update={
            "loss_limit": _limit(),
            "thermal_limit": ConnectorContactThermalLimit(
                maximum_ambient_c=50,
                maximum_contact_temperature_c=100,
                thermal_resistance_c_per_w=10,
                basis="Synthetic installed thermal model",
            ),
            "current_derating": derating().model_copy(
                update={
                    "thermal_reference": "contact",
                    "maximum_operating_temperature_c": temperature,
                }
            ),
        }
    )
    assert float(permitted_contact_current(item)) == expected
