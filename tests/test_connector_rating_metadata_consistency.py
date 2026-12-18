"""Connector ratings and other reviewed contracts must agree on native identity."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_rating_models import ComponentVoltageRatingRequirement
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.test_electrical_connector_rating_consistency import contact_ratings

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    ("field", "label"),
    [
        ("expected_symbol", "symbol"),
        ("expected_footprint", "footprint"),
        ("expected_part_id", "part ID"),
        ("expected_pin_functions", "function"),
    ],
)
def test_connector_and_component_metadata_agree(field: str, label: str) -> None:
    connector = contact_ratings(("J1", "1", "SIGNAL"))
    device = connector.requirements[0]
    voltage = component_voltage_requirement("J1", ("SIGNAL", "RETURN")).model_copy(
        update={
            "expected_symbol": device.expected_symbol,
            "expected_footprint": device.expected_footprint,
            "expected_part_id": device.expected_part_id,
            "expected_pin_functions": ("POWER_RETURN", "RETURN"),
        }
    )

    def contract(candidate: ComponentVoltageRatingRequirement) -> ElectricalAnalysisContract:
        return electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(candidate),
            connector_contact_ratings=connector,
        )

    assert contract(voltage).connector_contact_ratings is not None
    changed = voltage.model_copy(
        update={field: ("OTHER", "RETURN") if field == "expected_pin_functions" else "Different"}
    )
    with pytest.raises(ValidationError, match=f"Conflicting reviewed {label}"):
        contract(changed)
