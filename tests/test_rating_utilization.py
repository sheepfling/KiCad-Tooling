"""Check exact decimal boundaries for authored component rating limits."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.rating_utilization import rating_utilization, utilization_text
from tests.test_component_power_ratings import requirement as power_requirement
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("stress,expected", ((0.07, "PASS"), (0.07000000000000002, "FAIL")))
def test_voltage_utilization_decimal_boundary(stress: float, expected: str) -> None:
    spec = requirement(
        rated_voltage_v=0.1, maximum_expected_voltage_v=stress, maximum_utilization_fraction=0.7
    )
    check = component_voltage_rating_checks(spec, netlist())[-1]
    assert check.status == expected


def test_shared_power_utilization_boundary() -> None:
    spec = power_requirement()
    (item,) = spec.requirements
    item = item.model_copy(
        update={
            "rated_power_w": 0.1,
            "derated_allowable_power_w": 0.1,
            "maximum_expected_power_w": 0.07,
            "maximum_utilization_fraction": 0.7,
        }
    )
    from tests.test_component_power_ratings import netlist as power_netlist

    assert (
        component_power_rating_checks(
            spec.model_copy(update={"requirements": (item,)}), power_netlist()
        )[-1].status
        == "PASS"
    )


def test_unrepresentable_utilization_still_fails_without_nonfinite_report() -> None:
    utilization, passed = rating_utilization(1e308, 1e-308, 1.0)
    assert utilization is None
    assert not passed
    assert utilization_text(utilization) == "more than the report range"
