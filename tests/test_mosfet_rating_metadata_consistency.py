"""MOSFET and component-rating contracts must describe the same native part."""

import pytest
from pydantic import ValidationError

from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.test_mosfet_stress import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    ("field", "label"),
    [
        ("expected_symbol", "symbol"),
        ("expected_footprint", "footprint"),
        ("expected_part_id", "part ID"),
        ("expected_pin_functions", "function"),
    ],
)
def test_mosfet_identity_and_functions_cannot_conflict_with_rating(field: str, label: str) -> None:
    mosfet = requirement()
    device = mosfet.requirements[0]
    voltage = component_voltage_requirement("Q1", ("D_NET", "G_NET")).model_copy(
        update={
            "expected_symbol": device.expected_symbol,
            "expected_footprint": device.expected_footprint,
            "expected_part_id": device.expected_part_id,
            "expected_pin_functions": ("D", "G"),
        }
    )
    matching = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        None,
        component_voltage_ratings=component_voltage_ratings(voltage),
        mosfet_stress=mosfet,
    )
    assert matching.mosfet_stress is not None
    changed = voltage.model_copy(
        update={field: ("S", "G") if field == "expected_pin_functions" else "Different"}
    )
    with pytest.raises(ValidationError, match=f"Conflicting reviewed {label}"):
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(changed),
            mosfet_stress=mosfet,
        )
