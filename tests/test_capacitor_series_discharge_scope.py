"""Discharge targets must fit the authored initial stack envelope."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_series_models import (
    SeriesCapacitorMember,
    SeriesCapacitorSharing,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("minimum", "valid"), [(0, True), (12, True), (12.1, False)])
def test_discharge_minimum_cannot_exceed_initial_stack_maximum(minimum: float, valid: bool) -> None:
    group = SeriesCapacitorSharing(
        id="stack",
        maximum_stack_voltage_v=24,
        basis="Synthetic stack",
        members=tuple(
            SeriesCapacitorMember(
                requirement_id=member,
                minimum_capacitance_f=1,
                maximum_capacitance_f=1,
                basis="Synthetic capacitance",
                initial_voltage_min_v=4,
                initial_voltage_max_v=6,
                initial_voltage_basis="Synthetic precharge",
            )
            for member in ("upper", "lower")
        ),
    )
    payload = {
        **group.model_dump(),
        "minimum_discharge_stack_voltage_v": minimum,
        "discharge_basis": "Synthetic monotonic discharge",
    }
    if valid:
        assert type(group).model_validate(payload)
    else:
        with pytest.raises(ValidationError, match="initial stack voltage bounds"):
            type(group).model_validate(payload)
