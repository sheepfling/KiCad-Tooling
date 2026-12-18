"""Dependent fuse comparisons require the complete interrupting scope."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_interrupting_models import (
    FuseDcCircuitParameters,
    FuseDcTimeConstantScope,
)
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("inductance,expected", [(0.01, "PASS"), (0.012, "NOT_APPLICABLE")])
def test_clearing_requires_valid_dc_loop_scope(inductance: float, expected: str) -> None:
    rating = fuse_rating().model_copy(
        update={
            "clearing": clearing(),
            "dc_time_constant": FuseDcTimeConstantScope(
                maximum_circuit_time_constant_s=0.005,
                rated_maximum_time_constant_s=0.005,
                basis="Synthetic rated scope",
                circuit_parameters=FuseDcCircuitParameters(
                    maximum_inductance_h=inductance,
                    minimum_resistance_ohm=2,
                    basis="Synthetic loop",
                ),
            ),
        }
    )
    checks = {
        row.id: row for row in component_power_rating_checks(fuse_spec(rating), fuse_netlist())
    }
    base = "component-power-rating/input-fuse"
    assert checks[f"{base}/fuse-clearing-withstand"].status == expected
    assert checks[f"{base}/fuse-interrupting-current"].status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )
