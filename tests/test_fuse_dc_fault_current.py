"""Reviewed resistive DC fault bounds constrain fuse interrupting checks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_interrupting_models import (
    FuseDcFaultCurrentBasis,
    FuseInterruptingRating,
)
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "voltage,resistance,status",
    [(24, 0.048, "PASS"), (24, 0.04, "FAIL"), (25, 0.1, "FAIL")],
)
def test_resistive_fault_bound_controls_coordination(
    voltage: float, resistance: float, status: str
) -> None:
    rating = fuse_rating().model_copy(
        update={
            "clearing": clearing(),
            "dc_fault_current_basis": FuseDcFaultCurrentBasis(
                maximum_source_voltage_v=voltage,
                minimum_fault_loop_resistance_ohm=resistance,
                basis="Synthetic Thevenin source and loop",
                minimum_source_voltage_v=24,
                maximum_fault_loop_resistance_ohm=max(resistance, 0.048),
                minimum_current_basis="Synthetic lower source bound",
            ),
        }
    )
    checks = {c.id: c for c in component_power_rating_checks(fuse_spec(rating), fuse_netlist())}
    base = "component-power-rating/input-fuse"
    assert checks[f"{base}/fuse-dc-fault-current-bound"].status == status
    assert checks[f"{base}/fuse-clearing-withstand"].status == (
        "PASS" if status == "PASS" else "NOT_APPLICABLE"
    )


def test_dc_fault_basis_rejects_ac_scope() -> None:
    with pytest.raises(ValidationError, match="requires a DC"):
        FuseInterruptingRating.model_validate(
            {
                **fuse_rating().model_dump(),
                "circuit_kind": "AC",
                "dc_fault_current_basis": {
                    "maximum_source_voltage_v": 24,
                    "minimum_fault_loop_resistance_ohm": 1,
                    "basis": "Synthetic",
                },
            }
        )
