"""Reviewed DC source bounds must fit coordination current ranges."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_interrupting_models import FuseDcFaultCurrentBasis
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("minimum_voltage", "maximum_resistance", "status"),
    [(24, 0.048, "PASS"), (4, 0.048, "FAIL"), (24, 0.3, "FAIL")],
)
def test_dc_source_bounds_gate_clearing_scope(
    minimum_voltage: float, maximum_resistance: float, status: str
) -> None:
    basis = FuseDcFaultCurrentBasis(
        maximum_source_voltage_v=24,
        minimum_fault_loop_resistance_ohm=0.048,
        basis="Synthetic upper source bound",
        minimum_source_voltage_v=minimum_voltage,
        maximum_fault_loop_resistance_ohm=maximum_resistance,
        minimum_current_basis="Synthetic lower source bound",
    )
    rating = fuse_rating().model_copy(
        update={"dc_fault_current_basis": basis, "clearing": clearing()}
    )
    checks = {c.id: c for c in component_power_rating_checks(fuse_spec(rating), fuse_netlist())}
    base = "component-power-rating/input-fuse"
    assert checks[f"{base}/fuse-clearing-scope"].status == status
    assert checks[f"{base}/fuse-clearing-withstand"].status == (
        "PASS" if status == "PASS" else "NOT_APPLICABLE"
    )


def test_dc_lower_bound_requires_ordered_complete_metadata() -> None:
    basis = {
        "maximum_source_voltage_v": 24,
        "minimum_fault_loop_resistance_ohm": 0.048,
        "basis": "Synthetic",
    }
    for change in (
        {"minimum_source_voltage_v": 12},
        {
            "minimum_source_voltage_v": 25,
            "maximum_fault_loop_resistance_ohm": 1,
            "minimum_current_basis": "Synthetic",
        },
        {
            "minimum_source_voltage_v": 12,
            "maximum_fault_loop_resistance_ohm": 0.01,
            "minimum_current_basis": "Synthetic",
        },
    ):
        with pytest.raises(ValidationError):
            FuseDcFaultCurrentBasis.model_validate({**basis, **change})


def test_upper_only_dc_basis_cannot_establish_coordination_range() -> None:
    from tests.test_fuse_clearing_time import clearing_time
    from tests.test_fuse_selectivity import selectivity, selectivity_netlist

    basis = FuseDcFaultCurrentBasis(
        maximum_source_voltage_v=24,
        minimum_fault_loop_resistance_ohm=0.048,
        basis="Synthetic upper source bound only",
    )
    rating = fuse_rating().model_copy(
        update={
            "dc_fault_current_basis": basis,
            "clearing": clearing(),
            "clearing_time": clearing_time(),
            "selectivity": selectivity(),
        }
    )
    checks = {
        c.id.rsplit("/", 1)[-1]: c
        for c in component_power_rating_checks(fuse_spec(rating), selectivity_netlist())
    }
    assert checks["fuse-dc-fault-current-bound"].status == "PASS"
    for name in ("fuse-clearing-scope", "fuse-clearing-time-scope", "fuse-selectivity-scope"):
        assert checks[name].status == "FAIL"
    for name in ("fuse-clearing-withstand", "fuse-clearing-time", "fuse-selectivity-energy"):
        assert checks[name].status == "NOT_APPLICABLE"


@pytest.mark.parametrize("minimum_voltage", [24, 4])
def test_dc_source_bounds_gate_time_and_selectivity(minimum_voltage: float) -> None:
    from tests.test_fuse_clearing_time import clearing_time
    from tests.test_fuse_selectivity import selectivity, selectivity_netlist

    basis = FuseDcFaultCurrentBasis(
        maximum_source_voltage_v=24,
        minimum_fault_loop_resistance_ohm=0.048,
        basis="Synthetic upper source bound",
        minimum_source_voltage_v=minimum_voltage,
        maximum_fault_loop_resistance_ohm=0.048,
        minimum_current_basis="Synthetic lower source bound",
    )
    rating = fuse_rating().model_copy(
        update={
            "dc_fault_current_basis": basis,
            "clearing_time": clearing_time(),
            "selectivity": selectivity(),
        }
    )
    checks = {
        c.id: c for c in component_power_rating_checks(fuse_spec(rating), selectivity_netlist())
    }
    base = "component-power-rating/input-fuse"
    expected = "PASS" if minimum_voltage == 24 else "FAIL"
    dependent = "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    assert checks[f"{base}/fuse-clearing-time-scope"].status == expected
    assert checks[f"{base}/fuse-clearing-time"].status == dependent
    assert checks[f"{base}/fuse-selectivity-scope"].status == expected
    assert checks[f"{base}/fuse-selectivity-energy"].status == dependent
