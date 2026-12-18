"""DC fuse breaking capacity requires reviewed circuit time-constant scope."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_interrupting_models import (
    FuseDcCircuitParameters,
    FuseDcTimeConstantScope,
    FuseInterruptingRating,
)
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "constant,voltage,status",
    [(0.005, 32, "PASS"), (0.006, 32, "FAIL"), (0.005, 33, "NOT_APPLICABLE")],
)
def test_dc_time_constant_scope(constant: float, voltage: float, status: str) -> None:
    rating = FuseInterruptingRating.model_validate(
        {
            **fuse_rating().model_dump(),
            "maximum_circuit_voltage_v": voltage,
            "dc_time_constant": FuseDcTimeConstantScope(
                maximum_circuit_time_constant_s=constant,
                rated_maximum_time_constant_s=0.005,
                basis="Synthetic reviewed L/R and rating test conditions",
            ),
        }
    )
    checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    assert next(row for row in checks if row.id.endswith("/fuse-dc-time-constant")).status == status


def test_dc_scope_rejects_ac_rating() -> None:
    scope = FuseDcTimeConstantScope(
        maximum_circuit_time_constant_s=0.005,
        rated_maximum_time_constant_s=0.005,
        basis="Synthetic",
    )
    with pytest.raises(ValidationError, match="requires a DC"):
        FuseInterruptingRating.model_validate(
            {**fuse_rating().model_dump(), "rated_circuit_kind": "AC", "dc_time_constant": scope}
        )


def test_missing_native_identity_suppresses_dc_scope() -> None:
    rating = FuseInterruptingRating.model_validate(
        {
            **fuse_rating().model_dump(),
            "dc_time_constant": {
                "maximum_circuit_time_constant_s": 0.006,
                "rated_maximum_time_constant_s": 0.005,
                "basis": "Synthetic",
            },
        }
    )
    observed = fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    assert (
        next(row for row in checks if row.id.endswith("/fuse-dc-time-constant")).status
        == "NOT_APPLICABLE"
    )


@pytest.mark.parametrize("inductance,status", [(0.01, "PASS"), (0.012, "FAIL")])
def test_dc_loop_parameters_bound_declared_time_constant(inductance: float, status: str) -> None:
    rating = fuse_rating().model_copy(
        update={
            "dc_time_constant": FuseDcTimeConstantScope(
                maximum_circuit_time_constant_s=0.005,
                rated_maximum_time_constant_s=0.005,
                basis="Synthetic scope",
                circuit_parameters=FuseDcCircuitParameters(
                    maximum_inductance_h=inductance,
                    minimum_resistance_ohm=2,
                    basis="Synthetic reviewed loop bounds",
                ),
            )
        }
    )
    checks = component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    assert (
        next(row for row in checks if row.id.endswith("/fuse-dc-time-constant-calculation")).status
        == status
    )
