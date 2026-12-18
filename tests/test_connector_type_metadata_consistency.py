"""Connector contact and reference types agree with other reviewed pin maps."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_voltage import ConnectorContactVoltageLimit
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.test_connector_contact_ratings import contact, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    "types,conflict",
    [(("passive", "passive"), False), (("output", "passive"), True), (("passive", "output"), True)],
)
def test_contact_and_reference_types_agree_with_component_rating(
    types: tuple[str, str], conflict: bool
) -> None:
    limit = ConnectorContactVoltageLimit(
        reference_pin_number="2",
        expected_reference_net="GND",
        expected_reference_electrical_type="passive",
        rated_voltage_v=30,
        allowable_voltage_v=20,
        maximum_expected_voltage_v=16,
        maximum_utilization_fraction=0.8,
        rating_basis="Synthetic rating",
        conditions="Synthetic conditions",
        load_basis="Synthetic load",
    )
    connector = requirement(
        contacts=(
            contact().model_copy(
                update={"expected_electrical_type": "passive", "voltage_limit": limit}
            ),
        )
    )
    identity = connector.requirements[0]
    voltage = component_voltage_requirement("J1", ("VBUS", "GND")).model_copy(
        update={
            "expected_symbol": identity.expected_symbol,
            "expected_footprint": identity.expected_footprint,
            "expected_part_id": identity.expected_part_id,
            "expected_pin_electrical_types": types,
        }
    )

    def build() -> ElectricalAnalysisContract:
        return electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(voltage),
            connector_contact_ratings=connector,
        )

    if conflict:
        with pytest.raises(ValidationError, match="Conflicting reviewed electrical type"):
            build()
    else:
        assert build().connector_contact_ratings is not None
